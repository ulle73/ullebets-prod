import numpy as np
import pandas as pd
import pytest

from ullebets_v2.ev_model.archive_integrity import PERIODS, STATS, reconcile
from ullebets_v2.ev_model.shot_accuracy import DAY, TARGETS, history, paired, project


def archive():
    return pd.DataFrame([
        dict(match_key=str(i), start=i * DAY, home="H", away="A", available=6 * DAY,
             stat=stat, period=p, h=h * (2 if p == "ALL" else 1), a=a * (2 if p == "ALL" else 1))
        for i in range(5) for stat, h, a in zip(STATS, (2, 4, 8), (1, 1, 5))
        for p in PERIODS
    ])


def prices():
    return pd.DataFrame([
        dict(match_key="current", start=8 * DAY, home="H", away="A", day=7 * DAY,
             observed=7 * DAY + 1, created=7 * DAY + 2 + i, event_id="e", raw_payload_hash="r",
             key=f"{stat}-{scope}", stat=stat, scope=scope, odds=2., under=None, price=.5,
             line=3.5 + 7 * i)
        for scope in ("home", "away", "all") for i, stat in enumerate(TARGETS)
    ])


def test_quarantine_any_bad_stat_across_markets():
    raw = archive()
    raw.loc[0, "h"] += 1
    raw.loc[(raw.match_key == "1") & (raw.stat == "shotsOnGoal"), "h"] *= 3
    clean, audit = reconcile(raw.drop(index=19))
    assert set(clean.match_key) == {"3", "4"}
    assert audit["quarantined"] == 3 and audit["impossible_full_time"] == 1
    assert audit["incomplete_or_invalid"] == 1
    with pytest.raises(ValueError, match="identity"):
        reconcile(pd.concat([raw, raw]))


def test_on_target_cannot_exceed_attempts_and_wait_for_both_counts():
    clean, _ = reconcile(archive())
    clean.loc[clean.stat == "shotsOnGoal", "available"] += 10
    assert history(clean).available.eq(6 * DAY + 10).all()
    clean.loc[clean.stat == "totalShots", "a"] = 0
    with pytest.raises(ValueError, match="Impossible"):
        history(clean)


def test_require_same_receipt_scope_unique_prices_and_latest_creation():
    p = prices()
    assert paired(p).decision.eq(7 * DAY + 3).all()
    for col in ["event_id", "raw_payload_hash", "home", "away", "match_key"]:
        other = p.copy()
        other.loc[0, col] = "other"
        assert set(paired(other).scope) == {"away", "all"}
    duplicate = p.iloc[[0]].assign(key="other", line=5.5)
    assert set(paired(pd.concat([p, duplicate])).scope) == {"away", "all"}


def test_posterior_direction_symmetric_and_no_lookahead():
    clean, _ = reconcile(archive())
    previous = history(clean)
    batch = paired(prices())
    result = project(batch, previous, 7 * DAY)
    assert result.groupby("scope").accuracy.nunique().eq(1).all()
    by_scope = result.groupby("scope").accuracy.mean()
    assert by_scope.home > by_scope["all"] > by_scope.away
    p = result.pivot(index="scope", columns="stat", values="translated")
    assert p.shotsOnGoal.home > p.shotsOnGoal.away
    assert p.totalShots.home < p.totalShots.away
    assert np.isfinite(result.gap).all()
    assert project(batch, previous.iloc[:4], 7 * DAY).empty
    with pytest.raises(ValueError, match="Unreleased"):
        project(batch, previous.assign(available=7 * DAY), 7 * DAY)
    with pytest.raises(ValueError, match="Overlapping"):
        project(batch, previous.assign(match_key="current"), 7 * DAY)
