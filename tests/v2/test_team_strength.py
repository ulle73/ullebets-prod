from datetime import datetime, timedelta, UTC

import numpy as np
import pandas as pd
import pytest
from scipy.stats import poisson

from ullebets_v2.ev_model.team_strength import DAY, evaluate, replay
from scripts.offline_v2.strength_data import live_counts, quote


def sample():
    history, prices = [], []
    for i in range(45):
        match = dict(match_key=str(i), stat="cornerKicks", start=(i + 1) * DAY + 3600,
                     home="1", away="2")
        history.append(dict(**match, h=4 + i % 4, a=2 + i % 3, available=match["start"] + 10800))
        if i >= 5:
            prices.append(dict(**match, key=str(i), observed=match["start"] - 1800,
                               scope="home", line=4.5, odds=1.94, price=.5, v6=.54))
    return pd.DataFrame(history), pd.DataFrame(prices)


def test_asof_counts_calibration_and_unsettled_rows():
    counts, prices = sample()
    base = replay(counts, prices)
    # First five previous games feed the ratings. Thirty graded prices warm the calibrator.
    assert base.dropna(subset=["strength"]).key.iloc[0] == "35"
    assert np.allclose(base.signal, np.log(poisson.sf(4, base["mean"]) / poisson.cdf(4, base["mean"])))
    assert (base.strength_weight.dropna() >= 0).all()
    changed = counts.copy()
    changed.loc[35:, "h"] += 30
    future = replay(changed, prices)
    cols = ["mean", "signal", "control", "strength"]
    pd.testing.assert_frame_equal(base[cols].iloc[:31], future[cols].iloc[:31])
    assert base["mean"].iloc[-1] != future["mean"].iloc[-1]
    pending = replay(counts.iloc[:-1], prices)
    assert np.isnan(pending.y.iloc[-1])
    assert pending.strength.iloc[-1] == pytest.approx(base.strength.iloc[-1])
    report = evaluate(pending, 100 * DAY)
    assert report["predicted"] == 10 and report["graded"] == 9
    assert not report["screen_passed"]


def test_cutoff_equality_is_not_available_and_duplicate_prices_do_not_reweight_games():
    counts, prices = sample()
    counts.loc[34, "available"] = 36 * DAY
    base = replay(counts, prices)
    assert base.dropna(subset=["strength"]).key.iloc[0] == "36"
    repeat = prices.iloc[[0]].assign(key="other", observed=prices.iloc[0].observed + 10)
    repeated = pd.concat([prices, repeat], ignore_index=True)
    result = replay(counts, repeated)
    assert result.strength.iloc[-1] == pytest.approx(base.strength.iloc[-1])
    assert evaluate(base, 100 * DAY)["matches"] == 9


def test_reject_bad_history_and_scores():
    counts, prices = sample()
    with pytest.raises(ValueError, match="history"):
        replay(pd.concat([counts, counts.iloc[:1]]), prices)
    with pytest.raises(ValueError, match="identity"):
        replay(counts, prices.assign(away="3"))
    with pytest.raises(ValueError, match="Invalid score"):
        replay(counts, prices.assign(observed=prices.start))
    with pytest.raises(ValueError, match="Invalid score"):
        replay(counts, prices.assign(line=5))
    with pytest.raises(ValueError, match="availability"):
        replay(counts.assign(available=counts.start), prices)
    with pytest.raises(ValueError, match="Invalid score"):
        replay(counts, pd.concat([prices, prices.iloc[[0]].assign(key="duplicate")]))


START = datetime(2026, 8, 24, 16, tzinfo=UTC)
FIXTURE = dict(match_key="sofascore:77", source_match_id="77", league_key="league",
               home_team_key="league:1", away_team_key="league:2", start_time=START)


def test_counts_use_actual_fetch_and_skip_missing_or_unfinished():
    result = dict(**FIXTURE, home_score=0, away_score=2, fetched_at=START + timedelta(days=3))
    stats = [dict(**FIXTURE, stat_key="totalShots", scope=scope, actual_value=value)
             for scope, value in (("home", 8), ("away", 14), ("all", 22))]
    assert list(live_counts([result], stats))[0]["available"] == result["fetched_at"].timestamp()
    assert not list(live_counts([result], stats[:1]))
    assert not list(live_counts([{**result, "away_score": None}], stats))
    with pytest.raises(ValueError, match="match total"):
        list(live_counts([result], [*stats[:2], {**stats[-1], "actual_value": 21}]))


def test_two_sided_fair_price_and_one_sided_break_even():
    row = dict(match_key="sofascore:77", match_start_time=START, score_key="k",
               stat_key="cornerKicks", scope="total", line_value=8.5, offered_odds=1.8,
               predicted_win_probability=.55, odds_snapshot_time=START - timedelta(hours=2),
               feature_values=dict(over_odds=1.8, under_odds=1.8), market_side_probability=.5)
    assert quote(row, FIXTURE)["price"] == .5
    row["feature_values"]["under_odds"] = None
    assert quote(row, FIXTURE) is None
    row.update(stat_key="totalShots", market_side_probability=1 / 1.8)
    assert quote(row, FIXTURE)["price"] == 1 / 1.8
    with pytest.raises(ValueError, match="Price mismatch"):
        quote({**row, "market_side_probability": .5}, FIXTURE)
    with pytest.raises(ValueError, match="fixture"):
        quote(row, {**FIXTURE, "start_time": START + timedelta(minutes=5)})
