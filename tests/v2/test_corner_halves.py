from datetime import timedelta
from http import HTTPStatus

import pytest

pytest.importorskip("pandas")

from tests.v2.test_bet365_bets import Table
from tests.v2.test_fresh_goals import SECRET, market
from tests.v2.test_team_corners import KICKOFF, NOW, OURS, SHARP, Answers, Files, database as teams_only, ladder, two
from ullebets_v2.ev_model import corner_halves_model as hm, goals_model as gm, team_corners_model as tm
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.odds import corner_leagues, fresh_goals as fg, goal_bets
from ullebets_v2.read_api.http import _cache_policy, dispatch_get
from ullebets_v2.storage import collections as c
from ullebets_v2.storage.indexes import build_core_index_plan
from ullebets_v2.verification import bet_alarm

NUMBERS = dict(first_all=101535, first_home=101637, first_away=101677, second_all=101720, second_home=101822, second_away=101862)
WHOLE = dict(all=dict(pinnacle=10., ours=11., both=10.5), home=dict(pinnacle=6., ours=6.5, both=6.2), away=dict(pinnacle=4., ours=4.5, both=4.4))


# --- How many corners come in each half ----------------------------------------------------------------------------------

def test_the_halves_add_up_to_the_whole_match_and_the_teams_to_the_match():
    for sold in (None, 4.6):
        m = hm.split(WHOLE, sold)
        assert m["first", "all"] + m["second", "all"] == pytest.approx(10.5)
        for half in hm.HALVES:
            assert m[half, "home"] + m[half, "away"] == pytest.approx(m[half, "all"])
    # Pinnacle's own line for the first half sets its level, moved as much as our number moves the whole match.
    assert m["first", "all"] == pytest.approx(4.6 * 10.5 / 10.)


def test_without_a_line_for_the_first_half_the_teams_get_their_locked_part_of_it():
    m = hm.split(WHOLE, None)
    assert m["first", "all"] == pytest.approx((6.2 * hm.SHARE["home"] + 4.4 * hm.SHARE["away"]) * 10.5 / 10.6)
    assert m["first", "home"] / m["first", "away"] == pytest.approx(6.2 * hm.SHARE["home"] / (4.4 * hm.SHARE["away"]))
    assert m["second", "home"] / m["second", "away"] == pytest.approx(6.2 * (1 - hm.SHARE["home"]) / (4.4 * (1 - hm.SHARE["away"])))


def test_the_number_comes_back_from_pinnacles_lines_for_the_first_half():
    lines = {("first_all", line): two(over(line, 4.7, hm.SPREAD["all"])) for line in (3.5, 4.5, 5.5)}
    assert hm.first_half(lines) == pytest.approx(4.7, abs=1e-6)
    # A whole line, a line that says little, half a line and other parts are left out.
    odd = {("first_all", 5.): two(.9), ("first_all", 12.5): two(.02), ("first_all", 6.5): dict(over=2.), ("all", 9.5): two(.5), ("first_home", 2.5): two(.5)}
    assert hm.first_half({**lines, **odd}) == pytest.approx(4.7, abs=1e-6) and hm.first_half(odd) is None


def test_the_locked_numbers():
    assert hm.SPREAD == pytest.approx(dict(all=1.0689, home=1.1872, away=1.1872), abs=1e-4) and hm.SHARE == pytest.approx(dict(home=.4698, away=.4632), abs=1e-4)
    assert hm.PARTS == ("first_all", "first_home", "first_away", "second_all", "second_home", "second_away") == tuple(NUMBERS) and (hm.FIRST, hm.LAST) == (tm.FIRST, tm.LAST)


def test_what_is_expected_holds_the_whole_match_and_the_half():
    lines = ladder(5.6, 4.3)
    said, whole = hm.expected(lines, (6.4, 4.)), tm.expected(lines, (6.4, 4.))
    assert {k: v for k, v in said["second", "home"].items() if k != "half"} == whole["home"] and said["first", "home"]["half"] + said["second", "home"]["half"] == pytest.approx(whole["home"]["both"], rel=.01)
    assert hm.expected({k: v for k, v in lines.items() if k[0] != "gap"}, None) is None and hm.expected(lines, None)["first", "all"]["ours"] is None


# --- From the answers to the bets ----------------------------------------------------------------------------------------

def half_market(part, line, above, under):
    return market(above, under, NUMBERS[part] + int(4 * (line - .5)))


HALVES = {**half_market("first_home", 2.5, 2.4, 1.6), **half_market("second_home", 2.5, 2.1, 1.75), **half_market("second_all", 4.5, 2.3, 1.62), **half_market("first_away", 1.5, 1.1, 1.12)}


def database():
    db = teams_only()
    db[c.CORNER_HALF_TIPS], db[c.CORNER_HALF_RESULTS] = Table(), Table()
    return db


def go(db, halves=HALVES, sharp=SHARP, files=None, write=True, source=None):
    return fg.run(db, SECRET, NOW, write=write, transport=source or Answers({**OURS, **halves}, sharp), clock=lambda: NOW, sleep=lambda _: None, get=files or Files((12, 3)))


def tips(db, n=0):
    return {t["_id"].removeprefix(f"corner_halves_v1:sofascore:{n}:"): t for t in db[c.CORNER_HALF_TIPS].rows if t["match_key"] == f"sofascore:{n}"}


def test_the_numbers_of_the_markets():
    for part, first in NUMBERS.items():
        assert fg.OVERS[str(first)] == ("cornerKicks", part, .5) and fg.OVERS[str(first + 8)] == ("cornerKicks", part, 2.5)
    assert len(fg.OVERS) == 9 + 39 + 30 + 30 + 33 + 2 * (30 + 20 + 20) + 101 + 2 * 91  # no number means two things


def test_each_half_and_team_gets_its_own_bet_from_the_same_answers():
    db, files = database(), Files((12, 3))
    source = Answers({**OURS, **HALVES}, SHARP)
    report, _ = go(db, source=source, files=files)
    assert report["calls"] == 2 and len(source.asked) == 3 and len(files.asked) == 18 and report["problem"] is None and report["half_matches"] == 8 and report["half_bets"] == 24
    got = tips(db)
    assert got.keys() == {"first_home", "second_home", "second_all"}
    bet, whole = got["first_home"]["bet"], db[c.TEAM_CORNER_TIPS].find_one({"_id": "corners_blend_v1:sofascore:0:home"})["bet"]
    assert (bet["half"], bet["scope"], bet["side"], bet["line"], bet["odds"], bet["other_odds"], bet["form_until"]) == ("first", "home", "over", 2.5, 2.4, None, "2027-01-02")
    assert {k: v for k, v in bet["corners"].items() if k != "half"} == whole["corners"] and bet["probability"] == pytest.approx(over(2.5, bet["corners"]["half"], hm.SPREAD["home"]))
    assert bet["ev"] == pytest.approx(bet["probability"] * 2.4 - 1) and bet["their_chance"] == pytest.approx(.5 + (1 / 2.4 - 1 / 1.6) / 2)
    assert all(1.5 <= t["bet"]["odds"] <= 4 and t["bet"]["ev"] >= gm.WORTH for t in db[c.CORNER_HALF_TIPS].rows)


def test_pinnacles_line_for_the_first_half_moves_both_halves():
    plain, moved = database(), database()
    go(plain)
    sold = two(over(4.5, 5.6, hm.SPREAD["all"]))
    go(moved, sharp={**SHARP, **half_market("first_all", 4.5, sold["over"], sold["under"])})
    before, after = tips(plain), tips(moved)
    assert after["first_home"]["bet"]["corners"]["half"] > before["first_home"]["bet"]["corners"]["half"] and after["first_home"]["bet"]["corners"]["both"] == before["first_home"]["bet"]["corners"]["both"]
    assert "second_all" not in after or after["second_all"]["bet"]["corners"]["half"] < before["second_all"]["bet"]["corners"]["half"]


def test_the_other_models_do_not_see_the_halves():
    with_halves, without = database(), database()
    go(with_halves), go(without, halves={})
    assert with_halves[c.TEAM_CORNER_TIPS].rows and with_halves[c.FRESH_CORNER_TIPS].rows
    for table in (c.TEAM_CORNER_TIPS, c.FRESH_CORNER_TIPS, c.FRESH_GOAL_TIPS):
        assert with_halves[table].rows == without[table].rows
    assert not without[c.CORNER_HALF_TIPS].rows


def test_a_later_reading_adds_only_what_was_not_bet_on():
    db = database()
    first = {k: v for k, v in HALVES.items() if int(k) < 101800}
    go(db, halves=first)
    assert set(tips(db)) == {"first_home", "second_all"}
    later = NOW + timedelta(hours=3, minutes=1)
    fg.run(db, SECRET, later, write=True, transport=Answers({**OURS, **HALVES, **half_market("first_home", 2.5, 2.8, 1.45)}, SHARP), clock=lambda: later, sleep=lambda _: None, get=Files((12, 3)))
    assert set(tips(db)) == {"first_home", "second_all", "second_home"} and tips(db)["first_home"]["bet"]["odds"] == 2.4


def test_a_fault_in_the_halves_stops_nothing_else(monkeypatch):
    db = database()
    monkeypatch.setattr(hm, "split", lambda *_: 1 / 0)
    report, _ = go(db)
    assert report["problem"] == "corner halves: ZeroDivisionError" and report["team_bets"] > 0 and db[c.TEAM_CORNER_TIPS].rows and not db[c.CORNER_HALF_TIPS].rows


def test_when_the_results_cannot_be_read_neither_model_bets():
    db = database()
    report, _ = go(db, files=Files(down=("E0",)))
    assert report["problem"] == "team corners: OSError" and report["corner_bets"] > 0 and not db[c.CORNER_HALF_TIPS].rows


def test_a_dry_run_stores_nothing():
    db = database()
    assert go(db, write=False)[0]["half_bets"] > 0 and not db[c.CORNER_HALF_TIPS].rows


# --- Results --------------------------------------------------------------------------------------------------------------

def counted(key="sofascore:0", whole=(7, 2), first=(2, 1), second=None):
    periods = dict(ALL=whole, **{"1ST": first}, **({"2ND": second} if second else {}))
    return [dict(match_key=key, stat_key="cornerKicks", period=p, scope=s, actual_value=v) for p, (h, a) in periods.items() for s, v in (("home", h), ("away", a), ("all", h + a))]


def settle(db, kind=goal_bets.CORNER_HALVES):
    return goal_bets.settle(db, KICKOFF + timedelta(hours=6), dry_run=False, kind=kind)


@pytest.mark.parametrize("source, second", [(c.MATCH_STATS_CANONICAL, (5, 1)), (c.CORNER_COUNTS, None)])
def test_each_bet_is_graded_on_its_own_half(source, second):
    db = database()
    go(db)
    db[source].rows += counted(second=second)
    assert settle(db)["graded"] == 3
    got = {r["_id"].rpartition(":")[2]: (r["actual"], r["score"], r["profit"]) for r in db[c.CORNER_HALF_RESULTS].rows}
    assert got == dict(first_home=(2, dict(home=2, away=1), -1.), second_home=(5, dict(home=5, away=1), 1.1), second_all=(6, dict(home=5, away=1), 1.3))
    assert all(r["closing_odds"] is None and r["closing_chance"] is None and r["judge_says"] is None for r in db[c.CORNER_HALF_RESULTS].rows)


@pytest.mark.parametrize("rows", [counted(second=(4, 1)), counted(first=(8, 0)), [r for r in counted() if r["period"] == "ALL"], [r for r in counted(second=(5, 1)) if r["period"] != "ALL"]])
def test_halves_that_do_not_add_up_or_are_missing_are_not_graded(rows):
    db = database()
    go(db)
    db[c.MATCH_STATS_CANONICAL].rows += rows
    assert settle(db) == dict(waiting=24, graded=0, dry_run=False)


def test_a_line_on_the_whole_match_is_never_taken_for_the_halfs_last_odds():
    whole = {("all", 5.5): dict(over=1.1, under=7.), ("home", 2.5): dict(over=1.2, under=4.5)}
    assert gm.last(dict(half="second", scope="all", line=5.5, side="over"), whole)[0] == 1.1  # it would be, so the model reads none
    assert hm.pinnacle_prices(dict(periods=dict(num_0=dict()))) == {} and hm.bet365_prices(dict(odds=[])) == [] and goal_bets.CORNER_HALVES.last is False


def test_the_page_shows_each_half():
    db = database()
    go(db)
    db[c.MATCH_STATS_CANONICAL].rows += counted()
    settle(db)
    status, body = dispatch_get(db, "/api/v1/bets/corner-halves", {})
    assert status == HTTPStatus.OK and body["summary"]["settled"] == 3 and {k: v["bets"] for k, v in body["markets"].items()} == dict(half=8, second=16) and body["worth"]["bets"] == 0
    shown = next(b for b in body["bets"] if b["matchKey"] == "sofascore:0" and b["half"] == "second" and b["scope"] == "home")
    assert (shown["status"], shown["profit"], shown["score"]) == ("won", 1.1, dict(home=5, away=1)) and shown["corners"].keys() == {"pinnacle", "ours", "both", "half"}
    assert _cache_policy("/api/v1/bets/corner-halves") is not None
    assert all("half" not in b for b in dispatch_get(db, "/api/v1/bets/team-corners", {})[1]["bets"])


def test_it_is_wired():
    assert {c.CORNER_HALF_TIPS, c.CORNER_HALF_RESULTS} <= {row["collection"] for row in build_core_index_plan()}
    assert bet_alarm.TABLES[c.CORNER_HALF_TIPS] == (c.CORNER_HALF_RESULTS, "bet365") and c.CORNER_HALF_TIPS in bet_alarm.NO_LAST and goal_bets.KINDS["corner_halves"].rules is hm
    # The corners are counted for its matches in the leagues followed for corners, but no last odds are asked for.
    db = database()
    db[c.CORNER_HALF_TIPS].rows.append(dict(match_key="m", match_start_time=KICKOFF, bet=dict(book="bet365")))
    assert [t["match_key"] for t in corner_leagues._bets(db, [dict(match_key="m")])] == ["m"] and corner_leagues.with_bets(db, [dict(match_key="m")], "bet365") == set()
