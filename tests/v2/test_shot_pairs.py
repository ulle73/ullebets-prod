import numpy as np
import pandas as pd
import pytest

from ullebets_v2.ev_model.shot_pairs import CHANCE, DAY, attempts, features, history, profile


def test_ties_window_boundary_and_added_time():
    shots = [[True, "a", 45, 0, 2690], [True, "b", 45, None, 2690],
             [True, "c", 45, 1, 2700], [True, "d", 46, 0, 2700],
             [False, "e", 1, 0, 10], [False, "f", 1, 0, 20], [False, "g", 1, 0, 21]]
    values = attempts(shots, 4, 3)
    assert CHANCE == pytest.approx((2700 + 2 * sum(range(2690, 2700))) / 2700**2)
    np.testing.assert_allclose(values, [[[2, 1 - CHANCE], [1, 0]], [[3, 2 - 3 * CHANCE], [0, 0]]])
    with pytest.raises(ValueError, match="identity"):
        attempts(shots + shots[:1], 5, 3)
    with pytest.raises(ValueError, match="clock"):
        attempts([[False, "x", 45, None, 2700]], 0, 1)
    with pytest.raises(ValueError, match="attempts"):
        attempts(shots, 3, 3)


def test_deduplicate_and_reject_conflicting_shot_clocks():
    label = dict(stat="totalShots", start=0, available=DAY, home="H", away="A", match_key="k", h=1, a=0)
    row = dict(label, shots=[[True, "a", 1, 0, 1]])
    games, audit = history([row, row], [label])
    assert audit == {"accepted": 1}
    assert games["A"][0][3][1, 0, 0] == 1
    assert history([row, dict(row, shots=[[True, "a", 1, 0, 2]])], [label])[1] == {"conflict": 1}


def test_only_last_ten_released_matches_and_strict_day_boundary():
    values = np.ones((2, 2, 2))
    past = [(i * DAY, (i + 1) * DAY, str(i), values) for i in range(12)]
    past[0] = (0, DAY, "0", values * 50)
    assert profile(past, 5 * DAY, "next", "1ST") is None
    volume, _, last = profile(past, 12 * DAY, "next", "ALL")
    assert last == 11 * DAY
    np.testing.assert_allclose(volume, [2, 2])
    with pytest.raises(ValueError, match="Current"):
        profile(past, 12 * DAY, "3", "ALL")


def test_attack_and_opposing_allowance_are_matched_for_each_scope():
    game = np.array([[[5, 1], [1, 0]], [[4, 0], [2, 0]]])
    opponent = np.array([[[2, 0], [3, 0]], [[7, 2], [4, 0]]])
    games = {k: [(0, DAY, str(i), arr) for i in range(5)] for k, arr in [("H", game), ("A", opponent)]}
    quote = dict(start=3 * DAY, observed=2 * DAY, created=2 * DAY, match_key="next",
                 home="H", away="A", period="1ST", line=4.5, price=.5)
    frame = pd.DataFrame([dict(quote, scope=s) for s in ("home", "away", "all")]
                         + [dict(quote, scope="all", created=3 * DAY - 900)])
    rows = features(frame, games, "1ST")
    assert rows.volume.tolist() == pytest.approx([6, 3, 9])
    w = 5 * 2 ** (-2 / 90)
    product = w / (5 * w + 10) * 2 * w / (7 * w + 10)
    assert rows.interaction.tolist() == pytest.approx([product, 0, product / 2])
    assert rows.rate.iloc[0] == pytest.approx(2 * rows.rate.iloc[2])
