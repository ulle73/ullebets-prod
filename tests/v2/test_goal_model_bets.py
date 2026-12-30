from datetime import timedelta
from http import HTTPStatus
import json
import zlib

import pytest

pytest.importorskip("pandas")

from scripts.forward_v2 import watch_closing_window as watch
from tests.v2.test_bet365_bets import Table
from tests.v2.test_other_books import KEY, NOW, START, Database, fixture
from ullebets_v2.ev_model import goals_model as gm
from ullebets_v2.odds import corner_leagues, goal_bets
from ullebets_v2.odds.other_books import LEAGUES
from ullebets_v2.read_api.http import _cache_policy, dispatch_get
from ullebets_v2.read_api.leaderboard import read_leaderboard
from ullebets_v2.storage import collections as c
from ullebets_v2.storage.indexes import build_core_index_plan
from ullebets_v2.support.corner_leagues import CORNER_LEAGUES


def answer(at, over=2.2, under=1.7, line="2.5"):
    """What bet365 answers: total goals, a handicap, 1X2 and one team's goals, read at a time."""
    market = lambda *odds: dict(odds=list(odds))  # noqa: E731
    return dict(results=[dict(FI="77", main=dict(updated_at=str(at.timestamp()), sp=dict(
        goals_over_under=market(dict(name=line, header="Over", odds=str(over)), dict(name=line, header="Under", odds=str(under))),
        asian_handicap=market(dict(header="1", handicap="-0.5,-1.0", odds="1.90"), dict(header="2", handicap="+0.5,+1.0", odds="1.90")),
        draw_no_bet=market(dict(name="1", odds="1.40"), dict(name="2", odds="2.75")),
        full_time_result=market(dict(name="1", odds="1.80"), dict(name="Draw", odds="3.60"), dict(name="2", odds="4.20")),
    )), others=[dict(updated_at=str(at.timestamp()), sp=dict(team_total_goals=market(dict(header="1", handicap="Over 1.5", odds="1.85"), dict(header="1", handicap="Under 1.5", odds="1.85"))))])])


def event(over=1.95, under=1.95, number=5, league=None, **more):
    return dict(event_id=number, parent_id=None, league_id=league or LEAGUES["premier-league"][1], home="Aston Villa", away="Leeds United", starts=START.strftime("%Y-%m-%dT%H:%M:%SZ"),
                periods=dict(num_0=dict(period_status=1, totals={"2.5": dict(points=2.5, over=over, under=under)}, money_line=dict(home=1.8, draw=3.8, away=4.5),
                                        spreads={"-0.75": dict(hdp=-.75, home=1.95, away=1.95)}, team_total=dict(home=dict(points=1.5, over=1.9, under=1.95), away=None))), **more)


def raw(name, source, at, payload, **query):
    return dict(raw_key=name, source=source, kind="goals" if source == "pinnacle" else "track", query=query, fetched_at=at, payload=zlib.compress(json.dumps(payload).encode()))


def world(age=timedelta(minutes=3), over=2.2, sharp=timedelta(minutes=10), **more):
    return Database({
        c.RAW_OTHER_BOOKS: Table([raw("b1", "bet365", NOW - age, answer(NOW - age, over=over), FI="77"), raw("list", "bet365", NOW, {}, league_id=1),
                                  raw("p1", "pinnacle", NOW - sharp, dict(events=[event(**more), dict(event_id=6, parent_id=5)]), sport_id=1)]),
        c.OTHER_BOOK_LINKS: Table([dict(match_key=KEY, bet365_id="77", start_time=START)]), c.FIXTURES_CANONICAL: Table([fixture()]), c.GOAL_TIPS: Table(), c.GOAL_RESULTS: Table(),
    })


def go(db, at=NOW, write=True):
    return goal_bets.place(db, at, write=write, clock=lambda: at)


def test_both_bookmakers_are_read_the_same_way():
    ours, theirs = gm.by_line(gm.bet365_prices(answer(NOW))), gm.pinnacle_prices(event())
    assert ours == {("all", 2.5): dict(over=2.2, under=1.7), ("handicap", -.75): dict(home=1.9, away=1.9), ("handicap", 0.): dict(home=1.4, away=2.75),
                    ("result", 0.): dict(home=1.8, draw=3.6, away=4.2), ("home", 1.5): dict(over=1.85, under=1.85)}
    assert set(theirs) == {("all", 2.5), ("handicap", -.75), ("result", 0.), ("home", 1.5)} and gm.pinnacle_prices(dict(periods=dict(num_0=dict(period_status=2)))) == {}
    assert gm.chances("all", dict(over=1.95, under=1.95)) == dict(over=.5, under=.5) and gm.chances("result", dict(home=1.8, away=4.5)) is None
    assert gm.number("2.50,3.00") == 2.75


@pytest.mark.parametrize(("scope", "side", "line", "score", "paid"), [
    ("all", "over", 2.5, (2, 1), 1.), ("all", "under", 2.5, (2, 1), -1), ("all", "over", 3, (2, 1), 0), ("all", "over", 2.75, (2, 1), .5), ("all", "under", 2.75, (2, 1), -.5),
    ("home", "over", 1.5, (2, 0), 1.), ("away", "over", 1.5, (2, 0), -1), ("handicap", "home", -1, (2, 1), 0), ("handicap", "away", -1, (2, 1), 0), ("handicap", "home", -.75, (2, 1), .5),
    ("handicap", "away", -.75, (2, 1), -.5), ("handicap", "away", .5, (1, 1), -1), ("handicap", "home", .5, (1, 1), 1.), ("result", "draw", 0, (1, 1), 1.), ("result", "home", 0, (0, 1), -1), ("result", "away", 0, (0, 1), 1.),
])
def test_every_kind_of_bet_is_paid_right(scope, side, line, score, paid):
    assert gm.profit(dict(scope=scope, side=side, line=line, odds=2.), *score) == paid


def test_the_best_bet_is_stored_once_and_stands():
    db = world()
    assert len(go(db, write=False)) == 1 and not db[c.GOAL_TIPS].rows
    (tip,) = go(db)
    bet = tip["bet"]
    assert (tip["_id"], bet["scope"], bet["side"], bet["line"], bet["odds"], bet["other_odds"], bet["fair_odds"]) == (f"{gm.VERSION}:{KEY}", "all", "over", 2.5, 2.2, 1.95, 2.)
    assert bet["ev"] == pytest.approx(.1) and tip["pinnacle_id"] == 5 and tip["bet365_id"] == "77" and tip["stage"] == "1d"
    db[c.RAW_OTHER_BOOKS].rows.append(raw("b2", "bet365", NOW + timedelta(minutes=5), answer(NOW + timedelta(minutes=5), over=2.6), FI="77"))
    assert go(db, NOW + timedelta(minutes=6)) == [] and len(db[c.GOAL_TIPS].rows) == 1


def test_a_match_without_a_bet_is_noted_once_and_looked_at_again():
    db = world(over=1.9)
    (seen,) = go(db)
    assert seen["bet"] is None and seen["_id"].endswith(":seen") and seen["version"] != gm.VERSION and go(db) == []
    later = NOW + timedelta(minutes=9)
    db[c.RAW_OTHER_BOOKS].rows.append(raw("b2", "bet365", later, answer(later), FI="77"))
    (tip,) = go(db, later)
    assert tip["bet"]["odds"] == 2.2 and len(db[c.GOAL_TIPS].rows) == 2


def test_nothing_is_compared_across_time_or_after_kickoff():
    # The two were read too far apart, the answer is old, Pinnacle was not read, the match is about to begin, it has begun.
    assert go(world(sharp=timedelta(minutes=24))) == [] and go(world(age=timedelta(minutes=61), sharp=timedelta(minutes=61))) == []
    alone, off = world(), world()
    alone[c.RAW_OTHER_BOOKS].rows.pop()
    off[c.FIXTURES_CANONICAL].rows[0]["status_type"] = "postponed"
    assert go(alone) == [] and go(off) == []
    for before in (timedelta(minutes=4), -timedelta(minutes=1)):
        db = world()
        db[c.FIXTURES_CANONICAL].rows[0]["start_time"] = NOW + before
        assert go(db) == []


def test_odds_that_are_too_long_are_left_alone():
    assert gm.options([dict(scope="all", side="over", line=5.5, odds=4.2, ev=.2), dict(scope="all", side="over", line=.5, odds=1.4, ev=.2), dict(scope="all", side="over", line=2.5, odds=2., ev=.019)]) == []


def corner_world():
    key, league = "sofascore:9", CORNER_LEAGUES["league-one"]
    db = world(league=league.pinnacle[0])
    db[c.OTHER_BOOK_LINKS].rows, db[c.FIXTURES_CANONICAL].rows = [], []
    db[c.CORNER_MATCHES] = Table([dict(fixture(), match_key=key, league_key="league-one", bet365_id="77")])
    return db, key


def test_the_leagues_followed_for_corners_take_part():
    db, key = corner_world()
    (tip,) = go(db)
    assert tip["match_key"] == key and tip["league_key"] == "league-one"
    # so bet365's last odds and the score are fetched as well
    assert corner_leagues.with_bets(db, db[c.CORNER_MATCHES].rows, "bet365") == {key}


def graded(score=(2, 1), db=None):
    db = db or world()
    go(db)
    start = NOW - timedelta(hours=5)
    db[c.GOAL_TIPS].rows[0].update(match_start_time=start, observed_at=start - timedelta(hours=5))
    last = start - timedelta(minutes=30)
    db[c.RAW_OTHER_BOOKS].rows += [raw("b3", "bet365", last, answer(last, over=2., under=1.8), FI="77"), raw("b4", "bet365", last, answer(last, over=9.), FI="78"), raw("b5", "bet365", start, answer(start, over=9.), FI="77"),
                                   raw("p2", "pinnacle", start - timedelta(hours=1), dict(events=[event(2., 1.9)]))]
    table = c.CORNER_MATCHES if db[c.CORNER_MATCHES].rows else c.MATCH_RESULTS_CANONICAL
    if table == c.CORNER_MATCHES:
        db[table].rows[0].update(home_score=score[0], away_score=score[1])
    else:
        db[table] = Table([dict(match_key=KEY, status_type="finished", home_score=score[0], away_score=score[1])])
    return db


def test_a_bet_is_graded_once_with_both_bookmakers_last_odds():
    db = graded()
    assert goal_bets.settle(db, NOW, dry_run=True)["graded"] == 1 and not db[c.GOAL_RESULTS].rows
    assert goal_bets.settle(db, NOW, dry_run=False) == dict(waiting=1, graded=1, dry_run=False)
    (row,) = db[c.GOAL_RESULTS].rows
    fair = lambda one, two: 1 / one - (1 / one + 1 / two - 1) / 2  # noqa: E731
    assert (row["won"], row["profit"], row["actual"], row["score"], row["closing_odds"]) == (True, 1.2, 3, dict(home=2, away=1), 2.)
    assert row["closing_chance"] == pytest.approx(fair(2., 1.8)) and row["judge_says"]["chance"] == pytest.approx(fair(2., 1.9))
    assert goal_bets.settle(db, NOW, dry_run=False)["waiting"] == 0
    found = next(m for m in read_leaderboard(db, now=NOW)["models"] if m["model"] == "goals")
    assert found["worth"]["average"] == pytest.approx(2.2 * fair(2., 1.8) - 1) and found["books"]["bet365"]["profit"] == 1.2


def test_a_match_without_a_score_waits_and_a_line_that_is_gone_has_no_last_odds():
    db = graded()
    db[c.MATCH_RESULTS_CANONICAL].rows[0]["home_score"] = None
    assert goal_bets.settle(db, NOW, dry_run=False) == dict(waiting=1, graded=0, dry_run=False)
    db[c.MATCH_RESULTS_CANONICAL].rows[0]["home_score"] = 0
    next(r for r in db[c.RAW_OTHER_BOOKS].rows if r["raw_key"] == "b3")["payload"] = zlib.compress(json.dumps(answer(NOW, line="3.5")).encode())
    goal_bets.settle(db, NOW, dry_run=False)
    (row,) = db[c.GOAL_RESULTS].rows
    assert (row["won"], row["profit"], row["closing_odds"], row["closing_chance"]) == (False, -1, None, None)


def test_a_corner_league_is_graded_on_its_own_score():
    db = graded(db=corner_world()[0])
    assert goal_bets.settle(db, NOW, dry_run=False)["graded"] == 1
    (bet,) = dispatch_get(db, "/api/v1/bets/goals", {})[1]["bets"]
    assert bet["cornerLeague"] and bet["status"] == "won"


def test_money_back_is_neither_won_nor_lost():
    db = graded()
    db[c.GOAL_TIPS].rows[0]["bet"]["line"] = 3.
    goal_bets.settle(db, NOW, dry_run=False)
    status, body = dispatch_get(db, "/api/v1/bets/goals", {"status": ["settled"]})
    (bet,) = body["bets"]
    assert status == HTTPStatus.OK and (bet["status"], bet["profit"], bet["closingOdds"], bet["worth"]) == ("returned", 0, None, None)
    assert body["returned"] == 1 and body["summary"]["settled"] == 1 and body["summary"]["won"] == 0


def test_the_page_can_ask_for_it():
    db = graded()
    goal_bets.settle(db, NOW, dry_run=False)
    body = dispatch_get(db, "/api/v1/bets/goals", {})[1]
    (bet,) = body["bets"]
    assert body["needed"] == 300 and body["judged"] == 1 and body["markets"]["total"]["settled"] == 1 and body["markets"]["result"]["bets"] == 0
    assert bet["stat"] == "goals" and bet["score"] == dict(home=2, away=1) and bet["fairOdds"] == 2. and "model" not in bet and "expected" not in bet and body["worth"]["bets"] == 1
    assert _cache_policy("/api/v1/bets/goals") is not None and dispatch_get(Database(), "/api/v1/bets/goals", {})[1]["bets"] == []


def test_the_watch_places_goals_even_when_the_other_model_fails(monkeypatch):
    monkeypatch.setattr(watch.bet365_track, "track", lambda *a: dict(calls=1, read=1, problem=None))
    monkeypatch.setattr(watch.standing_lines, "place", lambda *a, **k: 1 / 0)
    monkeypatch.setattr(watch.goal_bets, "place", lambda *a, **k: [dict(bet={}), dict(bet=None), dict(bet=dict(odds=2.))])
    assert watch.follow_bet365({}, [], NOW) == dict(calls=1, read=1, problem=None, standing_errors=1, goal_bets=1)


def test_the_job_is_wired():
    assert {c.GOAL_TIPS, c.GOAL_RESULTS} <= {row["collection"] for row in build_core_index_plan()}
    text = open(".github/workflows/collect-other-books.yml", encoding="utf-8").read()
    assert text.index("collect_other_books.py") < text.index("place_goal_bets.py \\\n          --dry-run") and text.count("place_goal_bets.py") >= 1
    assert '"goals": goal_bets.settle(' in open("scripts/forward_v2/settle_count_bets.py", encoding="utf-8").read()
