import pandas as pd
import pytest

from ullebets_v2.ev_model.common_opponents import DAY, features, schedules


def game(key, home, away, h, a, age=2, release=1):
    return dict(match_key=key, start=(10 - age) * DAY, available=(10 - release) * DAY,
                home=home, away=away, h=h, a=a)


def test_same_role_latest_released_only_and_no_head_to_head():
    rows = [game("a", "H", "C", 100, 100, age=3), game("b", "H", "C", 2, 4),
            game("c", "A", "C", 8, 6), game("d", "H", "A", 100, 100),
            game("e", "A", "C", 100, 100, age=1, release=0)]
    base, change, count, latest = schedules(pd.DataFrame(rows))("H", "A", 10 * DAY)
    assert list(base) == [4., 6.]
    assert list(change) == [0., 0.]
    assert count == 1 and latest == 9 * DAY
    rows[2] = game("c", "C", "A", 6, 8)
    assert schedules(pd.DataFrame(rows))("H", "A", 10 * DAY)[2] == 0


def test_common_weights_and_total_are_consistent():
    rows = [game("a", "H", "C", 2, 4), game("b", "A", "C", 8, 6, age=3),
            game("c", "H", "X", 6, 8)]
    frame = pd.DataFrame([dict(scope=s, home="H", away="A", day=10 * DAY, observed=10 * DAY,
                               decision=10 * DAY, start=11 * DAY, price=.5, line=4.5)
                          for s in ("home", "away", "all")])
    data = features(frame, pd.DataFrame(rows))
    w = 2 ** (-3 / 180)
    assert data.overlap.tolist() == [1, 1, 1]
    assert data.gap.tolist() == pytest.approx([v / 4.5**.5 for v in (.5, 2.5, 7.5)])
    assert data["shift"].tolist() == pytest.approx([-n * w / (5 + w) / 4.5**.5 for n in (1, 1, 2)])


def test_no_history_and_bad_references():
    row = game("a", "H", "C", 2, 4)
    assert schedules(pd.DataFrame([row]))("H", "A", 10 * DAY) == (None, (0., 0.), 0, 9 * DAY)
    for count_rows in ([row, row], [dict(row, h=1.5)], [dict(row, available=row["start"])]):
        with pytest.raises(ValueError, match="history"):
            schedules(pd.DataFrame(count_rows))
