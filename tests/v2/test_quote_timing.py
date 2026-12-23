import math

import pandas as pd
import pytest

from ullebets_v2.ev_model.quote_timing import changes, prepare


def test_only_open_prices_at_or_before_receipt_with_matching_criterion():
    outcome = dict(status="OPEN", type="OT_OVER", odds=2100, line=3500, changedDate="2026-01-01T00:00:00Z")
    offer = dict(criterion=1002035671, kind=6, lifetime="FULL_TIME", order=[], event_id="12",
                 tags=["OFFERED_PREMATCH"], outcomes=[outcome, dict(outcome, odds=2300, status="CLOSED"),
                   dict(outcome, changedDate="2026-01-01T00:00:01Z")])
    data = dict(event_id="12", fetched_at=1767225600, offers=[
        offer, dict(offer, event_id="13"), dict(offer, criterion=2100121908)])
    assert dict(changes(data)) == {("shotsOnGoal", "away", 3.5, "OT_OVER", 2.1): {1767225600}}


def test_complete_triples_use_last_score_and_relative_change_time():
    rows = [dict(scope=scope, created=1000+i, observed=1000, changed=940+i*30,
                 match_key="a", stat="totalShots", start=3000, line=10.5, odds=1.8, under=None)
            for i, scope in enumerate(("home", "all", "away"))]
    ambiguous = [dict(row, match_key="b") for row in rows] + [dict(rows[0], match_key="b", line=11.5)]
    late = [dict(row, match_key="c", start=1902) for row in rows]
    result = prepare(pd.DataFrame(rows + ambiguous + late)).set_index("scope")
    assert result.match_key.tolist() == ["a"] * 3 and result.decision.eq(1002).all()
    assert result.loc["home", "lag"] == pytest.approx(math.log(2))
    assert result.loc["away", "lag"] == 0
    assert result.loc["home", "interaction"] == pytest.approx(result.loc["home", "gap"] * math.log(2))
    with pytest.raises(ValueError):
        prepare(pd.DataFrame([dict(rows[0], changed=1001), *rows[1:]]))
