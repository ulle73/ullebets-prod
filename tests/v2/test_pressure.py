import numpy as np
import pandas as pd
import pytest
from scipy.special import expit
from scipy.stats import poisson

from ullebets_v2.ev_model.pressure import DAY, EXTRA, STATS, Profiles, complete, features, half_profiles


def games():
    rows = [dict(match_key=str(i), start=i * DAY, available=(i + 2) * DAY, home="H", away="A",
                 stat=stat, h=10 + i, a=8) for i in range(13) for stat in STATS]
    extra = [dict(match_key=str(i), stat=stat, period=p, h=h, a=a)
             for i in range(13) for stat in EXTRA
             for p, h, a in (("ALL", 5, 6), ("1ST", 2, 4), ("2ND", 3, 2))]
    return pd.DataFrame(rows), pd.DataFrame(extra)


def test_details_required_and_consistent():
    counts, extra = games()
    assert len(complete(counts, extra)) == 13
    extra.loc[0, "a"] = 1
    extra.loc[9, "a"] = 10
    extra.loc[10, "a"] = 8
    clean = complete(counts, extra.drop(index=18))
    assert len(clean) == 10 and set(clean.match_key).isdisjoint({"0", "1", "2"})
    with pytest.raises(ValueError, match="Duplicate"):
        complete(counts, pd.concat([extra, extra]))


def test_profiles_require_earlier_releases_and_last_ten_in_kickoff_order():
    frame = complete(*games())
    p = Profiles(frame)
    assert p.team("A", 6 * DAY, "future") is None
    h, released = p.team("H", 14 * DAY, "future")
    assert released == 13 * DAY
    expected = np.average(10 + np.arange(2, 12), weights=np.exp2(np.arange(2, 12) / 90))
    assert h[0] == pytest.approx(expected)
    assert h[6] == pytest.approx(8)
    frame.loc[frame.match_key == "12", "h_totalShots"] = 100
    np.testing.assert_allclose(Profiles(frame).team("H", 14 * DAY, "future")[0], h)
    with pytest.raises(ValueError, match="leakage"):
        p.team("H", 14 * DAY, "11")


def test_missing_weeks_exclude_recent_kickoffs_and_keep_release_guard():
    frame = complete(*games())
    profiles = Profiles(frame, gap_days=40)
    assert profiles.team("H", 44 * DAY, "future") is None
    expected, release = profiles.team("H", 45 * DAY, "future")
    assert release == 6 * DAY
    frame.loc[frame.start >= 5 * DAY, "h_totalShots"] = 100
    np.testing.assert_allclose(Profiles(frame, gap_days=40).team("H", 45 * DAY, "future")[0], expected)
    frame.loc[frame.start == 4 * DAY, "available"] = 45 * DAY
    assert Profiles(frame, gap_days=40).team("H", 45 * DAY, "future") is None
    with pytest.raises(ValueError, match="Negative"):
        Profiles(frame, gap_days=-1)


def test_half_specific_features_reject_inconsistent_halves_for_both_sides():
    counts, extra = games()
    full = counts.assign(period="ALL")
    first = counts.assign(period="1ST", h=3, a=5)
    second = counts.assign(period="2ND", h=counts.h - 3, a=counts.a - 5)
    # A full-match sum can be correct even though a half has more blocks than attempts.
    extra.loc[1, "h"], extra.loc[2, "h"] = 4, 1
    second.loc[3, "h"] = 0
    # Use feasible second-half values except for the first two fixtures.
    first["a"] = 4
    second["a"] = 4
    halves = half_profiles(pd.concat([full, first, second], ignore_index=True), extra)
    assert set(halves["1ST"].match_key) == set(halves["2ND"].match_key) == set(map(str, range(2, 13)))
    assert halves["1ST"].h_blockedScoringAttempt.eq(2).all()
    assert halves["2ND"].h_blockedScoringAttempt.eq(3).all()


def test_tail_translation_for_each_scope():
    meta = dict(match_key="m", day=DAY, stat="cornerKicks")
    prices = pd.DataFrame([dict(meta, scope=s, line=4.5, created=DAY, price=.5)
                           for s in ("home", "away", "all")])
    rates = pd.DataFrame([dict(meta, venue=v, base=mu, rich=mu + 1, latest_input=10)
                          for v, mu in [(1, 4.), (0, 3.)]])
    result = features(prices, rates)
    assert features(prices.assign(decision=DAY + 10), rates).decision.eq(DAY + 10).all()
    np.testing.assert_allclose(expit(result.signal), poisson.sf(4, [4, 3, 7]))
    np.testing.assert_allclose(expit(result.signal + result.delta), poisson.sf(4, [5, 4, 9]))
