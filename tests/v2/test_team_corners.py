from datetime import UTC, date, datetime, timedelta
from http import HTTPStatus
import json
from math import exp, log
from types import SimpleNamespace

import pytest

pytest.importorskip("pandas")

from tests.v2.test_bet365_bets import Table
from tests.v2.test_fresh_goals import SECRET, Source, market, world
from ullebets_v2.ev_model import goals_model as gm, team_corners_model as tm, team_form
from ullebets_v2.ev_model.average_model import goals_from_odds
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.odds import corner_leagues, fresh_goals as fg, goal_bets, team_corners
from ullebets_v2.odds.other_books import Answer
from ullebets_v2.read_api.http import _cache_policy, dispatch_get
from ullebets_v2.storage import collections as c
from ullebets_v2.storage.indexes import build_core_index_plan
from ullebets_v2.verification import bet_alarm

NOW = datetime(2027, 1, 9, 9, tzinfo=UTC)
KICKOFF = NOW + timedelta(hours=5)
ENGLISH = sorted((int(n), name) for n, (file, name) in team_form.frozen()["names"].items() if file == "E0")
HEAD = "Div,Date,HomeTeam,AwayTeam,HS,AS,HST,AST,HC,AC,AvgCH,AvgCD,AvgCA,AvgC>2.5,AvgC<2.5"


# --- The form of the teams -----------------------------------------------------------------------------------------------

def played_match(home, away, day=date(2026, 8, 20), corners=(6, 4), league="E0"):
    return dict(league=league, season=2026, day=day, home=home, away=away, goals=(1.5, 1.1), counts=dict(totalShots=(13, 11), shotsOnGoal=(4, 4), cornerKicks=corners))


def test_only_the_home_team_has_the_home_advantage():
    for stat in team_form.STATS:
        home, away = team_form.base(stat, (1.4, 1.4))
        assert home / away == pytest.approx(exp(team_form.frozen()["shape"][stat][2])) and home > away
        assert team_form.base(stat, (1.8, .9))[0] > team_form.base(stat, (.9, 1.8))[0]


def test_the_matches_of_a_day_do_not_see_each_other_and_their_order_does_not_matter():
    run = team_form.frozen()["runs"]["cornerKicks|10"]
    matches = [played_match("Arsenal", "Fulham"), played_match("Everton", "Chelsea", corners=(1, 12)), played_match("Arsenal", "Chelsea", date(2026, 8, 27))]
    after, said = team_form.played(run, "cornerKicks", 10, matches, 5.)
    assert said[0]["level"] == said[1]["level"] != said[2]["level"]
    assert team_form.played(run, "cornerKicks", 10, matches[::-1], 5.)[0] == after and run["teams"]["E"]["Arsenal"] != after["teams"]["E"]["Arsenal"]


def test_a_team_with_more_corners_than_expected_is_expected_to_get_more():
    names = [n for _, n in ENGLISH][:4]
    said = lambda corners: team_form.corners(team_form.form([played_match(names[0], names[i % 3 + 1], date(2026, 8, 20) + timedelta(days=7 * i), corners) for i in range(9)]), "E0", names[0], names[3], (1.5, 1.1))  # noqa: E731
    many, few = said((12, 4)), said((2, 4))
    assert many[0] > 1.1 * few[0]


def test_nothing_is_said_about_a_team_or_a_league_without_matches():
    form = team_form.form([played_match("Arsenal", "Fulham")])
    assert team_form.corners(form, "E0", "Arsenal", "Fulham", (1.5, 1.1)) and team_form.corners(form, "E0", "Arsenal", "Nobody", (1.5, 1.1)) is None
    assert team_form.corners(form, "D1", "Bayern Munich", "Dortmund", (1.5, 1.1)) is None and form["level"].keys() == {"E0"}


def test_a_league_that_counts_shots_in_another_way_is_left_out():
    odd = [{**m, "counts": {**m["counts"], "shotsOnGoal": (7, 6)}} for m in (played_match("Bayern Munich", "Dortmund", league="D1"),)]
    assert team_form.comparable([played_match("Arsenal", "Fulham"), *odd]) == [played_match("Arsenal", "Fulham")]


# --- What Pinnacle says, and both together --------------------------------------------------------------------------------

def two(chance):
    return dict(over=1 / (chance + .02), under=1 / (1 - chance + .02))


def ladder(home, away):
    """Pinnacle's lines as they are when it expects these corners."""
    chance = lambda line, mean: over(line, mean, tm.LADDER) if line % 1 else (lambda up, down: up / (up + down))(over(line + .5, mean, tm.LADDER), 1 - over(line - .5, mean, tm.LADDER))  # noqa: E731
    out = {("all", line): two(chance(line, home + away)) for line in (8.5, 9., 9.5, 10., 10.5)}
    out |= {("home", line): two(chance(line, home)) for line in (4.5, 5., 5.5)} | {("away", line): two(chance(line, away)) for line in (3.5, 4., 4.5)}
    return out | {("gap", line): two(tm.NormalDist().cdf((home - away + line) / tm.GAP)) for line in (-2., -1.5, -1.)}


def test_the_means_come_back_from_the_lines():
    m = tm.means(ladder(5.6, 4.3))
    assert m == pytest.approx(dict(all=9.9, home=5.6, away=4.3, gap=1.3), abs=1e-3)
    assert "home" not in tm.means({("home", 5.25): two(.5), ("home", 9.5): two(.05), ("home", 5.5): dict(over=2.)})  # a quarter line, a line that says little and half a line


def test_both_together_is_the_locked_formula():
    said = tm.expected(ladder(5.6, 4.3), (6.4, 4.))
    for side, pin, ours in (("home", 5.6, 6.4), ("away", 4.3, 4.)):
        assert log(said[side]["both"]) == pytest.approx(log(pin) + tm.SIDE[side] + tm.SLOPE * (log(pin) - 1.5) + tm.OWN * log(ours / pin), abs=1e-3)
    assert said["all"]["both"] == pytest.approx(9.9 * (said["home"]["both"] + said["away"]["both"]) / 9.9, abs=2e-3) and said["all"]["ours"] == 10.4


def test_without_our_own_the_weights_for_pinnacle_alone_are_used():
    said = tm.expected(ladder(5.6, 4.3), None)
    assert log(said["home"]["both"]) == pytest.approx(log(5.6) + tm.ALONE["home"] + tm.ALONE["slope"] * (log(5.6) - 1.5), abs=1e-3) and said["home"]["ours"] is None
    lines = ladder(5.6, 4.3)
    assert tm.expected({k: v for k, v in lines.items() if k[0] != "gap"}, None) is None and tm.expected({k: v for k, v in lines.items() if k[0] != "all"}, None) is None
    assert tm.expected({k: v for k, v in lines.items() if k[0] != "home"}, None)["home"]["pinnacle"] == pytest.approx(5.6 * exp(tm.LINE_OVER_LADDERS["home"] / 2), abs=1e-2)


def test_a_team_that_plays_in_between():
    match = dict(match_key="m", start=KICKOFF, home="A", away="B")
    other = lambda hours, home="A", key="o": [dict(match_key=key, start=KICKOFF - timedelta(hours=hours), home=home, away="C")]  # noqa: E731
    assert tm.busy(match, other(3), NOW) and tm.busy(match, other(12), NOW)  # today, and last night: its result is not counted yet
    assert not tm.busy(match, other(72), NOW) and not tm.busy(match, other(3, "D"), NOW) and not tm.busy(match, other(-48), NOW) and not tm.busy(match, other(3, key="m"), NOW)


# --- From the answers to the bets ----------------------------------------------------------------------------------------

def lines(found):
    first = dict(all=(10767, .5), home=(101412, .5), away=(101472, .5), gap=(10845, -8.))
    return {k: v for (scope, line), p in found.items() for k, v in market(p["over"], p["under"], first[scope][0] + int(4 * (line - first[scope][1]))).items()}


def won(home, draw, away):
    return {"101": dict(marketActive=True, outcomes={str(101 + n): dict(players={"0": dict(active=True, price=p)}) for n, p in enumerate((home, draw, away))})}


class Answers(Source):
    """As the source of the goals, with the numbers of the teams."""
    def __init__(self, ours, sharp, teams=lambda n: (ENGLISH[2 * n][0], ENGLISH[2 * n + 1][0])):
        super().__init__({n: ours for n in range(8)}, {n: sharp for n in range(8)})
        self.teams = teams

    def __call__(self, url, headers, timeout):
        answer = super().__call__(url, headers, timeout)
        found = json.loads(answer.body)
        if isinstance(found, list):
            for n, f in enumerate(found):
                f.update(startTime=KICKOFF.isoformat(), participant1Id=self.teams(n)[0], participant2Id=self.teams(n)[1])
        return Answer(answer.status, {}, json.dumps(found).encode())


class Files:
    """football-data.co.uk with one round played in England."""
    def __init__(self, corners=(5, 5), down=()):
        self.corners, self.down, self.asked = corners, down, []

    def __call__(self, url):
        file = url.rpartition("/")[2].removesuffix(".csv")
        self.asked.append(file)
        if file in self.down:
            raise OSError("down")
        rows = [f"E0,02/01/2027,{ENGLISH[2 * n][1]},{ENGLISH[2 * n + 1][1]},13,11,4,4,{self.corners[0]},{self.corners[1]},2.1,3.4,3.5,1.9,1.95" for n in range(10)] if file == "E0" else []
        return "\n".join([HEAD, *rows]).encode()


SHARP = {**lines(ladder(5.6, 4.3)), **won(2.1, 3.4, 3.6), **market(1.95, 1.95)}
OURS = {**market(2.3, 1.62, 10803), **market(2.6, 1.5, 101432), **market(1.9, 1.9, 101484)}  # over 9.5, over 5.5 for the home team and over 3.5 for the away team


def database(**more):
    db = world(start=KICKOFF)
    db[c.TEAM_CORNER_TIPS], db[c.TEAM_CORNER_RESULTS] = Table(), Table()
    return db


def go(db, ours=None, files=None, source=None, write=True):
    return fg.run(db, SECRET, NOW, write=write, transport=source or Answers(ours or OURS, SHARP), clock=lambda: NOW, sleep=lambda _: None, get=files or Files())


def tips(db, n=0):
    return {t["_id"].removeprefix(f"corners_blend_v1:sofascore:{n}"): t for t in db[c.TEAM_CORNER_TIPS].rows if t["match_key"] == f"sofascore:{n}"}


def test_the_bets_follow_our_own_number_and_no_call_is_added():
    db, source, files = database(), Answers(OURS, SHARP), Files((12, 3))
    report, _ = go(db, source=source, files=files)
    assert report["calls"] == 2 and len(source.asked) == 3 and report["team_matches"] == 8 and report["problem"] is None and sorted(files.asked) == sorted(team_corners.FILES.values())
    bet = tips(db)[":home"]["bet"]
    assert (bet["side"], bet["line"], bet["odds"], bet["form_until"]) == ("over", 5.5, 2.6, "2027-01-02")
    form = team_corners.form_of(team_corners.read_files(db, NOW, store=False, get=Files((12, 3))))
    ours = team_form.corners(form, "E0", ENGLISH[0][1], ENGLISH[1][1], goals_from_odds({"1": 2.1, "X": 3.4, "2": 3.6}, [(2.5, 1.95, 1.95)]))
    said = tm.expected(ladder(5.6, 4.3), ours)
    assert bet["corners"]["both"] == pytest.approx(said["home"]["both"], abs=1e-3) and bet["probability"] == pytest.approx(over(5.5, said["home"]["both"], tm.SPREAD["home"]), abs=1e-3)
    assert bet["ev"] == pytest.approx(bet["probability"] * 2.6 - 1) and bet["other_odds"] == pytest.approx(ladder(5.6, 4.3)["home", 5.5]["over"])
    assert all(t["bet"] is None or 1.5 <= t["bet"]["odds"] <= 4 and t["bet"]["ev"] >= .02 for t in db[c.TEAM_CORNER_TIPS].rows)


def test_the_other_models_see_what_they_saw_before():
    db = database()
    go(db)
    for t in db[c.FRESH_CORNER_TIPS].rows + db[c.FRESH_GOAL_TIPS].rows:
        assert all(o["line"] % 1 == .5 and o["scope"] in ("all", "home", "away") for o in t["options"])


def test_whole_lines_the_handicap_and_1x2_are_kept_with_the_teams():
    (row,) = fg.trimmed([dict(fixtureId="x", startTime="t", participant1Id=7, participant2Id=43, bookmakerOdds=dict(pinnacle=dict(bookmakerIsActive=True, markets=SHARP)))], "pinnacle")
    kept = {(stat, scope, line, side) for stat, scope, line, side, *_ in row["prices"]}
    assert row["teams"] == [7, 43] and {("result", "all", 0., "home"), ("result", "all", 0., "draw"), ("cornerKicks", "gap", -1.5, "over"), ("cornerKicks", "all", 9., "under"), ("goals", "all", 2.5, "over")} <= kept
    assert fg.OVERS["10909"] == ("cornerKicks", "gap", 8.) and fg.OVERS["101470"] == ("cornerKicks", "home", 15.) and fg.OVERS["101530"] == ("cornerKicks", "away", 15.)


def test_before_the_new_year_no_file_is_read_and_no_bet_is_placed():
    from tests.v2.test_fresh_goals import NOW as DECEMBER, go as december
    files = Files()
    db = world()
    report = fg.run(db, SECRET, DECEMBER, write=True, transport=Source(), clock=lambda: DECEMBER, sleep=lambda _: None, get=files)[0]
    assert report["bets"] == 8 and report["team_matches"] == 0 and not files.asked and december(world())[0]["problem"] is None


def test_a_file_is_stored_only_when_it_is_new_and_a_stored_one_is_used_when_the_source_is_down():
    db = database()
    first = team_corners.read_files(db, NOW, get=Files())
    team_corners.read_files(db, NOW + timedelta(hours=3), get=Files())
    stored = [r for r in db[c.RAW_OTHER_BOOKS].rows if r["kind"] == team_corners.KIND]
    assert len(stored) == 18 and {r["source"] for r in stored} == {"football_data"}
    assert team_corners.read_files(db, NOW + timedelta(days=1), get=Files(down=("E0", "D1"))) == first
    with pytest.raises(OSError):
        team_corners.read_files(db, NOW + timedelta(days=30), get=Files(down=("E0",)))


def test_when_the_results_cannot_be_read_the_other_models_still_have_their_bets():
    db = database()
    report, _ = go(db, files=Files(down=("E0",)))
    assert report["problem"] == "team corners: OSError" and report["corner_bets"] > 0 and db[c.FRESH_CORNER_TIPS].rows and not db[c.TEAM_CORNER_TIPS].rows


def test_unknown_teams_and_matches_without_goal_odds_give_no_bet():
    db = database()
    assert go(db, source=Answers(OURS, SHARP, lambda n: (1, 999999999)))[0]["team_matches"] == 0
    assert go(database(), source=Answers(OURS, {k: v for k, v in SHARP.items() if k != "101"}))[0]["team_matches"] == 0


def test_a_dry_run_stores_nothing():
    db = database()
    assert go(db, write=False)[0]["team_bets"] > 0 and not db[c.TEAM_CORNER_TIPS].rows and not db[c.RAW_OTHER_BOOKS].rows


def test_the_bets_are_graded_and_shown_with_what_was_expected():
    db = database()
    go(db, files=Files((12, 3)))
    db[c.MATCH_STATS_CANONICAL].rows += [dict(match_key="sofascore:0", stat_key="cornerKicks", period="ALL", scope=s, actual_value=v) for s, v in (("home", 7), ("away", 2), ("all", 9))]
    graded = goal_bets.settle(db, KICKOFF + timedelta(hours=6), dry_run=False, kind=goal_bets.TEAM_CORNERS)["graded"]
    got = {r["_id"].rpartition(":")[2]: r for r in db[c.TEAM_CORNER_RESULTS].rows}
    assert graded == len(got) >= 1 and (got["home"]["actual"], got["home"]["won"], got["home"]["profit"]) == (7, True, 1.6)
    status, body = dispatch_get(db, "/api/v1/bets/team-corners", {})
    shown = next(b for b in body["bets"] if b["matchKey"] == "sofascore:0" and b["scope"] == "home")
    assert status == HTTPStatus.OK and body["summary"]["settled"] == graded and shown["corners"].keys() == {"pinnacle", "ours", "both"} and shown["corners"] == tips(db)[":home"]["bet"]["corners"]
    assert _cache_policy("/api/v1/bets/team-corners") is not None


def test_it_is_wired():
    plan = {row["collection"] for row in build_core_index_plan()}
    assert {c.TEAM_CORNER_TIPS, c.TEAM_CORNER_RESULTS} <= plan and bet_alarm.TABLES[c.TEAM_CORNER_TIPS] == (c.TEAM_CORNER_RESULTS, "bet365") and c.TEAM_CORNER_TIPS in bet_alarm.NO_LAST
    assert c.TEAM_CORNER_TIPS in corner_leagues.LAST_ODDS and goal_bets.TEAM_CORNERS.rules is tm and set(team_corners.FILES) < set(fg.TOURNAMENTS)
    assert {file for file, _ in team_form.frozen()["names"].values()} == set(team_corners.FILES.values()) and team_form.SEASON == team_form.frozen()["season"]
    assert SimpleNamespace(**{k: getattr(tm, k) for k in ("OWN", "SLOPE")}) == SimpleNamespace(OWN=0.5964164404182303, SLOPE=0.06803710130844044) and gm.WORTH == .02
