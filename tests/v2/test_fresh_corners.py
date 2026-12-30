from datetime import timedelta
from http import HTTPStatus

import pytest

pytest.importorskip("pandas")

from tests.v2.test_bet365_bets import Table
from tests.v2.test_fresh_goals import KICKOFF, Source, go, market, world
from tests.v2.test_goal_model_bets import event, line_answer, raw
from tests.v2.test_other_books import NOW, Database
from ullebets_v2.ev_model import corner_lines_model, fresh_corners_model as fc
from ullebets_v2.odds import corner_leagues, goal_bets
from ullebets_v2.read_api.http import _cache_policy, dispatch_get
from ullebets_v2.storage import collections as c
from ullebets_v2.storage.indexes import build_core_index_plan
from ullebets_v2.verification import bet_alarm

ALL, HOME, AWAY = 10803, 101428, 101480  # over 9.5 in the match, over 4.5 for the home team and over 2.5 for the away team


def corners(whole=(1.9, 1.9), home=(1.9, 1.9), away=(1.9, 1.9), **more):
    return {**market(*whole, ALL), **market(*home, HOME), **market(*away, AWAY), **more}


def source(ours, sharp=None):
    return Source({n: ours for n in range(8)}, {n: sharp or corners((1.95, 1.95), (1.95, 1.95), (1.95, 1.95)) for n in range(8)})


def tips(db, n=0):
    return {t["_id"].removeprefix(f"fresh_corners_v1:sofascore:{n}"): t for t in db[c.FRESH_CORNER_TIPS].rows if t["match_key"] == f"sofascore:{n}"}


def test_each_part_of_the_match_gets_its_own_bet_and_no_call_is_added():
    db, asked = world(), source(corners((2.2, 1.7), (1.7, 2.3), (1.9, 1.9)))
    report, _ = go(db, asked)
    assert report["calls"] == 2 and len(asked.asked) == 3 and (report["corner_matches"], report["corner_bets"], report["compared"], report["bets"]) == (8, 16, 0, 0)
    found = tips(db)
    assert set(found) == {":all", ":home"} and not db[c.FRESH_GOAL_TIPS].rows
    assert [(t["bet"]["scope"], t["bet"]["side"], t["bet"]["line"], t["bet"]["odds"]) for t in found.values()] == [("all", "over", 9.5, 2.2), ("home", "under", 4.5, 2.3)]
    assert found[":home"]["stat_key"] == "cornerKicks" and found[":home"]["bet"]["ev"] == pytest.approx(.15) and {o["scope"] for o in found[":home"]["options"]} == {"home"}


def test_a_part_keeps_its_first_bet_and_the_others_can_get_one_later():
    db = world()
    go(db, source(corners((2.2, 1.7))))
    assert set(tips(db)) == {":all"}
    report, _ = go(db, source(corners((2.6, 1.5), away=(2.1, 1.75))), NOW + timedelta(hours=3, minutes=1))
    assert report["corner_bets"] == 8 and {k: t["bet"]["odds"] for k, t in tips(db).items()} == {":all": 2.2, ":away": 2.1}


def test_a_match_without_a_bet_is_remembered_once():
    db = world()
    assert go(db, source(corners()))[0]["corner_bets"] == 0 and set(tips(db)) == {":seen"} and tips(db)[":seen"]["version"] == "fresh_corners_v1_seen"
    go(db, source(corners()), NOW + timedelta(hours=3, minutes=1))
    assert set(tips(db)) == {":seen"}
    go(db, source(corners((2.2, 1.7))), NOW + timedelta(hours=3, minutes=1) + timedelta(minutes=50))
    assert set(tips(db)) == {":seen"}  # read less than three hours before, so not asked again


def test_a_match_without_a_bet_can_get_one_at_the_next_reading():
    db = world()
    go(db, source(corners()))
    go(db, source(corners((2.2, 1.7))), NOW + timedelta(hours=3, minutes=1))
    assert set(tips(db)) == {":seen", ":all"}


def test_the_best_line_of_a_part_is_taken_and_goals_are_bet_on_beside_it():
    db = world()
    ours = {**corners((2.05, 1.75)), **market(2.4, 1.6, ALL + 4), **market(2.2, 1.7)}
    sharp = {**corners((1.95, 1.95)), **market(2.1, 1.8, ALL + 4), **market(1.95, 1.95)}
    report, _ = go(db, source(ours, sharp))
    assert (report["bets"], report["corner_bets"]) == (8, 8) and tips(db)[":all"]["bet"]["line"] == 10.5 and len(tips(db)[":all"]["options"]) == 2
    assert db[c.FRESH_GOAL_TIPS].rows[0]["bet"]["scope"] == "all" and db[c.FRESH_GOAL_TIPS].rows[0]["stat_key"] == "goals"


def test_a_dry_run_stores_nothing():
    db = world()
    assert go(db, source(corners((2.2, 1.7))), write=False)[0]["corner_bets"] == 8 and not db[c.FRESH_CORNER_TIPS].rows


def test_every_bet_is_graded_by_its_own_part_and_shown():
    db = world()
    go(db, source(corners((2.2, 1.7), (1.7, 2.3), (2.2, 1.7))))
    db[c.MATCH_STATS_CANONICAL].rows += [dict(match_key="sofascore:0", stat_key="cornerKicks", period="ALL", scope=s, actual_value=v) for s, v in (("home", 6), ("away", 4), ("all", 10))]
    corner = {**event(number=5000), "parent_id": 1000, "league_name": "England - Premier League Corners", "starts": KICKOFF.strftime("%Y-%m-%dT%H:%M:%SZ"),
              "periods": dict(num_0=dict(period_status=1, totals={"9.5": dict(points=9.5, over=1.8, under=2.12)}))}
    whole = {**event(number=1000), "starts": KICKOFF.strftime("%Y-%m-%dT%H:%M:%SZ")}
    db[c.RAW_OTHER_BOOKS].rows.append(raw("p9", "pinnacle", KICKOFF - timedelta(hours=1), dict(events=[whole, corner])))
    assert goal_bets.settle(db, KICKOFF + timedelta(hours=6), dry_run=False, kind=goal_bets.FRESH_CORNERS)["graded"] == 3
    got = {r["_id"].rpartition(":")[2]: r for r in db[c.FRESH_CORNER_RESULTS].rows}
    assert {k: (r["actual"], r["won"]) for k, r in got.items()} == {"all": (10, True), "home": (6, False), "away": (4, True)}
    assert got["all"]["judge_says"]["chance"] == pytest.approx(goal_bets.gm.chances("all", dict(over=1.8, under=2.12))["over"]) and got["home"]["judge_says"] is None
    status, body = dispatch_get(db, "/api/v1/bets/fresh-corners", {})
    assert status == HTTPStatus.OK and body["summary"]["bets"] == 24 and body["summary"]["settled"] == 3 and body["judged"] == 8 and body["needed"] == 300
    assert body["markets"]["total"]["settled"] == 1 and body["markets"]["team"]["settled"] == 2 and _cache_policy("/api/v1/bets/fresh-corners") is not None


def test_the_last_odds_come_from_the_same_answers_as_for_the_other_corner_lines():
    assert fc.bet365_prices is corner_lines_model.bet365_prices and fc.pinnacle_prices is corner_lines_model.pinnacle_prices and goal_bets.FRESH_CORNERS.last
    assert ("all", 9.5) in goal_bets.gm.by_line(fc.bet365_prices(line_answer(NOW)))


@pytest.mark.parametrize("table", [c.FRESH_GOAL_TIPS, c.FRESH_CORNER_TIPS])
def test_matches_in_the_leagues_followed_for_corners_are_counted_when_only_these_models_have_a_bet(table):
    match = dict(match_key="m", start_time=NOW, league_key="league-one")
    db = Database({table: Table([dict(match_key="m", match_start_time=NOW, bet=dict(book="bet365"))])})
    assert [t["match_key"] for t in corner_leagues._bets(db, [match])] == ["m"]
    assert corner_leagues.with_bets(db, [match], "bet365") == ({"m"} if table == c.FRESH_CORNER_TIPS else set())  # the goals use Pinnacle's last odds


def test_it_is_wired():
    plan = {row["collection"] for row in build_core_index_plan()}
    assert {c.FRESH_CORNER_TIPS, c.FRESH_CORNER_RESULTS} <= plan and bet_alarm.TABLES[c.FRESH_CORNER_TIPS] == (c.FRESH_CORNER_RESULTS, "bet365")
    assert {c.FRESH_GOAL_TIPS, c.FRESH_CORNER_TIPS} <= set(bet_alarm.NO_LAST)
