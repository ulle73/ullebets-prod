import math

import pandas as pd
import pytest

from ullebets_v2.ev_model.role_history import DAY, features, replay


def match(i, *, h=14, a=6, available=None):
    return dict(stat="totalShots", match_key=str(i), start=i * DAY,
                available=available if available is not None else i * DAY + 10800,
                home="H", away="A", h=h, a=a)


def quote(scope):
    return dict(stat="totalShots", match_key="future", key=scope, home="H", away="A",
                line=10.5, observed=20 * DAY + 300, created=20 * DAY + 400,
                start=21 * DAY, scope=scope, price=.5)


def test_same_role_by_kickoff_and_scope_excludes_late_results_and_other_stats():
    rows = [match(i) for i in range(1, 11)]
    rows += [match(0, h=90, available=19 * DAY), match(11, h=80, available=20 * DAY),
             dict(match(12, h=70), stat="shotsOnGoal"),
             dict(match(13, h=60), match_key="future"),
             dict(match(14, h=12, a=4), home="A", away="H"),
             dict(match(15, h=8, a=2), away="C"),
             dict(match(16, h=16, a=10), home="D")]
    prices = [quote(s) for s in ("home", "away", "all")]
    result = features(prices, pd.DataFrame(rows[::-1]))
    assert result.role_expected.tolist() == pytest.approx([13.8, 6, 19.8])
    assert (result.disagreement * math.sqrt(10.5)).tolist() == pytest.approx([.8, .8, 1.6])
    assert result.latest_input.tolist() == [16 * DAY + 10800] * 3
    assert result.iloc[0].shift_role * math.sqrt(10.5) == pytest.approx(1.0)
    assert features(prices, pd.DataFrame(rows[:4])).empty
    assert len(features(prices, pd.DataFrame(rows[:5]))) == 3


@pytest.mark.parametrize("bad", [match(1), match(3, h=-1), match(4, available=4 * DAY)])
def test_bad_history_rejected(bad):
    with pytest.raises(ValueError, match="Invalid history"):
        features([quote("all")], pd.DataFrame([match(1), bad]))


def test_daily_fit_excludes_pending_outcomes_and_current_day_labels():
    data = features([quote("home")], pd.DataFrame([match(i) for i in range(5)]))
    rows = [dict(data.iloc[0], match_key=str(i), key=str(i), observed=19 * DAY,
                 created=19 * DAY, decision=19 * DAY, day=19 * DAY, start=19 * DAY + 500,
                 available=19 * DAY + 12000, y=i % 2) for i in range(50)]
    current = dict(data.iloc[0], available=22 * DAY, y=1)
    pending = dict(rows[0], key="late", match_key="late", available=20 * DAY)
    frame = pd.DataFrame(rows + [pending, current])
    assert replay(frame).candidate.tolist() == pytest.approx([.5])
    with pytest.raises(ValueError, match="Insufficient"):
        replay(frame.iloc[1:].copy())
