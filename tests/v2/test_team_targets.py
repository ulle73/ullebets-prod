from datetime import timedelta
from http import HTTPStatus
import json
from math import sqrt
from pathlib import Path

import pytest

pytest.importorskip("pandas")

from tests.v2.test_average_model import average
from tests.v2.test_backtest import KICKOFF, NOW, SAVED, Files, build, database as lines_only, pack, page, row, sold
from tests.v2.test_bet365_bets import Table
from tests.v2.test_bet365_builder import answer, shots, side
from tests.v2.test_team_corners import played_match, two
from ullebets_v2.ev_model import average_model as am, backtest_models as bm, goals_model as gm, leaderboard_rules, team_corners_model as tm, team_form, team_shots_model as sm, team_target_model as rules
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.odds import goal_bets, target_bets
from ullebets_v2.odds.other_books import BET365, BET365DATA
from ullebets_v2.read_api.http import _cache_policy, dispatch_get
from ullebets_v2.read_api.leaderboard import SOURCES, _row
from ullebets_v2.storage import collections as c
from ullebets_v2.storage.indexes import build_core_index_plan
from ullebets_v2.verification import bet_alarm

KEY, HOURS = "sofascore:1", 20.


# --- The number ----------------------------------------------------------------------------------------------------------

def test_the_form_gives_shots_on_target():
    form = team_form.form([played_match("Arsenal", "Fulham"), played_match("Everton", "Chelsea")])
    home, away = team_form.targets(form, "E0", "Arsenal", "Fulham", (1.5, 1.1))
    every = team_form.shots(form, "E0", "Arsenal", "Fulham", (1.5, 1.1))
    assert 3 < home < 8 and 2 < away < 6 and home < every[0] and away < every[1]
    assert team_form.targets(form, "E0", "Arsenal", "Nobody", (1.5, 1.1)) is None and team_form.targets(form, "D1", "Bayern Munich", "Dortmund", (1.5, 1.1)) is None


def test_our_number_is_the_average_of_both_and_218_alone_without_the_form():
    said = dict(home=5., away=4., all=9.)
    assert rules.ours(said, (4., 4.84)) == pytest.approx((sqrt(20.), sqrt(4 * 4.84))) and rules.ours(said, None) == (5., 4.) and rules.ours({}, (4., 4.)) is None and rules.ours(None, None) is None


def test_the_locked_numbers():
    assert (rules.VERSION, rules.STAT, rules.OWN, rules.APART, rules.SAID) == ("targets_blend_v1", "shotsOnGoal", .5, .12, (.03, .97)) and gm.ODDS == (1.5, 4.) and gm.WORTH == .02
    assert rules.SPREAD == pytest.approx(dict(all=1.07555, home=1.10432, away=1.10432), abs=1e-5) and (rules.FIRST, rules.LAST) == (tm.FIRST, tm.LAST)
    assert team_form.TARGETS == pytest.approx((.27548, .36961, .09717, .07082, -.13285, .00129, .31438, .06853, .02509, .04834, -.03071, -.04677), abs=1e-5)


def test_shots_still_use_their_own_spread():
    lines = {("home", 14.5): two(over(14.5, 15., sm.SPREAD["home"]))}
    assert sm.means(lines)["home"] == pytest.approx(15.) and sm.means(lines, rules.SPREAD)["home"] != pytest.approx(15., abs=1e-3)


def test_bet365s_shots_on_target_near_kickoff_are_read():
    payload = sold(match_shots=[row("Over", "27.5", 1.9)], match_shots_on_target=[row("Over", "8.5", 1.9), row("Under", "8.5", 1.8)], team_shots_on_target=[row("1", "", 1.7, handicap="Over 4.5"), row("2", "", 2.1, handicap="Under 3.5")])
    assert gm.by_line(rules.bet365_prices(payload)) == {("all", 8.5): dict(over=1.9, under=1.8), ("home", 4.5): dict(over=1.7), ("away", 3.5): dict(under=2.1)}
    assert gm.by_line(sm.bet365_prices(payload)) == {("all", 27.5): dict(over=1.9)}


# --- From the stored lines to the bets -------------------------------------------------------------------------------------

def bet365(home=4.6, away=3.4, whole=None, high=None):
    """What bet365 sells when it expects these, with a margin. high: odds on over for the home team's upper line."""
    def sides(mean, line, scope):
        p = over(line, mean, rules.SPREAD[scope])
        return round(1 / (p + .03), 3), round(1 / (1 - p + .03), 3)
    whole = home + away if whole is None else whole
    o, u = sides(whole, 7.5, "all")
    rows = [row(team, "", odds, handicap=f"{side} {line}") for team, scope, mean in (("1", "home", home), ("2", "away", away)) for line in (3.5, 4.5) for side, odds in zip(("Over", "Under"), sides(mean, line, scope))]
    if high:
        rows = [r | dict(odds=str(high)) if (r["header"], r["handicap"]) == ("1", "Over 4.5") else r for r in rows]
    return sold(match_shots_on_target=[row("Over", "7.5", o), row("Under", "7.5", u)], team_shots_on_target=rows)


def database(payload=None, minutes=20, league="premier-league", **more):
    db = lines_only(league=league, **more)
    db[c.RAW_OTHER_BOOKS].rows.append(pack(raw_key="t", source=BET365, query=dict(FI="1000"), fetched_at=NOW - timedelta(minutes=minutes))(payload or bet365()))
    db[c.COUNT_MODELS] = Table([average(cutoff=NOW.timestamp() - 3600) | dict(matches={KEY: SAVED})])
    db[c.TEAM_TARGET_TIPS], db[c.TEAM_TARGET_RESULTS] = Table(), Table()
    return db


def change(db, payload):
    (raw,) = [r for r in db[c.RAW_OTHER_BOOKS].rows if r["raw_key"] == "t"]
    raw |= pack()(payload)


def go(db, write=True, now=NOW, files=None):
    _, rows = build(db, now=now, files=files)
    return target_bets.place(db, rows, now, write=write)


def tips(db):
    return {t["_id"].removeprefix(f"targets_blend_v1:{KEY}:"): t for t in db[c.TEAM_TARGET_TIPS].rows}


def test_a_bet_comes_from_the_lines_of_the_backtest_tab():
    db = database(bet365(home=3.6, away=2.6))
    go(db)
    (doc,) = [r for r in db[c.BACKTEST_LINES].rows if r["_id"] == KEY]
    counts = am.expected_counts(SAVED["shotsOnGoal"], doc["goals"], HOURS)
    number = sqrt(counts["home"] * doc["ours"]["shotsOnGoal"][0])
    tip = tips(db)["home"]
    bet = tip["bet"]
    assert bet["shots"]["bet365"] == pytest.approx(3.6, abs=.01) and bet["shots"]["ours"] == pytest.approx(number) and bet["shots"]["both"] == pytest.approx(sqrt(bet["shots"]["bet365"] * number))
    assert bet["probability"] == pytest.approx(over(bet["line"], bet["shots"]["both"], rules.SPREAD["home"])) and bet["side"] == "over" and bet["ev"] == pytest.approx(bet["probability"] * bet["odds"] - 1)
    assert (tip["stat_key"], tip["bet365_id"], tip["pinnacle_id"], tip["observed_at"], tip["match_start_time"]) == ("shotsOnGoal", "1000", 70, NOW - timedelta(minutes=20), KICKOFF)
    assert all(1.5 <= t["bet"]["odds"] <= 4 and t["bet"]["ev"] >= gm.WORTH for t in tips(db).values() if t["bet"]) and len(tips(db)) == len({t["bet"]["scope"] for t in tips(db).values()})


def test_the_tab_shows_the_same_number_as_the_bet():
    db = database(bet365(home=3.6, away=2.6))
    go(db)
    parts = page(db, [dict(stat_key="shotsOnGoal", scope="home", period="ALL", line=4.5, over_odds=2.9, under_odds=None, offer_key="o", event_id="77")])
    part, bet = parts["shotsOnGoal", "ALL", "home"], tips(db)["home"]["bet"]
    assert part["model"] == rules.VERSION and part["expected"] == pytest.approx(bet["shots"]["both"]) and part["least"] == bm.LEAST
    assert next(line["chance"] for line in part["lines"] if line["line"] == bet["line"]) == pytest.approx(bet["probability"])


def test_the_first_bet_on_a_part_stands():
    db = database(bet365(home=3.6, away=2.6))
    first = go(db)
    assert first and go(db) == [] and len(db[c.TEAM_TARGET_TIPS].rows) == len(first)
    kept = [dict(t) for t in db[c.TEAM_TARGET_TIPS].rows]
    change(db, bet365(home=3.6, away=2.6, high=3.9))
    go(db, now=NOW + timedelta(minutes=5))
    assert [t for t in db[c.TEAM_TARGET_TIPS].rows if t["_id"] in {k["_id"] for k in kept}] == kept


def test_a_match_without_a_bet_is_remembered_as_compared():
    db = database()
    _, (doc,) = build(db)
    counts = am.expected_counts(SAVED["shotsOnGoal"], doc["goals"], HOURS)
    number = [sqrt(counts[side] * n) for side, n in zip(("home", "away"), doc["ours"]["shotsOnGoal"])]
    change(db, bet365(*number))
    (seen,) = go(db)
    assert seen["_id"] == f"targets_blend_v1:{KEY}:seen" and seen["version"] == "targets_blend_v1_seen" and seen["bet"] is None and seen["compared"] >= 8 and go(db) == []


def test_old_odds_a_late_match_and_a_missing_number_give_no_bet():
    good = dict(payload=bet365(home=3.6, away=2.6))
    assert go(database(**good)) and not go(database(**good, minutes=70)) and not go(database(**good, sharp=False))
    assert not go(database(**good, start=NOW + timedelta(minutes=50))) and not go(database(**good, start=NOW + timedelta(hours=73)))
    missing = database(**good)
    missing[c.COUNT_MODELS].rows[0]["matches"] = {}
    assert not go(missing)
    missing[c.COUNT_MODELS].rows.clear()
    with pytest.raises(RuntimeError):
        go(missing)
    unlinked = database(**good)
    _, rows = build(unlinked)
    unlinked[c.OTHER_BOOK_LINKS].rows.clear()
    assert target_bets.place(unlinked, rows, NOW, write=True) == []


def test_lines_in_the_wrong_order_are_not_used():
    broken = sold(team_shots_on_target=[row("1", "", odds, handicap=f"{side} {line}") for line, pair in ((3.5, (2.6, 1.5)), (4.5, (1.5, 2.6))) for side, odds in zip(("Over", "Under"), pair)])
    assert go(database(broken)) == []


def test_218_alone_only_where_there_is_no_form():
    lower = bet365(home=3.6, away=2.6)
    abroad = database(lower)
    _, rows = build(abroad)
    rows[0]["ours"] = {}
    abroad[c.FIXTURES_CANONICAL].rows[0]["league_key"] = "allsvenskan"
    found = target_bets.place(abroad, rows, NOW, write=True)
    assert found and all(t["form"] is None for t in found) and found[0]["bet"]["shots"]["ours"] == pytest.approx(am.expected_counts(SAVED["shotsOnGoal"], found[0]["goals"], HOURS)[found[0]["bet"]["scope"]])
    assert go(database(lower), files=Files(down=("E0",))) == []  # the form exists in this league but could not be read


def test_a_dry_run_stores_nothing():
    db = database(bet365(home=3.6, away=2.6))
    assert go(db, write=False) and not db[c.TEAM_TARGET_TIPS].rows


def test_a_form_kept_before_the_shots_on_target_is_read_again():
    db, files = database(), Files()
    build(db, files=files)
    kept = next(r for r in db[c.BACKTEST_LINES].rows if r["_id"] == "form")
    kept["form"] = json.dumps({k: v for k, v in json.loads(kept["form"]).items() if k != "targets"})
    asked = len(files.asked)
    _, (doc,) = build(db, files=files)
    assert len(files.asked) == 2 * asked and doc["ours"]["shotsOnGoal"]


# --- Results -----------------------------------------------------------------------------------------------------------------

def graded(line_then=4.5):
    db = database(bet365(home=3.6, away=2.6))
    go(db)
    db[c.MATCH_STATS_CANONICAL] = Table([dict(match_key=KEY, stat_key="shotsOnGoal", period="ALL", scope=s, actual_value=v) for s, v in (("home", 7), ("away", 2), ("all", 9))])
    late = sold(team_shots_on_target=[row("1", "", 1.8, handicap=f"Over {line_then}"), row("1", "", 1.9, handicap=f"Under {line_then}")])
    db[c.RAW_OTHER_BOOKS].rows.append(pack(raw_key="late", source=BET365, query=dict(FI="1000"), fetched_at=KICKOFF - timedelta(minutes=40))(late))
    return db, goal_bets.settle(db, KICKOFF + timedelta(hours=6), dry_run=False, kind=goal_bets.TEAM_TARGETS)


def test_the_bets_are_graded_on_shots_on_target_and_the_page_shows_them():
    db, report = graded(line_then=5.5)
    tip = tips(db)["home"]
    result = db[c.TEAM_TARGET_RESULTS].find_one({"_id": tip["_id"]})
    assert report["graded"] == len(tips(db)) and (result["actual"], result["won"], result["score"], result["judge_says"]) == (7, True, dict(home=7, away=2), None)
    assert result["closing_odds"] is None and result["closing_moved"]["line"] == 5.5 and result["closing_chance"] > .5
    status, body = dispatch_get(db, "/api/v1/bets/team-targets", {})
    shown = next(b for b in body["bets"] if b["id"] == tip["_id"])
    assert status == HTTPStatus.OK and _cache_policy("/api/v1/bets/team-targets") is not None and (shown["status"], shown["stat"], shown["score"]) == ("won", "shotsOnGoal", dict(home=7, away=2))
    assert shown["worth"] == pytest.approx(tip["bet"]["odds"] * result["closing_chance"] - 1) and _row(tip, result, "bet365")["worth"] == pytest.approx(shown["worth"])
    assert dispatch_get(db, "/api/v1/bets/team-shots", {})[1]["bets"] == []


def test_every_line_near_kickoff_is_used_when_the_builder_was_read():
    db, _ = graded(line_then=5.5)
    tip = tips(db)["home"]
    line = str(tip["bet"]["line"])
    sold_late = answer(shots(side("Over", "1-0", (line, "1.7")), side("Under", "1-0", (line, "2.0")), name="Total Shots on Target"))
    db[c.RAW_OTHER_BOOKS].rows.append(pack(raw_key="z", source=BET365DATA, match_key=KEY, lines=1, query=dict(FI="1000"), fetched_at=KICKOFF - timedelta(minutes=30))(sold_late))
    said = goal_bets._last_at_bet365(db, tip, goal_bets.TEAM_TARGETS)
    assert said["closing_odds"] == 1.7 and "closing_moved" not in said and said["closing_chance"] == pytest.approx(.5 + (1 / 1.7 - 1 / 2.) / 2)


def test_it_is_wired():
    assert {c.TEAM_TARGET_TIPS, c.TEAM_TARGET_RESULTS} <= {r["collection"] for r in build_core_index_plan()} and SOURCES["teamTargets"] == (c.TEAM_TARGET_TIPS, c.TEAM_TARGET_RESULTS, "bet365")
    assert bet_alarm.TABLES[c.TEAM_TARGET_TIPS] == (c.TEAM_TARGET_RESULTS, "bet365") and c.TEAM_TARGET_TIPS not in bet_alarm.NO_LAST and goal_bets.KINDS["team_targets"] is goal_bets.TEAM_TARGETS and goal_bets.TEAM_TARGETS.last
    assert leaderboard_rules.MODELS == 26 and "target_bets.place" in Path("scripts/forward_v2/build_backtest_lines.py").read_text(encoding="utf-8")
