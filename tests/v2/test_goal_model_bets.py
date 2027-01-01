from datetime import timedelta
from http import HTTPStatus
import json
import zlib

import pytest

pytest.importorskip("pandas")

from scripts.forward_v2 import watch_closing_window as watch
from tests.v2.test_bet365_bets import Table
from tests.v2.test_other_books import KEY, NOW, START, Database, fixture
from ullebets_v2.ev_model import asian_corners_model as am, corner_lines_model as lm, goals_model as gm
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
    ("half", "over", 3.75, (2, 2), .5), ("half", "under", 4, (2, 2), 0), ("handicap", "away", -.75, (2, 1), -.5), ("handicap", "away", .5, (1, 1), -1), ("handicap", "home", .5, (1, 1), 1.), ("result", "draw", 0, (1, 1), 1.), ("result", "home", 0, (0, 1), -1), ("result", "away", 0, (0, 1), 1.),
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
    monkeypatch.setattr(watch.goal_bets, "place", lambda *a, **k: 1 / 0 if "kind" in k else [dict(bet={}), dict(bet=None), dict(bet=dict(odds=2.))])
    assert watch.follow_bet365({}, [], NOW) == dict(calls=1, read=1, problem=None, standing_errors=1, goal_bets=1, asian_errors=1, lines_errors=1, adaptive_errors=1)


def test_the_job_is_wired():
    assert {c.GOAL_TIPS, c.GOAL_RESULTS, c.ASIAN_CORNER_TIPS, c.ASIAN_CORNER_RESULTS, c.CORNER_LINE_TIPS, c.CORNER_LINE_RESULTS} <= {row["collection"] for row in build_core_index_plan()}
    text = open(".github/workflows/collect-other-books.yml", encoding="utf-8").read()
    assert text.index("collect_other_books.py") < text.index("place_goal_bets.py \\\n          --dry-run") and text.count("place_goal_bets.py") >= 1
    assert set(goal_bets.KINDS) == {*goal_bets.PLACED, "fresh_goals", "fresh_corners", "team_corners", "corner_halves", "team_shots", "team_targets"} == {"goals", "asian_corners", "corner_lines", "adaptive_corners", "fresh_goals", "fresh_corners", "team_corners", "corner_halves", "team_shots", "team_targets"} and "goal_bets.KINDS.items()" in open("scripts/forward_v2/settle_count_bets.py", encoding="utf-8").read()


def corner_answer(at, over=2.2, under=1.7):
    market = lambda *odds: dict(odds=list(odds))  # noqa: E731
    two = lambda line, a, b: market(dict(name=line, header="Over", odds=str(a)), dict(name=line, header="Under", odds=str(b)))  # noqa: E731
    return dict(results=[dict(FI="77", asian_lines=dict(updated_at=str(at.timestamp()), sp={
        "asian_total_corners": two("10.5", 1.85, 1.95), "asian_corners": two("10.0,10.5", 1.9, 1.9), "1st_half_asian_corners": two("4.5", over, under), "corners_2_way": two("9.5", 3., 1.3),
        "asian_handicap_corners": market(dict(header="1", handicap="-1.5", odds="1.90"), dict(header="2", handicap="+1.5", odds="1.90"))}))])


def corner_event(over=1.95, under=1.95, **more):
    two = lambda line, a, b: {str(line): dict(points=line, over=a, under=b)}  # noqa: E731
    return dict(event_id=50, parent_id=5, league_id=9, league_name="England - Premier League Corners", home="Aston Villa (Corners)", away="Leeds United (Corners)", starts=START.strftime("%Y-%m-%dT%H:%M:%SZ"), periods=dict(
        num_0=dict(period_status=1, totals=two(10.5, 1.9, 1.9), spreads={"-1.5": dict(hdp=-1.5, home=1.9, away=1.9)}, team_total=dict(home=dict(points=5.5, over=1.9, under=1.9))),
        num_1=dict(period_status=1, totals=two(4.5, over, under))), **more)


def asian_world(db=None):
    db = db or world()
    at = NOW - timedelta(minutes=3)
    db[c.RAW_OTHER_BOOKS].rows[0] = raw("b1", "bet365", at, corner_answer(at), FI="77")
    old = db[c.RAW_OTHER_BOOKS].rows[-1]
    match = json.loads(zlib.decompress(old["payload"]))["events"][0]
    db[c.RAW_OTHER_BOOKS].rows[-1] = raw("p1", "pinnacle", old["fetched_at"], dict(events=[match, corner_event(), dict(corner_event(), event_id=51, league_name="Bookings", periods={})]), sport_id=1)
    return db


def go_corners(db, at=NOW):
    return goal_bets.place(db, at, write=True, kind=goal_bets.CORNERS, clock=lambda: at)


def test_asian_corners_are_read_without_the_ordinary_lines():
    assert set(gm.by_line(am.bet365_prices(corner_answer(NOW)))) == {("all", 10.5), ("all", 10.25), ("half", 4.5), ("handicap", -1.5)}
    assert am.pinnacle_prices(corner_event()) == {("all", 10.5): dict(over=1.9, under=1.9), ("half", 4.5): dict(over=1.95, under=1.95), ("handicap", -1.5): dict(home=1.9, away=1.9)}


def test_corners_are_judged_by_the_corners_of_the_same_match_and_apart_from_goals():
    db = asian_world()
    (tip,) = go_corners(db)
    bet = tip["bet"]
    assert (tip["_id"], tip["stat_key"], tip["pinnacle_id"], bet["scope"], bet["side"], bet["line"], bet["odds"]) == (f"{am.VERSION}:{KEY}", "cornerKicks", 5, "half", "over", 4.5, 2.2)
    assert go_corners(db) == [] and len(db[c.ASIAN_CORNER_TIPS].rows) == 1 and not db[c.GOAL_TIPS].rows
    # Only corners in the answer, so there is nothing for the goals.
    assert go(db) == []
    db = asian_world()
    db[c.RAW_OTHER_BOOKS].rows[-1] = raw("p1", "pinnacle", NOW, dict(events=[event()]), sport_id=1)
    assert go_corners(db) == []


@pytest.mark.parametrize("aside", [False, True])
def test_the_first_half_is_graded_on_the_first_half(aside):
    db = asian_world(corner_world()[0] if aside else None)
    (tip,) = go_corners(db)
    start = NOW - timedelta(hours=5)
    db[c.ASIAN_CORNER_TIPS].rows[0].update(match_start_time=start, observed_at=start - timedelta(hours=5))
    last = start - timedelta(minutes=30)
    db[c.RAW_OTHER_BOOKS].rows += [raw("b3", "bet365", last, corner_answer(last, 2., 1.8), FI="77"), raw("p2", "pinnacle", start - timedelta(hours=1), dict(events=[event(), corner_event(2., 1.9)]))]
    count = lambda period, home, away: [dict(match_key=tip["match_key"], stat_key="cornerKicks", period=period, scope=s, actual_value=v) for s, v in (("home", home), ("away", away), ("all", home + away))]  # noqa: E731
    table = c.CORNER_COUNTS if aside else c.MATCH_STATS_CANONICAL
    db[table], db[c.ASIAN_CORNER_RESULTS] = Table(count("ALL", 7, 5)), Table()
    settle = lambda: goal_bets.settle(db, NOW, dry_run=False, kind=goal_bets.CORNERS)  # noqa: E731
    assert settle() == dict(waiting=1, graded=0, dry_run=False)
    db[table].rows += count("1ST", 1, 3)
    assert settle()["graded"] == 1
    (row,) = db[c.ASIAN_CORNER_RESULTS].rows
    assert (row["profit"], row["score"], row["actual"], row["closing_odds"]) == (-1, dict(home=1, away=3), 4, 2.) and row["judge_says"]["chance"] == pytest.approx(1 / 2. - (1 / 2. + 1 / 1.9 - 1) / 2)
    body = dispatch_get(db, "/api/v1/bets/asian-corners", {"status": ["settled"]})[1]
    assert set(body["markets"]) == {"total", "half", "handicap"} and body["markets"]["half"]["settled"] == 1 and body["bets"][0]["stat"] == "cornerKicks" and body["bets"][0]["status"] == "lost"
    assert next(m for m in read_leaderboard(db, now=NOW)["models"] if m["model"] == "asianCorners")["settled"] == 1 and _cache_policy("/api/v1/bets/asian-corners") is not None


def line_answer(at, over=2.2, under=1.7):
    """Corners as bet365 sells them: one plain line, a whole number with Exactly, more such numbers, and one line per team."""
    market = lambda *odds: dict(odds=list(odds))  # noqa: E731
    row = lambda side, line, odds: dict(header=side, name=line, odds=str(odds))  # noqa: E731
    return dict(results=[dict(FI="77", main=dict(updated_at=str(at.timestamp()), sp=dict(
        corners=market(row("Over", "9", 2.0), row("Exactly", "9", 7.5), row("Under", "9", 2.25)), corners_2_way=market(row("Over", "9.5", 1.95), row("Under", "9.5", 1.8)),
        alternative_corners=market(row("Over", "11", over), row("Exactly", "11", 9), row("Under", "11", 1.4), row("Over", "12", 3.4), row("Under", "12", under), row("Over", "10.5", 9.)),
        team_corners=market(dict(header="1", handicap="Over 5.5", odds="1.85"), dict(header="1", handicap="Under 5.5", odds="1.85")),
        asian_total_corners=market(row("Over", "10.0,10.5", 9.)), multicorners=market(row("Over", "9.5", 9.)), corners_race=market(dict(header="1", name="3", odds="9")))))])


def line_event(over=1.95, under=1.95):
    event = corner_event()
    event["periods"]["num_0"].update(totals={str(line): dict(points=line, over=a, under=b) for line, a, b in ((9.5, 1.9, 1.95), (10., 1.9, 1.9), (11.5, over, under))},
                                     team_total=dict(home=dict(points=5.5, over=1.9, under=1.9), away=None))
    return event


def line_world():
    db = asian_world()
    at = NOW - timedelta(minutes=3)
    db[c.RAW_OTHER_BOOKS].rows[0] = raw("b1", "bet365", at, line_answer(at), FI="77")
    old = db[c.RAW_OTHER_BOOKS].rows[-1]
    db[c.RAW_OTHER_BOOKS].rows[-1] = raw("p1", "pinnacle", old["fetched_at"], dict(events=[event(), line_event()]), sport_id=1)
    return db


def test_a_whole_number_sold_with_exactly_is_the_half_line_beside_it():
    # Over 9 wins from ten corners and under 9 up to eight. The best odds stand where a line has two names.
    assert gm.by_line(lm.bet365_prices(line_answer(NOW))) == {("all", 9.5): dict(over=2.0, under=1.8), ("all", 8.5): dict(under=2.25), ("all", 11.5): dict(over=2.2, under=1.7), ("all", 10.5): dict(under=1.4),
                                                              ("all", 12.5): dict(over=3.4), ("home", 5.5): dict(over=1.85, under=1.85)}
    assert lm.pinnacle_prices(line_event()) == {("all", 9.5): dict(over=1.9, under=1.95), ("all", 10.): dict(over=1.9, under=1.9), ("all", 11.5): dict(over=1.95, under=1.95), ("home", 5.5): dict(over=1.9, under=1.9)}
    assert lm.pinnacle_prices(dict(periods=dict(num_0=dict(period_status=2)))) == {}


def test_the_best_line_is_bet_on_and_graded_apart_from_the_other_models():
    db = line_world()
    place = lambda: goal_bets.place(db, NOW, write=True, kind=goal_bets.LINES, clock=lambda: NOW)  # noqa: E731
    (tip,) = place()
    bet = tip["bet"]
    assert (tip["_id"], tip["stat_key"], bet["scope"], bet["side"], bet["line"], bet["odds"], round(bet["ev"], 4)) == (f"{lm.VERSION}:{KEY}", "cornerKicks", "all", "over", 11.5, 2.2, .1)
    assert place() == [] and len(db[c.CORNER_LINE_TIPS].rows) == 1 and not db[c.ASIAN_CORNER_TIPS].rows and not db[c.GOAL_TIPS].rows
    start = NOW - timedelta(hours=5)
    db[c.CORNER_LINE_TIPS].rows[0].update(match_start_time=start, observed_at=start - timedelta(hours=5))
    last = start - timedelta(minutes=30)
    db[c.RAW_OTHER_BOOKS].rows += [raw("b3", "bet365", last, line_answer(last, 2., 1.8), FI="77"), raw("p2", "pinnacle", start - timedelta(hours=1), dict(events=[event(), line_event(2., 1.9)]))]
    db[c.MATCH_STATS_CANONICAL] = Table([dict(match_key=KEY, stat_key="cornerKicks", period="ALL", scope=s, actual_value=v) for s, v in (("home", 7), ("away", 5), ("all", 12))])
    db[c.CORNER_LINE_RESULTS] = Table()
    assert goal_bets.settle(db, NOW, dry_run=False, kind=goal_bets.LINES) == dict(waiting=1, graded=1, dry_run=False)
    (row,) = db[c.CORNER_LINE_RESULTS].rows
    assert (row["profit"], row["actual"], row["closing_odds"]) == (pytest.approx(1.2), 12, 2.) and row["judge_says"]["chance"] == pytest.approx(1 / 2. - (1 / 2. + 1 / 1.9 - 1) / 2)
    body = dispatch_get(db, "/api/v1/bets/corner-lines", {"status": ["settled"]})[1]
    assert set(body["markets"]) == {"total", "team"} and body["markets"]["total"]["settled"] == 1 and body["bets"][0]["status"] == "won"
    assert next(m for m in read_leaderboard(db, now=NOW)["models"] if m["model"] == "cornerLines")["settled"] == 1 and _cache_policy("/api/v1/bets/corner-lines") is not None


@pytest.mark.parametrize(("league", "kinds"), [("league-one", {"goals", "asian_corners", "corner_lines", "adaptive_corners"}), ("ligue-2", {"corner_lines", "adaptive_corners"})])
def test_the_leagues_added_for_the_corner_lines_get_no_other_bets(league, kinds):
    answers = dict(goals=lambda: world(league=CORNER_LEAGUES[league].pinnacle[0]), asian_corners=asian_world, corner_lines=line_world, adaptive_corners=line_world)
    placed = set()
    for name, build in answers.items():
        db = build()
        for r in db[c.RAW_OTHER_BOOKS].rows:
            if r["source"] == "pinnacle":
                data = json.loads(zlib.decompress(r["payload"]))
                for e in data["events"]:
                    if e.get("parent_id") is None:
                        e["league_id"] = CORNER_LEAGUES[league].pinnacle[0]
                r["payload"] = zlib.compress(json.dumps(data).encode())
        db[c.OTHER_BOOK_LINKS].rows, db[c.FIXTURES_CANONICAL].rows = [], []
        db[c.CORNER_MATCHES] = Table([dict(fixture(), match_key="sofascore:9", league_key=league, bet365_id="77")])
        if any(t["bet"] for t in goal_bets.place(db, NOW, write=True, kind=goal_bets.KINDS[name], clock=lambda: NOW)):
            placed.add(name)
    assert placed == kinds


def test_the_leagues_followed_for_corners_keep_the_first_half_too():
    statistics = [dict(period=p, groups=[dict(statisticsItems=[dict(key="cornerKicks", homeValue=h, awayValue=a)])]) for p, h, a in (("ALL", 7, 5), ("1ST", 1, 3))]
    assert corner_leagues.corner_counts(statistics) == (7, 5) and corner_leagues.corner_counts(statistics, "1ST") == (1, 3) and corner_leagues.corner_counts(statistics[:1], "1ST") is None


def test_the_step_goes_on_with_the_other_kind_and_fails_afterwards(monkeypatch, capsys):
    from scripts.forward_v2 import place_goal_bets as step
    db = Database()
    monkeypatch.setattr(step.V2Config, "from_env", lambda root: None)
    monkeypatch.setattr(step, "ensure_v2_database", lambda config: None)
    monkeypatch.setattr(step, "get_database", lambda config: db)
    monkeypatch.setattr(step.goal_bets, "place", lambda db, now, write, kind: 1 / 0 if kind is goal_bets.GOALS else [])
    monkeypatch.setattr(step.sys, "argv", ["place_goal_bets.py", "--dry-run"])
    with pytest.raises(SystemExit, match="goals"):
        step.main()
    assert json.loads(capsys.readouterr().out.splitlines()[0]) == dict(goals=dict(failed="ZeroDivisionError"), asian_corners=dict(decisions=0, bets=0, by_market={}), corner_lines=dict(decisions=0, bets=0, by_market={}), adaptive_corners=dict(decisions=0, bets=0, by_market={}), lessons=dict(matches=0, lessons=0))
