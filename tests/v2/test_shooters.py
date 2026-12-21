from copy import deepcopy

import pytest

from ullebets_v2.ev_model.shooters import DAY, profile, shares, validate


def sample():
    labels, maps = [], []
    for i in range(6):
        fixture = dict(match_key=str(i), start=DAY * i, available=DAY * (i + 1), home="H", away="A")
        labels.append(dict(fixture, stat="totalShots", h=4, a=1))
        shots = [[True, j+1, 100+j, name, (j+1)/10] for j, name in enumerate("abcd")]
        maps.append(dict(fixture, shots=shots + [[False, 5, 200, "a", .12]]))
    return labels, maps


def test_same_team_only_prior_names_and_exact_shares():
    labels, maps = sample()
    history, audit = validate(maps, labels)
    assert audit["accepted"] == 6
    assert profile(history, "H", 5 * DAY, "future") is None
    h = profile(history, "H", 6 * DAY, "future")
    assert shares(h, list("abcx")) == pytest.approx((4, .75, .75, .6, 5 * DAY))
    assert shares(profile(history, "A", 6 * DAY, "future"), list("abcx")) is None
    assert shares(h, list("aabc")) is None
    with pytest.raises(ValueError, match="Current fixture"):
        profile(history, "H", 6 * DAY, "4")


def test_future_alias_conflicts_do_not_change_today():
    labels, maps = sample()
    maps[5]["shots"][0][2] = 900
    history, _ = validate(maps, labels)
    assert shares(profile(history, "H", 6 * DAY, "future"), list("abc"))
    assert shares(profile(history, "H", 7 * DAY, "future"), list("abc")) is None


def test_missing_xg_duplicate_ids_bad_counts_and_conflicting_copies():
    labels, maps = sample()
    maps[0]["shots"][0][-1] = None
    maps[1]["shots"][1][1] = maps[1]["shots"][0][1]
    maps[2]["shots"].pop()
    maps.append(deepcopy(maps[3]))
    maps[-1]["shots"][0][-1] = .5
    _, audit = validate(maps, labels)
    assert dict(audit) == dict(incomplete=2, attempts=1, conflict=1, accepted=2)
