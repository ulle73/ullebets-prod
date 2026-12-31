from datetime import UTC, datetime, timedelta
from http import HTTPStatus
import json
import zlib

import pytest

pytest.importorskip("pandas")

from scripts.forward_v2.settle_count_bets import settle_bet365
from tests.v2.test_bet365_bets import Table
from tests.v2.test_other_books import Database
from ullebets_v2.ev_model import tipster_copy_model as tm
from ullebets_v2.ev_model.leaderboard_rules import FEE
from ullebets_v2.odds import tipster_copy as tc
from ullebets_v2.read_api.http import _cache_policy, dispatch_get
from ullebets_v2.read_api.leaderboard import read_leaderboard
from ullebets_v2.storage import collections as c
from ullebets_v2.storage.indexes import build_core_index_plan
from ullebets_v2.verification import bet_alarm

START = datetime(2027, 1, 9, 15, tzinfo=UTC)
NOW = START - timedelta(hours=4)
KEY, HOME, AWAY = "sofascore:1", "h", "a"


class Raw(Table):
    """Asked by a field inside the query."""
    def find(self, query=None, projection=None):
        query = dict(query or {})
        fi = query.pop("query.FI", {"$in": ()})
        return [r for r in super().find(query) if r["query"].get("FI") in fi["$in"]]


@pytest.fixture(autouse=True)
def small(monkeypatch):
    """A league where every home team gets 12 shots and every away team 10, 5 and 4 on target, but the home team of the test gets twice that."""
    season = [[int((START - timedelta(days=60 - i)).timestamp()), "premier-league", f"x{i}", f"y{i}", [12, 10], [5, 4]] for i in range(40)]
    for i in range(4):
        season.append([int((START - timedelta(days=50 - i)).timestamp()), "premier-league", HOME, f"z{i}", [24, 10], [10, 4]])
        season.append([int((START - timedelta(days=45 - i)).timestamp()), "premier-league", f"w{i}", AWAY, [12, 10], [5, 4]])
    said = dict(season=season, before={HOME: {"premier-league": {s: [.5, .5, .4, .4] for s in tm.STATS}, "championship": {s: [2., 1., 1., 1.] for s in tm.STATS}}})
    monkeypatch.setattr(tm, "frozen", lambda: said)
    tm.known.cache_clear()
    yield said
    tm.known.cache_clear()


def test_the_count_is_level_times_what_one_makes_and_the_other_lets_through():
    counts = tm.Counts()
    level = (40 * 12 + 4 * 24 + 4 * 12) / 48
    # Four matches this season at 24, the two last seasons with their weight, another league at 0.3, and the pull towards one.
    makes = (tm.PULL + .5 + .3 * 2. + 4 * 24 / level) / (tm.PULL + .5 + .3 * 1. + 4)
    lets = (tm.PULL + 4 * 12 / level) / (tm.PULL + 4)
    assert counts.expected("premier-league", HOME, AWAY, "totalShots", "home", NOW) == pytest.approx(level * makes * lets)
    whole = counts.expected("premier-league", HOME, AWAY, "totalShots", "all", NOW)
    assert whole == pytest.approx(sum(counts.expected("premier-league", HOME, AWAY, "totalShots", s, NOW) for s in ("home", "away")))


def test_only_matches_that_began_six_hours_before_the_odds_are_seen():
    late = lambda hours: dict(league="premier-league", home=HOME, away="q", start=(NOW - timedelta(hours=hours)).timestamp(), counts={s: (60., 0.) for s in tm.STATS})  # noqa: E731
    ask = lambda counts: counts.expected("premier-league", HOME, AWAY, "totalShots", "home", NOW)  # noqa: E731
    assert ask(tm.Counts([late(5)])) == ask(tm.Counts()) < ask(tm.Counts([late(7)]))


def test_a_match_that_is_in_the_file_is_not_counted_twice():
    again = dict(league="premier-league", home=HOME, away="z0", start=(START - timedelta(days=50)).timestamp(), counts={s: (90., 0.) for s in tm.STATS})
    assert tm.Counts([again]).expected("premier-league", HOME, AWAY, "totalShots", "home", NOW) == tm.Counts().expected("premier-league", HOME, AWAY, "totalShots", "home", NOW)


def test_a_team_with_two_matches_or_a_new_league_gets_no_number():
    counts = tm.Counts()
    assert counts.expected("premier-league", "x1", AWAY, "totalShots", "home", NOW) is None and counts.expected("serie-a", HOME, AWAY, "totalShots", "all", NOW) is None


def test_bet365_is_looked_at_on_its_main_line_and_unibet_near_even_money():
    found = tm.look("bet365", "totalShots", "home", [(12.5, 1.5, 2.5), (14.5, 1.9, 1.95), (16.5, 2.6, 1.45)], 18.)
    assert (found["line"], found["side"], found["odds"]) == (14.5, "over", 1.9) and found["ev"] == pytest.approx(1.9 * found["probability"] - 1)
    assert found["market_expected"] < 18 and tm.tests_of("totalShots", found) == ["A", "B"]
    assert tm.look("bet365", "totalShots", "home", [(14.5, 1.9, 1.95)], 11.)["side"] == "under"
    over = tm.look("unibet", "shotsOnGoal", "home", [(3.5, 1.4, None), (4.5, 1.9, None), (5.5, 2.9, None)], 7.)
    assert (over["line"], over["side"]) == (4.5, "over") and tm.tests_of("shotsOnGoal", over) == ["D"]
    # Never the under, and nothing at odds it does not take.
    assert tm.look("unibet", "shotsOnGoal", "home", [(4.5, 1.9, None)], 2.)["side"] == "over" and tm.look("unibet", "shotsOnGoal", "home", [(4.5, 1.5, None)], 7.) is None
    assert tm.look("bet365", "totalShots", "home", [], 11.) is None and tm.look("bet365", "totalShots", "home", [(14.5, 1.9, 1.95)], None) is None


def test_a_smaller_edge_is_only_in_the_wide_test():
    assert tm.tests_of("totalShots", dict(book="bet365", ev=.12)) == ["B"] and tm.tests_of("shotsOnGoal", dict(book="bet365", ev=.12)) == [] and tm.tests_of("shotsOnGoal", dict(book="bet365", ev=.1666)) == ["C"]


def rows(n, roi, offset=0):
    """One bet a match that wins or loses one unit around the mean."""
    return [dict(match=f"m{offset + i}", start=f"{offset + i:04}", id="x", profit=roi + (1 if i % 2 else -1)) for i in range(n)]


def test_a_test_is_read_at_its_number_and_once_more_if_open():
    assert tm.verdict(rows(99, .5), 100) == dict(status="early", bets=None, roi=None, error=None, next=100)
    yes, no, still = (tm.verdict(rows(150, r), 100) for r in (.3, -.01, .1))
    assert (yes["status"], yes["bets"], yes["next"]) == ("yes", 100, None) and yes["error"] == pytest.approx(.1)
    assert (no["status"], no["bets"]) == ("no", 100) and (still["status"], still["next"]) == ("open", 200)
    # What comes after the first reading changes nothing until the second one, and a clear answer stands.
    assert tm.verdict(rows(100, -.01) + rows(100, 2., 100), 100)["status"] == "no"
    assert tm.verdict(rows(100, .1) + rows(100, .5, 100), 100) == dict(tm.verdict(rows(100, .1) + rows(100, .5, 100), 100), status="yes", bets=200, next=None)


def test_the_locked_numbers():
    assert {k: (t.book, t.stat, t.value, t.needed) for k, t in tm.TESTS.items()} == {
        "A": ("bet365", "totalShots", 1.1666, 100), "B": ("bet365", "totalShots", 1.09, 200), "C": ("bet365", "shotsOnGoal", 1.1666, 100), "D": ("unibet", "shotsOnGoal", 1.1666, 100)}
    assert (tm.SEASONS, tm.OTHER, tm.PULL, tm.LEAST, tm.SURE, tm.UNIBET_ODDS) == ((.20, .34, 1.), .30, 1.09, 3, 2.25, (1.6, 2.5))
    assert tm.SPREAD == {"totalShots": {"one": 1.36, "all": 1.06}, "shotsOnGoal": {"one": 1.001, "all": 1.001}} and (tm.BEFORE, tm.SEEN) == (timedelta(hours=24), timedelta(hours=6))
    assert tm.FROM == datetime(2027, 1, 1, tzinfo=UTC) and len(tm.MARKETS) == 9


def test_the_file_holds_every_team_of_the_six_leagues():
    said = json.loads(tm.Path(tm.__file__).with_name("tipster_counts.json").read_text(encoding="utf-8"))
    leagues, teams = {m[1] for m in said["season"]}, {t for m in said["season"] for t in m[2:4]}
    assert leagues == set(tm.LEAGUES) and len(teams) == 120 and set(said["before"]) <= teams and len({tuple(m[1:4]) for m in said["season"]}) == len(said["season"]) == 1052


def answer(over=1.9, under=1.95, line=14.5):
    """What bet365 answers: the home team's shots on one line."""
    return zlib.compress(json.dumps(dict(results=[dict(other=dict(sp=dict(team_shots=dict(odds=[
        dict(header="1", handicap=f"Over {line}", odds=str(over)), dict(header="1", handicap=f"Under {line}", odds=str(under))]))))])).encode())


def world(answers=((30, 3.), (5, 1.9), (4.5, 2.5)), snapshots=((26, 3.), (5, 1.9))):
    raw = lambda hours, over: dict(source="bet365", query=dict(FI="77"), fetched_at=START - timedelta(hours=hours), payload=answer(over))  # noqa: E731
    return Database({
        c.FIXTURES_CANONICAL: Table([dict(match_key=KEY, league_key="premier-league", league_name="Premier League", start_time=START, home_team_key=f"premier-league:{HOME}", away_team_key=f"premier-league:{AWAY}",
                                          home_team_name="Arsenal", away_team_name="Chelsea", status_type="notstarted")]),
        c.OTHER_BOOK_LINKS: Table([dict(match_key=KEY, bet365_id="77", start_time=START)]), c.RAW_OTHER_BOOKS: Raw([raw(*a) for a in answers]), c.TIPSTER_TIPS: Table(), c.TIPSTER_RESULTS: Table(),
        c.MARKET_SNAPSHOTS: Table([dict(match_key=KEY, stat_key="shotsOnGoal", period="ALL", source_provider="kambi", scope="home", line=4.5, over_odds=odds, under_odds=None, snapshot_time=START - timedelta(hours=h)) for h, odds in snapshots]),
    })


def go(db, at=NOW, **more):
    return tc.place(db, at, write=True, clock=lambda: at, **more)


def test_the_first_odds_within_a_day_are_the_ones_and_are_never_changed():
    db = world()
    assert len(tc.place(db, NOW, write=False)) == 2 and not db[c.TIPSTER_TIPS].rows
    shots, target = sorted(go(db), key=lambda r: r["market"])
    assert (shots["_id"], shots["bet"]["odds"], shots["observed_at"], shots["tests"]) == (f"{tm.VERSION}:{KEY}:bet365:totalShots:home", 1.9, START - timedelta(hours=5), ["A", "B"])
    assert (target["bet"]["book"], target["bet"]["odds"], target["tests"]) == ("unibet", 1.9, ["D"]) and not shots["placed_late"]
    assert go(db) == [] and len(db[c.TIPSTER_TIPS].rows) == 2


def test_a_market_that_is_no_bet_is_kept_and_not_looked_at_again():
    db = world(answers=((5, 1.1),), snapshots=())
    (row,) = go(db)
    assert row["bet"] is None and row["tests"] == [] and row["look"]["odds"] == 1.1
    db[c.RAW_OTHER_BOOKS].rows[0]["payload"] = answer(1.9)
    assert go(db) == []


def test_a_missed_run_is_made_up_and_marked():
    db = world()
    late = go(db, at=START + timedelta(hours=2))
    assert len(late) == 2 and all(r["placed_late"] and r["bet"] for r in late) and go(db, at=START + timedelta(hours=8)) == []
    assert go(world(), at=START + timedelta(days=4)) == [] and len(go(world(), at=START + timedelta(days=4), back=timedelta(days=10))) == 2


def test_other_matches_are_left_alone():
    early, off, league = world(), world(), world()
    early[c.FIXTURES_CANONICAL].rows[0]["start_time"] = tm.FROM - timedelta(hours=1)
    off[c.FIXTURES_CANONICAL].rows[0]["status_type"] = "postponed"
    league[c.FIXTURES_CANONICAL].rows[0]["league_key"] = "eredivisie"
    assert go(early, at=tm.FROM - timedelta(hours=3)) == go(off) == go(league) == [] == go(Database())


def test_results_after_the_file_are_read_from_our_own_database():
    db = world()
    db[c.MATCH_RESULTS_CANONICAL] = Table([dict(match_key=k, league_key="premier-league", start_time=START - timedelta(days=3), home_team_key=f"premier-league:{h}", away_team_key="premier-league:n") for k, h in (("new", HOME), ("bare", "x1"))]
                                          + [dict(match_key="old", league_key="premier-league", start_time=START - timedelta(days=20), home_team_key=f"premier-league:{HOME}", away_team_key="premier-league:z0")])
    db[c.MATCH_STATS_CANONICAL] = Table([dict(match_key=k, stat_key="totalShots", period="ALL", scope=s, actual_value=v) for k in ("new", "old") for s, v in (("home", 30), ("away", 8))])
    (found,) = tc.new_matches(db)
    assert (found["home"], found["away"], found["counts"]) == (HOME, "n", dict(totalShots=(30., 8.)))


def graded():
    """Two bets on the home team in the same window, one at each bookmaker, and a market that was no bet."""
    db = world()
    go(db)
    tips = db[c.TIPSTER_TIPS].rows
    none, away = (dict(tips[0]["look"], **more) for more in (dict(scope="all", side="under", line=30.5, odds=2.), dict(scope="away", side="over", line=12.5, odds=1.8)))
    tips += [dict(tips[0], _id="none", market="bet365:totalShots:all", tests=[], bet=None, look=none), dict(tips[0], _id="away", market="bet365:totalShots:away", tests=["B"], bet=away, look=away)]
    db[c.MARKET_SNAPSHOTS].rows.append(dict(db[c.MARKET_SNAPSHOTS].rows[0], over_odds=1.7, snapshot_time=START - timedelta(minutes=10)))
    db[c.OTHER_BOOK_PRICES] = Table([dict(match_key=KEY, book="bet365", moment="late", fetched_at=START - timedelta(hours=1), ladders=dict(totalShots=[dict(scope="home", line=14.5, over=1.75, under=2.1)]))])
    db[c.MATCH_RESULTS_CANONICAL] = Table([dict(match_key=KEY, status_type="finished", home_score=1, away_score=0, league_key="premier-league", start_time=START, home_team_key="premier-league:h", away_team_key="premier-league:a")])
    db[c.MATCH_STATS_CANONICAL] = Table([dict(match_key=KEY, stat_key=stat, period="ALL", scope=s, actual_value=v, home_value=h, away_value=a, total_value=h + a)
                                         for stat, h, a in (("totalShots", 16, 9), ("shotsOnGoal", 4, 3)) for s, v in (("home", h), ("away", a), ("all", h + a))])
    assert settle_bet365(db, START + timedelta(hours=5), dry_run=False, source=c.TIPSTER_TIPS, target=c.TIPSTER_RESULTS) == dict(waiting=4, graded=4, bets=3, dry_run=False)
    return db


def test_every_market_is_graded_by_itself_with_the_last_odds_of_its_bookmaker():
    rows = {r["_id"].removeprefix(f"{tm.VERSION}:{KEY}:"): r for r in graded()[c.TIPSTER_RESULTS].rows}
    assert (rows["bet365:totalShots:home"]["profit"], rows["bet365:totalShots:home"]["closing_odds"]) == (.9, 1.75)
    assert (rows["unibet:shotsOnGoal:home"]["profit"], rows["unibet:shotsOnGoal:home"]["closing_odds"]) == (-1., 1.7)
    assert rows["away"]["profit"] == -1. and rows["away"]["closing_odds"] is None and rows["none"]["profit"] is None and rows["none"]["counts"]["all"] == 25


def test_the_page_shows_the_tests_and_what_they_are_read_against():
    status, body = dispatch_get(graded(), "/api/v1/bets/tipster-copy", {"status": ["settled"]})
    tests = {t["test"]: t for t in body["tests"]}
    assert status == HTTPStatus.OK and len(body["bets"]) == 3 and _cache_policy("/api/v1/bets/tipster-copy") is not None
    assert {k: (t["summary"]["settled"], t["needed"]) for k, t in tests.items()} == {"A": (1, 100), "B": (2, 200), "C": (0, 100), "D": (1, 100)}
    assert all(t["verdict"]["status"] == "early" for t in tests.values()) and body["all"]["settled"] == 3 and body["all"]["profit"] == pytest.approx(.9 - 1 + 1)
    only = dispatch_get(graded(), "/api/v1/bets/tipster-copy", {"test": ["D"]})[1]
    assert [b["book"] for b in only["bets"]] == ["unibet"] and only["tests"] == body["tests"] and only["summary"]["bets"] == 1
    assert "model" not in body["bets"][0] and body["bets"][0]["placedLate"] is False
    assert dispatch_get(Database(), "/api/v1/bets/tipster-copy", {})[1]["bets"] == []


def test_each_test_has_a_row_among_all_models():
    db = graded()
    found = {m["model"]: m for m in read_leaderboard(db, now=START + timedelta(hours=6))["models"]}
    assert {k: found[f"tipster{k}"]["settled"] for k in tm.TESTS} == {"A": 1, "B": 2, "C": 0, "D": 1}
    assert found["tipsterD"]["worth"]["average"] == pytest.approx(1.9 * (1 / 1.7 - FEE["unibet", "shotsOnGoal"]) - 1) and found["tipsterA"]["books"]["bet365"]["profit"] == .9
    db[c.TIPSTER_TIPS].rows[0]["placed_late"] = True
    assert {m["model"]: m for m in read_leaderboard(db)["models"]}["tipsterA"]["settled"] == 0


def test_the_alarm_sees_a_bet_that_is_not_graded(monkeypatch):
    monkeypatch.setattr(bet_alarm, "_parts", lambda db: [])
    db = world()
    go(db)
    (row,) = bet_alarm.read_bet_alarm(db, START + timedelta(hours=20))["ungraded"]
    assert row["bets"] == 2 and bet_alarm.read_bet_alarm(db, START + timedelta(hours=5))["ungraded"] == []


def test_the_job_is_wired():
    assert {c.TIPSTER_TIPS, c.TIPSTER_RESULTS} <= {row["collection"] for row in build_core_index_plan()} and {c.TIPSTER_TIPS, c.TIPSTER_RESULTS} <= set(c.CANONICAL_COLLECTION_NAMES)
    text = open(".github/workflows/collect-other-books.yml", encoding="utf-8").read()
    assert text.index("collect_other_books.py") < text.index("place_tipster_copy.py \\\n          --dry-run || failed=1")
