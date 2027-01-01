from datetime import UTC, datetime, timedelta

import pytest

from ullebets_v2.ev_model import stake_rules as rules
from ullebets_v2.ev_model.leaderboard_rules import measured
from ullebets_v2.ev_model.value_stakes import stake
from ullebets_v2.read_api.count_bets import _curve, _summary, staked

DAY = datetime(2027, 1, 2, 15, tzinfo=UTC)


def bet(day=0, ev=.1, odds=2., profit=None, seen=24, hour=0):
    start = DAY + timedelta(days=day, hours=hour)
    return dict(start=start, seen=start - timedelta(hours=seen), ev=ev, odds=odds, profit=profit)


def test_every_rule_stakes_the_same_bets():
    bets = [bet(0, .2, 3., 2.), bet(0, .05, 1.8, -1.), bet(1, .1, 2.)]
    for rule in rules.RULES:
        sizes, found = rules.staked(bets, rule)
        assert len(sizes) == 3 and all(s >= 0 for s in sizes) and found["bank"] == pytest.approx(100 + 2 * sizes[0] - sizes[1]) and found["staked"] == pytest.approx(sizes[0] + sizes[1])
    assert rules.staked(bets, "value")[0] == [stake(b["ev"]) for b in bets]
    assert rules.staked(bets, "sameWin")[0] == pytest.approx([.5, 1.25, 1.])
    assert rules.staked(bets, "percent")[0][:2] == [1., 1.]
    # An eighth of 20 percent over odds minus one is 1.25 percent of the bank.
    assert rules.staked(bets, "eighthKelly")[0][:2] == pytest.approx([1.25, .78125])
    assert rules.staked([], "eighthKelly")[1]["bank"] == 100


def test_the_worst_bets_go_first_when_the_day_is_full():
    bets = [bet(ev=ev, odds=1.5, profit=-1.) for ev in (.3, .2, .02)]  # an eighth of Kelly is 7.5, 5 and .5 units
    sizes, found = rules.staked(bets, "eighthKelly")
    assert sum(sizes) == pytest.approx(10) and sizes[2] == 0 and sizes[0] - sizes[1] == pytest.approx(2.5) and found["unstaked"] == 1
    shrunk, _ = rules.staked(bets, "quarterKelly")
    assert sum(shrunk) == pytest.approx(10) and shrunk[0] / shrunk[2] == pytest.approx(15)
    assert sum(rules.staked(bets, "fullKelly")[0]) == pytest.approx(20)
    # What is already staked on the day is not taken back, and another match day has a limit of its own.
    later = [*bets, bet(ev=.5, odds=1.5, seen=2), bet(1, ev=.5, odds=1.5)]
    assert rules.staked(later, "eighthKelly")[0] == pytest.approx([*sizes, 0., 10.])


def test_a_stake_knows_nothing_of_later_results():
    first, last = bet(0, .2, 2., 1.), bet(3, .2, 2.)
    grown = rules.staked([first, last], "eighthKelly")[0][1]
    assert grown == pytest.approx(.025 * 102.5)
    assert rules.staked([first, {**last, "seen": first["start"] + timedelta(hours=2)}], "eighthKelly")[0][1] == pytest.approx(2.5)  # the match is not over
    sizes = rules.staked([first, bet(0, .2, 2., -1.), last], "percent")[0]
    assert sizes == rules.staked([first, bet(0, .2, 2., -1.), {**last, "profit": -1.}], "percent")[0]


def test_doubling_after_a_lost_day_ends_when_the_bank_cannot_cover_the_next():
    lost = [bet(day, profit=-1.) for day in range(9)]
    sizes, found = rules.staked(lost, "martingale")
    assert sizes == [1, 2, 4, 8, 16, 32, 0, 0, 0] and found["bank"] == 37 and found["broke"] == lost[6]["start"] and found["fall"] == 63 and found["flatFall"] == 9
    # Both bets of a day have the same stake, and a day that wins starts over.
    assert rules.staked([bet(0, profit=-1.), bet(1, profit=1.), bet(1, profit=-1.), bet(2)], "martingale")[0] == [1, 2, 2, 1]


def test_the_yield_is_per_unit_staked_with_the_match_as_the_unit():
    rows = [dict(match=f"m{i // 2}", profit=1. if i % 3 else -1.) for i in range(40)]
    assert rules.per_unit([(r["match"], 1., r["profit"]) for r in rows])[1:] == pytest.approx(measured(rows, "profit")[1:])
    assert rules.per_unit([("a", 3., 3.), ("b", 1., -1.)])[:2] == (4., .5) and rules.per_unit([("a", 0., 0.)]) == (0., None, None)


def test_a_page_shows_the_same_bets_with_other_stakes():
    shown = [dict(id=str(i), matchKey=str(i), startTime="2027-01-02T15:00:00Z", minutesBefore=1440, odds=2., ev=ev, profit=profit, closingOdds=1.6, status="won" if profit > 0 else "lost") for i, (ev, profit) in enumerate([(.2, 1.), (.1, -1.)])]
    assert staked(shown, None) == (shown, {}) and staked(shown, "nonsense") == (shown, {}) and "staked" not in _summary(shown)
    bets, found = staked(shown, "value")
    summary = _summary(bets)
    assert [b["profit"] for b in bets] == [2., -1.] and (summary["staked"], summary["profit"], summary["settled"]) == (3., 1., 2) and summary["roi"] == pytest.approx(1 / 3)
    assert summary["closeGain"] == pytest.approx(.25) and summary["closeTotal"] == pytest.approx(.75) == _curve(bets)[-1]["closing"] and found["staking"]["rule"] == "value"
    # A model that already stakes by value is counted from one unit.
    assert [b["profit"] for b in staked([{**b, "flat": p["profit"]} for b, p in zip(bets, shown)], "flat")[0]] == [1., -1.]
