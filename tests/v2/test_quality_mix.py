import math

import numpy as np
import pytest

from ullebets_v2.ev_model.quality_mix import DAY, STATS, features, profiles, summary


def test_exact_xg_boundaries():
    bins, total = summary([(None, None, x) for x in [0., .05, .15, .30, 1.]])
    assert bins.tolist() == [1, 1, 1, 2]
    assert total == pytest.approx(1.5)


def history():
    maps = {"A": [], "B": []}
    counts = []
    for i in range(6):
        release = (i + 1) * DAY if i < 5 else 10 * DAY
        for side, shots in [("A", [.01, .2, .4]), ("B", [.6])]:
            maps[side].append((i * DAY, release, str(i), [(None, None, x) for x in shots]))
        for stat in STATS:
            h, a = (3, 1) if stat == "totalShots" else (2, 0)
            counts.append(dict(stat=stat, home="A", away="B", match_key=str(i), start=i * DAY,
                               available=release, h=h, a=a))
    return maps, counts


def test_scope_and_strict_release_exclusion():
    maps, counts = history()
    profile = profiles(maps, counts)
    assert profile("A", 5 * DAY, "future") is None
    own = profile("A", 10 * DAY, "future")
    assert own[3] == 5 * DAY
    assert np.allclose(own[0].sum(axis=1), 1)
    w = sum(2 ** ((i - 10) / 90) for i in range(5))
    assert own[0][0, 0] == pytest.approx((w + .5) / (3 * w + 2))
    prices = [dict(observed=10 * DAY, created=10 * DAY + 1, match_key="future", stat="totalShots",
                   line=2.5, home="A", away="B", scope=scope) for scope in ("home", "away", "all")]
    frame = features(prices, maps, counts)
    assert frame.overlap.tolist() == pytest.approx([1., 1., 1.])
    assert frame.danger.iloc[2] == pytest.approx(frame.danger.iloc[:2].mean())
    assert frame.quality.iloc[0] == pytest.approx(.61 / 3)
    assert (frame.gap * math.sqrt(2.5)).tolist() == pytest.approx([.5, -1.5, 1.5])
    with pytest.raises(ValueError, match="leakage"):
        profile("A", 11 * DAY, "5")
    counts[0]["away"] = "D"
    with pytest.raises(ValueError, match="Inconsistent"):
        profiles(maps, counts)


def test_different_opponent_changes_overlap():
    maps, counts = history()
    for _, _, _, shots in maps["A"]:
        shots[:] = [(None, None, .01)] * 3
    for _, _, _, shots in maps["B"]:
        shots[:] = [(None, None, .95)]
    profile = profiles(maps, counts)
    from ullebets_v2.ev_model.quality_mix import matchup
    a = profile("A", 10 * DAY, "future")
    b = profile("B", 10 * DAY, "future")
    assert matchup(a, a, "totalShots")[2] < matchup(a, b, "totalShots")[2]
