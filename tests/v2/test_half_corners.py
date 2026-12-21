import numpy as np
import pandas as pd
import pytest
from scipy.special import expit, logit
from scipy.stats import poisson

from ullebets_v2.ev_model.half_corners import DAY, complete_counts, fit_shares, project, replay, simultaneous


def fixture(i):
    return dict(match_key=str(i), stat="cornerKicks", start=(i + 1) * DAY + 3600,
                home="1", away="2")


def history(n):
    rows = []
    for i in range(n):
        info = fixture(i)
        for period, h, a in [("ALL", 5, 6), ("1ST", 2, 4), ("2ND", 3, 2)]:
            rows.append(dict(**info, period=period, h=h, a=a, available=info["start"] + 10800))
    return pd.DataFrame(rows)


def prices(i):
    rows = []
    for period, delay in [("ALL", 1), ("1ST", 2), ("2ND", 3)]:
        for scope, rate in [("home", 5), ("away", 6), ("all", 11)]:
            line = (rate if period == "ALL" else rate // 2) - .5
            p = poisson.sf(line, rate if period == "ALL" else rate / 2)
            observed = fixture(i)["start"] - 200
            rows.append(dict(**fixture(i), period=period, scope=scope, odds=1/p, under=1/(1-p),
                             price=p, v6=p, line=line, observed=observed, created=observed+delay,
                             key=f"{i}-{period}-{scope}"))
    return pd.DataFrame(rows)


def test_quarantine_incomplete_and_conflicting_counts():
    rows = history(4)
    rows.loc[0, "h"] += 1
    rows.loc[4, "available"] += 1
    result = complete_counts(rows.iloc[:-1])
    assert list(result.match_key) == ["1", "2"]
    assert result.available.iloc[0] == rows.available.iloc[4]
    with pytest.raises(ValueError):
        complete_counts(pd.concat([rows, rows.iloc[:1]]))


def test_require_synchronized_halves_and_both_full_time_team_prices():
    rows = prices(7)
    assert len(simultaneous(rows)) == 6
    rows.loc[3, "observed"] += 1
    assert set(simultaneous(rows).scope) == {"away", "all"}
    assert simultaneous(rows.iloc[1:]).empty


def test_volume_projection_and_availability():
    prior = complete_counts(history(7))
    with pytest.raises(ValueError):
        fit_shares(prior, prior.available.max())
    batch = simultaneous(prices(8))
    result = project(batch, prior, batch.day.iloc[0])
    assert (result.decision == result.observed + 3).all()
    for row in result.itertuples():
        expected = {"home": (2, 3), "away": (4, 2), "all": (6, 5)}[row.scope][row.period == "2ND"]
        assert expit(logit(row.price) + row.candidate_shift) == pytest.approx(poisson.sf(row.line, expected))
        assert row.candidate_shift == pytest.approx(row.control_shift)


def test_future_results_do_not_change_forecasts_or_decision_universe():
    quotes = pd.concat([prices(i) for i in range(6, 40)], ignore_index=True)
    counts = complete_counts(history(40))
    current = replay(quotes, counts)
    changed = replay(quotes, counts[counts.start < fixture(36)["start"]])
    assert current.match_key.nunique() == 4
    assert current.key.tolist() == changed.key.tolist()
    before_release = current.match_key == "36"
    np.testing.assert_allclose(current.candidate[before_release], changed.candidate[before_release])
    assert not np.allclose(current.candidate[~before_release], changed.candidate[~before_release])
    assert changed.y.isna().all()
    assert (current.train_end < current.day).all()
