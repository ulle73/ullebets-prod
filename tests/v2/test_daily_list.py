from datetime import timedelta
from http import HTTPStatus
from pathlib import Path

import pytest

pytest.importorskip("pandas")

from tests.v2.test_backtest import KICKOFF, NOW, build, pack, page, row, sold, unibet
from tests.v2.test_bet365_bets import Table
from tests.v2.test_team_targets import KEY, bet365, change, database as with_targets
from ullebets_v2.ev_model import daily_list as rules, leaderboard_rules, team_corners_model as tm
from ullebets_v2.ev_model.backtest_models import LEAST, ODDS
from ullebets_v2.odds import daily_bets, goal_bets
from ullebets_v2.odds.other_books import BET365
from ullebets_v2.read_api.daily_bets import read_daily
from ullebets_v2.read_api.http import _cache_policy, dispatch_get
from ullebets_v2.read_api.leaderboard import SOURCES
from ullebets_v2.storage import collections as c
from ullebets_v2.storage.indexes import build_core_index_plan
from ullebets_v2.verification import bet_alarm

LOW = dict(home=3.6, away=2.6)  # bet365 expects fewer shots on target than we do


def bet(odds, ev=.05, fresh=True, **more):
    return dict(odds=odds, ev=ev, fresh=fresh, half=None, scope="all", line=9.5, side="over") | more


# --- The rule ---------------------------------------------------------------------------------------------------------------

def test_the_locked_numbers():
    assert (rules.VERSION, rules.NEAR, rules.BOOKS, ODDS, LEAST) == ("daily_list_v1", 2., ("bet365", "unibet"), (1.5, 4.), .02)
    assert rules.MODELS == ("shots_blend_v1", "targets_blend_v1", "corners_blend_v1", "corner_halves_v1") and leaderboard_rules.LOOKS == (100, 300)
    assert rules.LIMIT == pytest.approx(1.96, abs=.001) and (rules.FIRST, rules.LAST, rules.EARLIEST, rules.LATEST) == (tm.FIRST, tm.LAST, tm.EARLIEST, tm.LATEST)


def test_the_line_nearest_two_is_taken_and_not_the_one_worth_most():
    near, rich = bet(2.1, .03), bet(3.8, .3)
    assert rules.pick(dict(bet365=[rich, near])) == [near, rich]
    assert rules.pick(dict(bet365=[bet(1.9, .03), bet(2.1, .06)]))[0]["ev"] == .06  # as near on both sides, so the one worth more
    assert rules.pick(dict(bet365=[bet(1.49), bet(4.01), bet(2., .0199)])) == [] and len(rules.pick(dict(bet365=[bet(1.5), bet(4.), bet(2., .02)]))) == 3


def test_unibet_only_fills_in():
    ours, theirs = bet(3.5), bet(2.)
    assert rules.pick(dict(unibet=[theirs], bet365=[ours])) == [ours] and rules.pick(dict(unibet=[theirs], bet365=[bet(2., 0.)])) == [theirs] and rules.pick(dict(unibet=[theirs])) == [theirs]
    assert rules.pick(dict(unibet=[theirs], bet365=[ours | dict(fresh=False)])) == []  # bet365 has something, it only has to be read again
    assert rules.pick(dict(bet365=[bet(2., fresh=False), ours])) == [ours] and rules.pick({}) == []


# --- From the tab to the list -------------------------------------------------------------------------------------------------

def database(payload=None, offers=(), at=20, **more):
    db = with_targets(payload or bet365(**LOW), **more)
    db[c.DAILY_TIPS], db[c.DAILY_RESULTS] = Table(), Table()
    db[c.MARKET_OFFERS] = Table([o | dict(match_key=KEY, updated_at=NOW - timedelta(minutes=at)) for o in offers])
    return db


def go(db, write=True, now=NOW, rows=None):
    return daily_bets.place(db, rows or build(db, now=now)[1], now, write=write)


def test_a_bet_is_a_line_of_the_tab_with_the_same_chance():
    db = database()
    (tip,) = go(db)
    chosen = tip["bet"]
    assert (tip["_id"], tip["stat_key"], tip["model"], tip["observed_at"], tip["match_start_time"], tip["bet365_id"]) == (f"daily_list_v1:{KEY}:shotsOnGoal", "shotsOnGoal", "targets_blend_v1", NOW - timedelta(minutes=20), KICKOFF, "1000")
    part = page(db, [])["shotsOnGoal", "ALL", dict(all="total").get(chosen["scope"], chosen["scope"])]
    line = next(r for r in part["lines"] if r["line"] == chosen["line"])
    assert chosen["probability"] == pytest.approx(line["chance"] if chosen["side"] == "over" else 1 - line["chance"]) and chosen["odds"] == line["bet365"][chosen["side"]] and chosen["expected"] == part["expected"]
    assert chosen["ev"] == pytest.approx(chosen["odds"] * chosen["probability"] - 1) and chosen["book"] == "bet365" and "fresh" not in chosen and "half" not in chosen
    assert all(abs(chosen["odds"] - 2) <= abs(o["odds"] - 2) for o in tip["options"]) and len(tip["options"]) > 1 and tip["compared"] >= len(tip["options"])
    assert db[c.DAILY_TIPS].rows == [tip]


def test_the_first_bet_on_a_statistic_stands():
    db = database()
    first = [dict(t) for t in go(db)]
    change(db, bet365(**LOW, high=2.))
    assert go(db, now=NOW + timedelta(minutes=5)) == [] and db[c.DAILY_TIPS].rows == first


def test_corners_and_their_halves_are_one_statistic():
    db = database()
    now = sold(corners_2_way=[row("Over", "9.5", 2.6), row("Under", "9.5", 1.5)], team_corners=[row("1", "", 2.9, handicap="Over 5.5"), row("1", "", 1.4, handicap="Under 5.5")])
    db[c.RAW_OTHER_BOOKS].rows.append(pack(raw_key="k", source=BET365, query=dict(FI="1000"), fetched_at=NOW - timedelta(minutes=10))(now))
    _, (doc,) = build(db)
    doc["bet365"].append(dict(stat="cornerKicks", period="1ST", scope="all", at=NOW - timedelta(minutes=10), rows=[[4.5, 2.3, 1.5]]))
    found = {t["stat_key"]: t for t in go(db, rows=[doc])}
    corners = found["cornerKicks"]
    assert set(found) == {"cornerKicks"} and {o.get("half") for o in corners["options"]} == {None, "first"}
    assert (corners["bet"]["half"], corners["bet"]["odds"], corners["model"]) == ("first", 2.3, "corner_halves_v1")


def test_old_odds_are_not_bet_on():
    assert go(database()) and not go(database(minutes=70)) and not go(database(minutes=70, offers=[unibet("shotsOnGoal", "home", 3.5, 2.4)]))
    db = database()
    _, (doc,) = build(db)
    assert not go(db, rows=[doc | dict(pinnacle_at=NOW - timedelta(minutes=61))]) and not go(db, rows=[doc | dict(pinnacle_at=None)])


def test_unibet_is_used_when_bet365_has_nothing_and_its_odds_are_new():
    fair = dict(home=8., away=6.)  # far more than we expect, and the odds on under are too low to play
    poor = bet365(**fair)
    for name in ("match_shots_on_target", "team_shots_on_target"):
        for r in poor["results"][0]["main"]["sp"][name]["odds"]:
            r["odds"] = "1.3"
    offers = [unibet("shotsOnGoal", "home", 3.5, 2.4), unibet("shotsOnGoal", "home", 4.5, 3.9)]
    (tip,) = go(database(poor, offers=offers))
    assert (tip["bet"]["book"], tip["bet"]["odds"], tip["bet"]["event_id"], tip["bet"]["offer_key"]) == ("unibet", 2.4, "77", offers[0]["offer_key"]) and tip["observed_at"] == NOW - timedelta(minutes=20)
    assert not go(database(poor, offers=offers, at=61))


def test_matches_that_are_left_out():
    assert not go(database(start=NOW + timedelta(minutes=50))) and not go(database(start=NOW + timedelta(hours=73))) and not go(database(sharp=False))
    db = database()
    _, (doc,) = build(db)
    assert not go(db, rows=[doc | dict(ours={})])  # the result files of the league could not be read
    db[c.OTHER_BOOK_LINKS].rows.clear()
    assert not go(db, rows=[doc])


def test_218_is_never_on_the_list():
    db = database(offers=[unibet("offsides", "total", 3.5, 3.)], league="a-league-men")
    found = go(db)
    assert all(t["model"] in rules.MODELS for t in found) and "average_218" not in rules.MODELS


def test_a_dry_run_stores_nothing():
    db = database()
    assert go(db, write=False) and not db[c.DAILY_TIPS].rows


# --- Results --------------------------------------------------------------------------------------------------------------------

def graded(book="bet365", half=None, stat="shotsOnGoal", **more):
    db = database()
    (tip,) = go(db)
    tip["stat_key"] = stat
    tip["bet"] |= dict(book=book, scope="home", side="over", line=4.5, odds=2.2, **more)
    if half:
        tip["bet"]["half"] = half
    db[c.DAILY_TIPS].rows = [tip]
    counts = lambda period, home, away: [dict(match_key=KEY, stat_key=stat, period=period, scope=s, actual_value=v) for s, v in (("home", home), ("away", away), ("all", home + away))]  # noqa: E731
    db[c.MATCH_STATS_CANONICAL] = Table(counts("ALL", 7, 2) + counts("1ST", 3, 1) + counts("2ND", 4, 1))
    late = sold(team_shots_on_target=[row("1", "", 1.8, handicap="Over 4.5"), row("1", "", 1.9, handicap="Under 4.5")])
    db[c.RAW_OTHER_BOOKS].rows.append(pack(raw_key="late", source=BET365, query=dict(FI="1000"), fetched_at=KICKOFF - timedelta(minutes=40))(late))
    db[c.MARKET_SNAPSHOTS] = Table([dict(match_key=KEY, stat_key=stat, period="ALL", scope="home", line=4.5, over_odds=1.9, snapshot_time=KICKOFF - timedelta(minutes=15), snapshot_key="s")])
    return db, tip, daily_bets.settle(db, KICKOFF + timedelta(hours=6), dry_run=False)


def test_a_bet_at_bet365_is_graded_with_its_last_odds():
    db, tip, report = graded()
    (result,) = db[c.DAILY_RESULTS].rows
    assert report == dict(waiting=1, graded=1, dry_run=False) and (result["_id"], result["stat_key"], result["actual"], result["won"], result["profit"], result["closing_odds"]) == (tip["_id"], "shotsOnGoal", 7, True, 1.2, 1.8)
    assert result["closing_chance"] == pytest.approx(.5 + (1 / 1.8 - 1 / 1.9) / 2) and daily_bets.settle(db, KICKOFF + timedelta(hours=7), dry_run=False)["waiting"] == 0


def test_a_bet_at_unibet_is_graded_with_unibets_last_odds():
    db, _, _ = graded("unibet")
    (result,) = db[c.DAILY_RESULTS].rows
    assert result["closing_odds"] == 1.9 and result["closing_chance"] == pytest.approx(1 / 1.9 - leaderboard_rules.FEE["unibet", "shotsOnGoal"])


@pytest.mark.parametrize("book", ["bet365", "unibet"])
def test_a_bet_on_a_half_is_graded_on_that_half_and_has_no_last_odds(book):
    db, _, _ = graded(book, half="second", stat="cornerKicks")
    (result,) = db[c.DAILY_RESULTS].rows
    assert (result["score"], result["won"], result["profit"], result["closing_odds"]) == (dict(home=4, away=1), False, -1., None)


def test_a_dry_run_grades_without_storing():
    db, _, _ = graded()
    db[c.DAILY_RESULTS].rows.clear()
    assert daily_bets.settle(db, KICKOFF + timedelta(hours=6), dry_run=True)["graded"] == 1 and not db[c.DAILY_RESULTS].rows


# --- The page --------------------------------------------------------------------------------------------------------------------

def shown(db, **query):
    status, body = dispatch_get(db, "/api/v1/bets/daily", {name: [value] for name, value in query.items()})
    assert status == HTTPStatus.OK
    return body


def test_the_list_says_what_the_odds_are_now():
    db = database()
    (tip,) = go(db)
    assert read_daily(db, now=NOW)["bets"][0]["latest"] is None  # the same reading
    (doc,) = [r for r in db[c.BACKTEST_LINES].rows if r["_id"] == KEY]
    part = next(p for p in doc["bet365"] if (p["stat"], p["period"], p["scope"]) == ("shotsOnGoal", "ALL", tip["bet"]["scope"]))
    part["at"], part["rows"] = NOW + timedelta(hours=2), [[tip["bet"]["line"], 1.72, 1.72]]
    (found,) = read_daily(db, now=NOW)["bets"]
    assert found["latest"] == dict(at="2027-01-09T11:00:00Z", odds=1.72) and (found["model"], found["status"], found["book"], found["worth"]) == ("teamTargets", "open", "bet365", None)
    part["rows"] = [[tip["bet"]["line"] + 5, 1.72, 1.72]]
    assert read_daily(db, now=NOW)["bets"][0]["latest"] is None  # the line is gone
    assert read_daily(db, now=KICKOFF + timedelta(hours=1))["bets"][0]["latest"] is None


def test_the_list_has_one_result():
    db, tip, _ = graded()
    body = shown(db)
    (found,) = body["bets"]
    assert (body["counts"], body["looks"], body["verdict"]["status"], body["verdict"]["next"]) == (dict(pending=0, settled=1), [100, 300], "early", 100)
    assert (found["status"], found["score"], found["profit"]) == ("won", dict(home=7, away=2), 1.2) and body["worth"] == dict(bets=1, average=pytest.approx(found["worth"]))
    assert body["summary"]["settled"] == body["stats"]["shotsOnGoal"]["settled"] == body["books"]["bet365"]["settled"] == 1 and body["books"]["unibet"]["settled"] == 0
    assert shown(db, status="pending")["bets"] == [] and len(shown(db, status="settled")["bets"]) == 1 and shown(database())["bets"] == []


def test_the_answer_comes_at_the_looks_with_its_own_limit():
    rows = [dict(match=f"m{i}", start=f"2027-01-{i:04}", id=str(i), profit=1.2 if i % 2 else -1., worth=.05 + (.25 if i % 2 else -.25)) for i in range(100)]
    strict, own = (leaderboard_rules.verdict(rows, limit) for limit in (leaderboard_rules.LIMIT, rules.LIMIT))
    assert leaderboard_rules.verdict(rows) == strict and leaderboard_rules.LIMIT > rules.LIMIT
    assert leaderboard_rules.verdict(rows[:99], rules.LIMIT)["status"] == "early" and strict["status"] != "early" and own["status"] != "early"


def test_it_is_wired():
    assert {c.DAILY_TIPS, c.DAILY_RESULTS} <= {r["collection"] for r in build_core_index_plan()} and bet_alarm.TABLES[c.DAILY_TIPS] == (c.DAILY_RESULTS, None) and c.DAILY_TIPS in bet_alarm.NO_LAST
    assert _cache_policy("/api/v1/bets/daily") is not None and not any(c.DAILY_TIPS in found for found in SOURCES.values()) and leaderboard_rules.MODELS == 26  # its bets are in the rows of their models already
    job, grading = (Path(f"scripts/forward_v2/{name}.py").read_text(encoding="utf-8") for name in ("build_backtest_lines", "settle_count_bets"))
    assert job.index("target_bets.place") < job.index("daily_bets.place") and "daily_bets.settle" in grading
    for name in ("other_books", "bet365_builder"):
        assert "TEAM_TARGET_TIPS, DAILY_TIPS) for r" in (text := Path(f"src/ullebets_v2/odds/{name}.py").read_text(encoding="utf-8")) or "CORNER_HALF_TIPS, DAILY_TIPS) for r" in text
    assert goal_bets.TEAM_SHOTS in daily_bets.KINDS.values()
