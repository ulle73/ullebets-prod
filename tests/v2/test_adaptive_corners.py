from datetime import timedelta

import pytest

from tests.v2.test_goal_model_bets import KEY, NOW, Table, event, line_answer, line_event, line_world, raw
from ullebets_v2.ev_model import adaptive_corners_model as model, corner_lines_model as lm, goals_model as gm
from ullebets_v2.odds import corner_lessons, goal_bets
from ullebets_v2.read_api.http import _cache_policy, dispatch_get
from ullebets_v2.read_api.leaderboard import read_leaderboard
from ullebets_v2.storage import collections as c


def place(db, at=NOW):
    return goal_bets.place(db, at, write=True, kind=goal_bets.ADAPTIVE, clock=lambda: at)


def test_it_starts_with_what_the_test_had_learned():
    said = model.learned([])
    assert (round(said["level"], 5), round(said["trust"], 5), said["matches"]) == (-.00038, -.08861, 2535)


def test_it_trusts_pinnacle_less_when_pinnacle_comes_back_towards_bet365():
    back, away = model.lesson([(.04, -.04), (-.04, .04)]), model.lesson([(.04, .04), (-.04, -.04)])
    start = model.learned([])["trust"]
    assert model.learned([back] * 50)["trust"] < start < model.learned([away] * 50)["trust"]
    # One match is one match, however many lines it has, and one without lines changes nothing.
    assert model.lesson([(.04, -.04)] * 3) == pytest.approx(model.lesson([(.04, -.04)])) and model.learned([model.lesson([])] * 9) == model.learned([])
    assert abs(model.learned([back])["trust"] - start) < .001


def test_the_chance_lies_between_the_two_bookmakers_and_the_stake_follows_the_worth():
    prices = lm.bet365_prices(line_answer(NOW))
    found = gm.compared(prices, NOW, [(NOW, lm.pinnacle_prices(line_event()))], NOW)
    out = {(o["scope"], o["line"], o["side"]): o for o in model.adjust(found, prices, dict(level=0., trust=-.5))}
    over = out["all", 11.5, "over"]
    ours = gm.chances("all", dict(over=2.2, under=1.7))["over"]
    assert over["pinnacle_chance"] == .5 and over["probability"] == pytest.approx((.5 + ours) / 2) and over["ev"] == pytest.approx(2.2 * over["probability"] - 1)
    assert over["probability"] + out["all", 11.5, "under"]["probability"] == pytest.approx(1)
    same = {(o["scope"], o["line"], o["side"]): o for o in model.adjust(found, prices, dict(level=0., trust=0.))}
    assert same["all", 11.5, "over"]["ev"] == pytest.approx(.1) and same["all", 11.5, "over"]["stake"] == pytest.approx(1.) and over["stake"] < 1
    # bet365 must sell both sides, or it has no chance of its own to compare with.
    one = [p for p in prices if (p["line"], p["side"]) != (11.5, "under")]
    assert not [o for o in model.adjust(gm.compared(one, NOW, [(NOW, lm.pinnacle_prices(line_event()))], NOW), one, dict(level=0., trust=0.)) if o["line"] == 11.5]


def test_a_match_is_learned_from_the_night_after():
    day = lambda h: NOW.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(hours=h)  # noqa: E731
    assert model.known_from(day(20)) == day(24) and model.known_from(day(21)) == day(24) and model.known_from(day(22)) == day(48)


def test_the_bet_is_placed_with_its_stake_graded_and_shown_apart_from_the_locked_model():
    db = line_world()
    db[c.ADAPTIVE_CORNER_LESSONS].rows = [dict(_id="x", known_from=NOW + timedelta(hours=1), **model.lesson([(.04, 9.)]))]  # not known yet, so not used
    (tip,) = place(db)
    bet, said = tip["bet"], model.learned([])
    assert tip["_id"] == f"{model.VERSION}:{KEY}" and tip["learned"] == said and (bet["side"], bet["line"], bet["odds"]) == ("over", 11.5, 2.2)
    chance = .5 + said["level"] + said["trust"] * (.5 - gm.chances("all", dict(over=2.2, under=1.7))["over"])
    assert bet["probability"] == pytest.approx(chance) and bet["stake"] == pytest.approx((2.2 * chance - 1) / .1)
    assert place(db) == [] and not db[c.CORNER_LINE_TIPS].rows
    db[c.ADAPTIVE_CORNER_LESSONS].rows.clear()
    start = NOW - timedelta(hours=5)
    db[c.ADAPTIVE_CORNER_TIPS].rows[0].update(match_start_time=start, observed_at=start - timedelta(hours=5))
    last = start - timedelta(minutes=30)
    db[c.RAW_OTHER_BOOKS].rows += [raw("b3", "bet365", last, line_answer(last, 2., 1.8), FI="77"), raw("p2", "pinnacle", start - timedelta(hours=1), dict(events=[event(), line_event(2., 1.9)]))]
    db[c.MATCH_STATS_CANONICAL] = Table([dict(match_key=KEY, stat_key="cornerKicks", period="ALL", scope=s, actual_value=v) for s, v in (("home", 7), ("away", 5), ("all", 12))])
    db[c.ADAPTIVE_CORNER_RESULTS] = Table()
    assert goal_bets.settle(db, NOW, dry_run=False, kind=goal_bets.ADAPTIVE)["graded"] == 1
    assert db[c.ADAPTIVE_CORNER_RESULTS].rows[0]["profit"] == pytest.approx(1.2)  # per unit, as for every model
    body = dispatch_get(db, "/api/v1/bets/adaptive", {"status": ["settled"]})[1]
    (row,), summary = body["bets"], body["summary"]
    assert row["profit"] == pytest.approx(1.2 * bet["stake"]) and row["flat"] == pytest.approx(1.2) and row["stake"] == bet["stake"] and row["pinnacleOdds"] == pytest.approx(2.)
    assert summary["staked"] == pytest.approx(bet["stake"]) and summary["roi"] == pytest.approx(1.2) and summary["expectedEv"] == pytest.approx(bet["ev"]) and body["curve"][0]["profit"] == round(row["profit"], 2)
    assert body["learned"]["pinnacle"] == pytest.approx(1 + said["trust"]) and body["learned"]["new"] == 0 and _cache_policy("/api/v1/bets/adaptive") is not None
    board = read_leaderboard(db, now=NOW)
    mine = next(m for m in board["models"] if m["model"] == "adaptive")
    assert mine["settled"] == 1 and mine["profit"] == pytest.approx(1.2) and board["stakes"]["all"]["profit"]["bets"] == 0  # its bets are mostly those of the locked model


def test_the_result_is_per_unit_staked():
    from ullebets_v2.read_api.bet365_goals import _by_stake
    row = lambda n, stake, profit: dict(matchKey=str(n), stake=stake, profit=stake * profit, ev=stake / 10, odds=2., closingOdds=None, status="won" if profit > 0 else "lost")  # noqa: E731
    found = _by_stake([row(1, 2., 1.), row(2, .5, -1.), row(3, .5, -1.)])
    assert (found["staked"], found["profit"], found["roi"], found["low"]) == (3., 1., pytest.approx(1 / 3), None) and found["expectedEv"] == pytest.approx((.4 + .05) / 3)
    many = _by_stake([row(n, 1., 1. if n % 2 else -1.) for n in range(100)])
    assert many["low"] < many["roi"] == 0 < many["high"] == pytest.approx(.196, abs=.002)


def test_every_match_played_gives_one_lesson_that_never_changes(monkeypatch):
    db = line_world()
    start = NOW - timedelta(hours=5)
    monkeypatch.setattr(model, "SINCE", start - timedelta(days=1))
    for table in (c.FIXTURES_CANONICAL, c.OTHER_BOOK_LINKS):
        for r in db[table].rows:
            r["start_time"] = start
    early, last = start - timedelta(hours=6), start - timedelta(minutes=40)
    moved = lambda e: {**e, "starts": start.strftime("%Y-%m-%dT%H:%M:%SZ")}  # noqa: E731
    db[c.RAW_OTHER_BOOKS].rows = [raw("b1", "bet365", early, line_answer(early), FI="77"), raw("p1", "pinnacle", early, dict(events=[moved(event()), moved(line_event())])),
                                  raw("b2", "bet365", last, line_answer(last, 3., 1.3), FI="77"), raw("p2", "pinnacle", last, dict(events=[moved(event()), moved(line_event(2.1, 1.8))]))]
    assert corner_lessons.learn(db, NOW, write=False) == dict(matches=1, lessons=1) and not db[c.ADAPTIVE_CORNER_LESSONS].rows
    assert corner_lessons.learn(db, NOW, write=True) == dict(matches=1, lessons=1)
    (row,) = db[c.ADAPTIVE_CORNER_LESSONS].rows
    ours, judge = gm.by_line(lm.bet365_prices(line_answer(early))), [lm.pinnacle_prices(e) for e in (line_event(), line_event(2.1, 1.8))]
    lines = [name for name in judge[0] if name in ours and gm.chances(name[0], ours[name]) and gm.chances(name[0], judge[0][name])]
    moves = [(gm.chances(n[0], judge[0][n])["over"] - gm.chances(n[0], ours[n])["over"], gm.chances(n[0], judge[1][n])["over"] - gm.chances(n[0], judge[0][n])["over"]) for n in lines]
    assert row["lines"] == len(lines) >= 2 and {k: row[k] for k in model.SUMS} == pytest.approx(model.lesson(moves)) and row["move"] != 0
    assert corner_lessons.learn(db, NOW, write=True) == dict(matches=0, lessons=0)
    assert goal_bets.lessons(db, NOW) == ([row] if row["known_from"] <= NOW else []) and goal_bets.lessons(db, NOW + timedelta(days=1)) == [row]


def test_a_match_without_a_last_price_teaches_nothing():
    at = NOW - timedelta(hours=6)
    sharp = [(at, lm.pinnacle_prices(line_event()))]
    assert corner_lessons.moves([(at, line_answer(at))], sharp, NOW) == []
    late = NOW - timedelta(minutes=50)
    assert corner_lessons.moves([(late, line_answer(late))], [(late, lm.pinnacle_prices(line_event()))], NOW) == []  # the first price must be earlier than the last
