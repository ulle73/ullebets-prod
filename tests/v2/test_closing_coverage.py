from types import SimpleNamespace

import pandas as pd
import pytest

from ullebets_v2.ev_model.closing_coverage import ClosingCoverage


def close(**changes):
    base = dict(match_key="m", stat="cornerKicks", scope="all", line=4.5, start=4000.,
                offer="m|cornerKicks|total|1ST|4.5", close_time=3400., close_over=1.8, close_under=2.)
    return {**base, **changes}


def price(**changes):
    return SimpleNamespace(**{**close(), "observed": 1400., "decision": 1500., "period": "1ST",
                              "under": 2., "y": 1., "side": "over", **changes})


def test_price_loss_reasons_and_checkpoint_window():
    audit = ClosingCoverage([close()], 5000.)
    assert audit.status(price(), "over") == "exact"
    for change, reason in [
        (dict(match_key="n"), "no_capture"), (dict(start=6000., match_key="n"), "upcoming"),
        (dict(start=4300.), "kickoff"), (dict(stat="shotsOnGoal"), "stat"),
        (dict(period="ALL"), "period"), (dict(scope="home"), "scope"),
        (dict(line=3.5), "line"), (dict(offer="different"), "offer"),
    ]:
        assert audit.status(price(**change), "over") == reason
    assert ClosingCoverage([close(close_time=3701.)], 5000.).status(price(), "over") == "exact"
    assert ClosingCoverage([close(close_time=3900.)], 5000.).status(price(), "over") == "timing"
    with pytest.raises(ValueError, match="official"):
        ClosingCoverage([close(), close()], 5000.)
    with pytest.raises(ValueError, match="earlier"):
        audit.status(price(decision=3150.), "over")


def test_selections_cannot_inherit_other_direction_or_grade():
    audit = ClosingCoverage([close(close_under=None)], 5000.)
    rows = pd.DataFrame([vars(price(side="under")), vars(price(y=float("nan")))])
    all_rows = audit.summarize(rows)
    assert all_rows["reasons"] == {"exact": 2, "side": 2}
    selected = audit.summarize(rows, selections=True)
    assert selected["reasons"] == {"exact": 1, "side": 1}
    assert selected["graded_reasons"] == {"side": 1}
    assert selected["conditional"] == .5
