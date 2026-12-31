from datetime import date, timedelta
from http import HTTPStatus
from math import sqrt

import pytest

pytest.importorskip("pandas")

from tests.v2.test_bet365_bets import Table
from tests.v2.test_corner_halves import database as others_only
from tests.v2.test_fresh_goals import SECRET, market
from tests.v2.test_team_corners import ENGLISH, KICKOFF, NOW, OURS, SHARP, Answers, Files, played_match, two
from ullebets_v2.ev_model import corner_halves_model as hm, goals_model as gm, team_corners_model as tm, team_form, team_shots_model as sm
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.odds import fresh_goals as fg, goal_bets, other_books, team_corners
from ullebets_v2.read_api.http import _cache_policy, dispatch_get
from ullebets_v2.read_api.leaderboard import SOURCES, _row
from ullebets_v2.storage import collections as c
from ullebets_v2.storage.indexes import build_core_index_plan
from ullebets_v2.verification import bet_alarm

NUMBERS = dict(all=105229, home=106097, away=106279)


# --- How many shots ------------------------------------------------------------------------------------------------------

def test_the_form_gives_shots_beside_the_corners():
    matches = [played_match("Arsenal", "Fulham"), played_match("Everton", "Chelsea")]
    form = team_form.form(matches)
    home, away = team_form.shots(form, "E0", "Arsenal", "Fulham", (1.5, 1.1))
    assert 10 < home < 22 and 6 < away < 16 and home > team_form.corners(form, "E0", "Arsenal", "Fulham", (1.5, 1.1))[0]
    assert team_form.shots(form, "E0", "Arsenal", "Nobody", (1.5, 1.1)) is None and team_form.shots(form, "D1", "Bayern Munich", "Dortmund", (1.5, 1.1)) is None
    assert form["shots"]["level"].keys() == form["level"].keys() == {"E0"} and len(team_form.SHOTS) == len(team_form.frozen()["weights"]) == 12


def test_a_team_that_shoots_more_than_expected_is_expected_to_shoot_more():
    names = [n for _, n in ENGLISH][:4]
    def said(shots):
        rows = [{**played_match(names[0], names[i % 3 + 1], date(2026, 8, 20) + timedelta(days=7 * i)), "counts": dict(totalShots=(shots, 11), shotsOnGoal=(3, 3), cornerKicks=(6, 4))} for i in range(9)]
        return team_form.shots(team_form.form(rows), "E0", names[0], names[3], (1.5, 1.1))
    assert said(24)[0] > 1.15 * said(9)[0]


def ladder(home, away, whole=None):
    """bet365's lines as they are when it expects these shots."""
    means = dict(home=home, away=away, all=home + away if whole is None else whole)
    return {(scope, line): two(over(line, mean, sm.SPREAD[scope])) for scope, mean in means.items() for line in (int(mean) - 1.5, int(mean) + .5, int(mean) + 2.5)}


def test_bet365s_number_comes_back_from_its_lines():
    assert sm.means(ladder(14.2, 10.6)) == pytest.approx(dict(home=14.2, away=10.6, all=24.8), abs=1e-6)
    odd = {("home", 14.): two(.5), ("away", 30.5): two(.01), ("all", 24.5): dict(over=1.9), ("first_all", 10.5): two(.5)}
    assert sm.means(odd) == {} and sm.means({**ladder(14.2, 10.6), **odd})["home"] == pytest.approx(14.2, abs=1e-6)


def test_both_together_is_halfway_and_the_match_is_its_teams():
    said = sm.expected(ladder(14.2, 10.6), (16., 9.))
    assert said["home"]["both"] == pytest.approx(sqrt(14.2 * 16)) and said["away"]["both"] == pytest.approx(sqrt(10.6 * 9)) and said["all"] == pytest.approx(dict(bet365=24.8, ours=25., both=sqrt(24.8 * 25)))
    assert sm.expected(ladder(14.2, 10.6), None) is None and sm.expected({}, (16., 9.)) is None


def test_a_ladder_for_the_match_that_does_not_fit_its_teams_is_left_out():
    assert "all" in sm.expected(ladder(14.2, 10.6, 24.8 * 1.11), (16., 9.))
    assert sm.expected(ladder(14.2, 10.6, 24.8 * 1.13), (16., 9.)).keys() == {"home", "away"}
    assert sm.expected({k: v for k, v in ladder(14.2, 10.6).items() if k[0] != "away"}, (16., 9.)).keys() == {"home"}


def test_the_locked_numbers():
    assert (sm.OWN, sm.APART, sm.SAID, sm.STAT, sm.VERSION) == (.5, .12, (.03, .97), "totalShots", "shots_blend_v1") and (sm.FIRST, sm.LAST) == (tm.FIRST, tm.LAST)
    assert sm.SPREAD == pytest.approx(dict(all=1.23896, home=1.50589, away=1.50589), abs=1e-5) and gm.WORTH == .02
    assert set(sm.LEAGUES) == {"premier-league", "championship", "la-liga", "serie-a", "bundesliga", "ligue-1"} <= set(team_corners.FILES) and set(sm.LEAGUES) <= set(other_books.LEAGUES)


# --- From the answers to the bets ----------------------------------------------------------------------------------------

def shot_market(scope, line, above, under):
    return market(above, under, NUMBERS[scope] + int(4 * (line - .5)))


# What bet365 pays when it thinks of 15.4 and 9.6 shots
SHOTS = {k: v for (scope, line), p in ladder(15.4, 9.6).items() for k, v in shot_market(scope, line, p["over"], p["under"]).items()}
HIGH = shot_market("home", 15.5, 3.4, 1.35)


def database():
    db = others_only()
    db[c.TEAM_SHOT_TIPS], db[c.TEAM_SHOT_RESULTS] = Table(), Table()
    return db


def go(db, shots=None, files=None, write=True, source=None):
    return fg.run(db, SECRET, NOW, write=write, transport=source or Answers({**OURS, **({**SHOTS, **HIGH} if shots is None else shots)}, SHARP), clock=lambda: NOW, sleep=lambda _: None, get=files or Files((12, 3)))


def tips(db, n=0):
    return {t["_id"].removeprefix(f"shots_blend_v1:sofascore:{n}:"): t for t in db[c.TEAM_SHOT_TIPS].rows if t["match_key"] == f"sofascore:{n}"}


def test_the_numbers_of_the_markets():
    for scope, first in NUMBERS.items():
        assert fg.OVERS[str(first)] == ("totalShots", scope, .5) and fg.OVERS[str(first + 60)] == ("totalShots", scope, 15.5)


def test_a_bet_comes_from_the_same_answers_as_the_others():
    db, files = database(), Files((12, 3))
    source = Answers({**OURS, **SHOTS, **HIGH}, SHARP)
    report, _ = go(db, source=source, files=files)
    assert report["calls"] == 2 and len(source.asked) == 3 and len(files.asked) == 18 and report["problem"] is None and report["shot_matches"] == 8 and report["shot_bets"] >= 8
    bet = tips(db)["home"]["bet"]
    assert (bet["scope"], bet["side"], bet["line"], bet["odds"], bet["other_odds"], bet["book"], bet["form_until"]) == ("home", "over", 15.5, 3.4, None, "bet365", "2027-01-02")
    assert bet["shots"].keys() == {"bet365", "ours", "both"} and bet["shots"]["both"] == pytest.approx(sqrt(bet["shots"]["bet365"] * bet["shots"]["ours"]))
    assert bet["probability"] == pytest.approx(over(15.5, bet["shots"]["both"], sm.SPREAD["home"])) and bet["ev"] == pytest.approx(bet["probability"] * 3.4 - 1) and bet["their_chance"] == pytest.approx(.5 + (1 / 3.4 - 1 / 1.35) / 2)
    assert all(1.5 <= t["bet"]["odds"] <= 4 and t["bet"]["ev"] >= gm.WORTH for t in db[c.TEAM_SHOT_TIPS].rows if t["bet"])


def test_a_match_without_a_bet_is_remembered_as_compared():
    db = database()
    fair = {k: v for (scope, line), p in ladder(15.4, 9.6).items() for k, v in shot_market(scope, line, 1.01 + .8 * (p["over"] - 1), 1.01 + .8 * (p["under"] - 1)).items()}
    report, _ = go(db, fair)
    assert report["shot_matches"] == 8 and report["shot_bets"] == sum(t["bet"] is not None for t in db[c.TEAM_SHOT_TIPS].rows)
    seen = [t for t in db[c.TEAM_SHOT_TIPS].rows if not t["bet"]]
    assert {t["version"] for t in seen} == {"shots_blend_v1_seen"} and {t["match_key"] for t in db[c.TEAM_SHOT_TIPS].rows} == {f"sofascore:{n}" for n in range(8)}


def test_the_other_models_do_not_see_the_shots():
    with_shots, without = database(), database()
    go(with_shots), go(without, {})
    for table in (c.TEAM_CORNER_TIPS, c.FRESH_CORNER_TIPS, c.FRESH_GOAL_TIPS, c.CORNER_HALF_TIPS):
        assert with_shots[table].rows == without[table].rows
    assert with_shots[c.TEAM_CORNER_TIPS].rows and not without[c.TEAM_SHOT_TIPS].rows


def test_only_the_six_leagues_and_only_when_no_team_plays_in_between():
    form = team_corners.form_of({"E0": "", "E2": ""}) | {"shots": dict(level={"E0": 1., "E2": 1.}, teams={("E", name): (0., 0.) for _, name in ENGLISH})}
    ours = {key: {side: dict(odds=o, changed=None) for side, o in p.items()} for key, p in ladder(15.4, 9.6).items()}
    match = dict(match_key="m", league_key="premier-league", start_time=KICKOFF, home_team_name="A", away_team_name="B")
    def found(rows=(), **change):
        db = database()
        db[c.FIXTURES_CANONICAL], db[c.CORNER_MATCHES] = Table(list(rows)), Table()
        return team_corners.comparison(db, form, NOW, sm)({**match, **change}, [ENGLISH[0][0], ENGLISH[1][0]], dict(home=2., draw=3.5, away=3.8), [(2.5, 1.9, 1.95)], ours, {}, NOW, NOW)
    assert len(found()) == 18 and not found(league_key="league-one") and not found(start_time=sm.LAST)
    assert not found([dict(match_key="o", league_key="premier-league", start_time=NOW + timedelta(hours=1), home_team_name="B", away_team_name="C")])


def test_a_fault_in_one_model_stops_no_other(monkeypatch):
    db = database()
    monkeypatch.setattr(hm, "split", lambda *_: 1 / 0)
    report, _ = go(db)
    assert report["problem"] == "corner halves: ZeroDivisionError" and report["shot_bets"] > 0 and db[c.TEAM_SHOT_TIPS].rows and not db[c.CORNER_HALF_TIPS].rows
    db = database()
    monkeypatch.undo()
    monkeypatch.setattr(sm, "means", lambda *_: 1 / 0)
    report, _ = go(db)
    assert report["problem"] == "team shots: ZeroDivisionError" and db[c.TEAM_CORNER_TIPS].rows and not db[c.TEAM_SHOT_TIPS].rows


def test_without_the_results_nothing_is_bet_and_the_files_are_asked_for_once():
    db, files = database(), Files(down=("E0",))
    report, _ = go(db, files=files)
    assert report["problem"] == "team corners: OSError" and report["corner_bets"] > 0 and not db[c.TEAM_SHOT_TIPS].rows and len(files.asked) == len(set(files.asked))


def test_a_dry_run_stores_nothing():
    db = database()
    assert go(db, write=False)[0]["shot_bets"] > 0 and not db[c.TEAM_SHOT_TIPS].rows


# --- Results --------------------------------------------------------------------------------------------------------------

def test_the_last_odds_come_from_bet365s_own_answer():
    answer = dict(results=[dict(FI="1", others=[dict(updated_at="5", sp=dict(
        match_shots=dict(odds=[dict(header="Over", name="25.5", odds="1.909"), dict(header="Under", name="25.5", odds="1.8")]),
        team_shots=dict(odds=[dict(header="1", handicap="Over 14.5", odds="1.8"), dict(header="1", handicap="Under 14.5", odds="1.909"), dict(header="2", handicap="Over 10", odds="1.9")]),
        match_shots_on_target=dict(odds=[dict(header="Over", name="8.5", odds="1.9")])))])])
    prices = gm.by_line(sm.bet365_prices(answer))
    assert prices == {("all", 25.5): dict(over=1.909, under=1.8), ("home", 14.5): dict(over=1.8, under=1.909)}
    same = sm.closing(dict(scope="home", line=14.5, side="over", odds=2.), prices)
    assert same["closing_odds"] == 1.8 and same["closing_chance"] == pytest.approx(.5 + (1 / 1.8 - 1 / 1.909) / 2) and "closing_moved" not in same


def test_a_line_that_is_gone_is_judged_by_the_one_that_took_its_place():
    prices = {("home", 16.5): two(over(16.5, 17., sm.SPREAD["home"]))}
    moved = sm.closing(dict(scope="home", line=14.5, side="over", odds=2.), prices)
    assert moved["closing_odds"] is None and moved["closing_chance"] == pytest.approx(over(14.5, 17., sm.SPREAD["home"]), abs=1e-6) and moved["closing_moved"]["line"] == 16.5
    assert moved["closing_moved"]["odds"] == pytest.approx(1 / (moved["closing_chance"] + .02), abs=1e-3)
    under = sm.closing(dict(scope="home", line=14.5, side="under", odds=2.), prices)
    assert under["closing_chance"] == pytest.approx(1 - moved["closing_chance"])
    assert sm.closing(dict(scope="away", line=9.5, side="over", odds=2.), prices) == dict(closing_odds=None, closing_chance=None)


def graded(monkeypatch):
    db = database()
    go(db)
    db[c.MATCH_STATS_CANONICAL].rows += [dict(match_key="sofascore:0", stat_key="totalShots", period="ALL", scope=s, actual_value=v) for s, v in (("home", 19), ("away", 8), ("all", 27))]
    monkeypatch.setattr(goal_bets, "_last_at_bet365", lambda db, tip, kind: sm.closing(tip["bet"], {("home", 17.5): two(.5), ("away", 9.5): two(.5), ("all", 26.5): two(.5)}))
    return db, goal_bets.settle(db, KICKOFF + timedelta(hours=6), dry_run=False, kind=goal_bets.TEAM_SHOTS)


def test_the_bets_are_graded_on_the_shots_and_the_page_shows_them(monkeypatch):
    db, report = graded(monkeypatch)
    assert report["graded"] == len(tips(db)) > 0
    row = db[c.TEAM_SHOT_RESULTS].find_one({"_id": "shots_blend_v1:sofascore:0:home"})
    assert (row["actual"], row["won"], row["profit"], row["score"], row["judge_says"], row["closing_odds"]) == (19, True, 2.4, dict(home=19, away=8), None, None) and row["closing_moved"]["line"] == 17.5
    status, body = dispatch_get(db, "/api/v1/bets/team-shots", {})
    shown = next(b for b in body["bets"] if b["id"] == row["_id"])
    assert status == HTTPStatus.OK and _cache_policy("/api/v1/bets/team-shots") is not None and body["markets"].keys() == {"total", "team"} and body["worth"]["bets"] == report["graded"]
    assert (shown["status"], shown["stat"], shown["score"], shown["closingMoved"]["line"]) == ("won", "totalShots", dict(home=19, away=8), 17.5) and shown["shots"].keys() == {"bet365", "ours", "both"}
    assert shown["worth"] == pytest.approx(3.4 * row["closing_chance"] - 1) and all("shots" not in b and "closingMoved" not in b for b in dispatch_get(db, "/api/v1/bets/team-corners", {})[1]["bets"])
    assert _row(tips(db)["home"], row, "bet365")["worth"] == pytest.approx(shown["worth"])


def test_without_all_three_counts_nothing_is_graded():
    db = database()
    go(db)
    db[c.MATCH_STATS_CANONICAL].rows += [dict(match_key="sofascore:0", stat_key="totalShots", period="ALL", scope=s, actual_value=v) for s, v in (("home", 19), ("away", 8), ("all", 26))]
    assert goal_bets.settle(db, KICKOFF + timedelta(hours=6), dry_run=False, kind=goal_bets.TEAM_SHOTS)["graded"] == 0


def test_it_is_wired():
    assert {c.TEAM_SHOT_TIPS, c.TEAM_SHOT_RESULTS} <= {row["collection"] for row in build_core_index_plan()} and SOURCES["teamShots"] == (c.TEAM_SHOT_TIPS, c.TEAM_SHOT_RESULTS, "bet365")
    # Its last odds are asked for near kickoff, and it is an alarm when they are missing.
    assert bet_alarm.TABLES[c.TEAM_SHOT_TIPS] == (c.TEAM_SHOT_RESULTS, "bet365") and c.TEAM_SHOT_TIPS not in bet_alarm.NO_LAST and goal_bets.KINDS["team_shots"].last
