from datetime import timedelta
from http import HTTPStatus
import json
import zlib

import pytest

pytest.importorskip("pandas")

from scripts.forward_v2 import watch_closing_window as watch
from scripts.forward_v2.settle_count_bets import settle_bet365
from tests.v2.test_bet365_bets import Table
from tests.v2.test_other_books import KEY, NOW, START, Database, fixture
from ullebets_v2.ev_model import standing_line_model as sl
from ullebets_v2.ev_model.average_model import VERSION as AVERAGE
from ullebets_v2.odds import standing_lines
from ullebets_v2.read_api.http import _cache_policy, dispatch_get
from ullebets_v2.read_api.leaderboard import read_leaderboard
from ullebets_v2.storage import collections as c
from ullebets_v2.storage.indexes import build_core_index_plan

LEARNED = dict(team_spread=1.2, total_spread=1.3)
STILL, AFTER = [2.2, 3.4, 3.3], [1.6, 4., 5.5]
LINE = dict(shotsOnGoal=[dict(scope="home", line=4.5, over=1.9, under=1.9)])


class Raw(Table):
    """Asked by a field inside the query."""
    def find(self, query=None, projection=None):
        query = dict(query or {})
        fi = query.pop("query.FI", {})
        return [r for r in super().find(query) if "FI" in r["query"] and ("$in" not in fi or r["query"]["FI"] in fi["$in"])]


def answer(three, over=1.9, under=1.9, at=0, lines_at=0):
    """What bet365 answers: the home team's shots on target on one line, 1X2 and the goal lines."""
    market = lambda *odds: dict(odds=list(odds))
    return dict(results=[dict(
        main=dict(updated_at=str(at + 1000), sp=dict(full_time_result=market(*(dict(name=n, odds=str(o)) for n, o in zip(("1", "Draw", "2"), three))),
                                                   goals_over_under=market(dict(name="2.5", header="Over", odds="1.90"), dict(name="2.5", header="Under", odds="1.90")))),
        other=dict(updated_at=str(lines_at + 1000), sp=dict(team_shots_on_target=market(dict(header="1", handicap="Over 4.5", odds=str(over)), dict(header="1", handicap="Under 4.5", odds=str(under))))))])


def reading(three, hours, ladders=LINE):
    return dict(goals=sl.goals(answer(three)["results"][0]), ladders=ladders, at=START - timedelta(hours=hours))


def test_an_answer_gives_goals_and_lines_read_at_the_same_time():
    found = sl.read(answer(AFTER))
    assert found["goals"][0] > 1.6 > found["goals"][1] and found["ladders"]["shotsOnGoal"][0]["line"] == 4.5
    assert sl.read(answer(AFTER, lines_at=601))["ladders"] == {} and sl.read(answer([1.6, None, None])) is None and sl.read(dict(results=[])) is None


def test_a_line_that_stood_still_is_worth_what_the_goals_say():
    said = sl.decide("shotsOnGoal", [reading(STILL, 30), reading(AFTER, 5)], LEARNED)
    bet, (q,) = said["bet"], said["quotes"]
    assert (bet["scope"], bet["side"], bet["line"], bet["odds"], bet["since"]) == ("home", "over", 4.5, 1.9, START - timedelta(hours=30))
    assert bet["expected"] / bet["market_expected"] == pytest.approx((bet["goals_now"]["home"] / bet["goals_since"]["home"]) ** .515 * (bet["goals_now"]["away"] / bet["goals_since"]["away"]) ** -.035)
    assert bet["ev"] == pytest.approx(1.9 * q["blend"] - 1) and bet["ev"] >= sl.WORTH
    assert sl.decide("shotsOnGoal", [reading(AFTER, 30), reading(STILL, 5)], LEARNED)["bet"]["side"] == "under"


def test_no_bet_when_nothing_moved_or_the_line_followed():
    moved = dict(shotsOnGoal=[dict(scope="home", line=4.5, over=1.6, under=2.3)])
    assert sl.decide("shotsOnGoal", [reading(STILL, 5)], LEARNED)["bet"] is None
    assert sl.decide("shotsOnGoal", [reading(STILL, 30), reading(STILL, 5)], LEARNED)["bet"] is None
    assert sl.decide("shotsOnGoal", [reading(STILL, 30), reading(AFTER, 5, moved)], LEARNED)["bet"] is None
    # A line that has been away and come back was looked at in between.
    assert sl.decide("shotsOnGoal", [reading(STILL, 30), reading(STILL, 20, moved), reading(AFTER, 5)], LEARNED)["bet"] is None
    # Nor when the last answer does not hold the lines.
    assert sl.decide("shotsOnGoal", [reading(STILL, 30), reading(AFTER, 5), reading(AFTER, 1, {})], LEARNED)["bet"] is None


def test_the_whole_match_moves_less_than_a_team():
    shift = sl.moved("shotsOnGoal", (1.5, 1.2), (1.9, 1.))
    assert shift["home"] > shift["all"] > 0 > shift["away"]


def test_unibet_says_what_the_bet_was_worth():
    bet = dict(side="over")
    assert sl.unibet_says("shotsOnGoal", bet, 1.6)["chance"] == pytest.approx(1 / 1.6 - .07) and sl.unibet_says("shotsOnGoal", bet, None) is None
    assert sl.unibet_says("shotsOnGoal", dict(side="under"), 1.6)["chance"] == pytest.approx(1 - (1 / 1.6 - .07))


def world(age=timedelta(minutes=5), after=AFTER):
    raw = lambda n, at, three: dict(raw_key=str(n), source="bet365", query=dict(FI="77"), fetched_at=at, payload=zlib.compress(json.dumps(answer(three)).encode()))
    return Database({
        c.RAW_OTHER_BOOKS: Raw([raw(1, NOW - timedelta(hours=9), STILL), raw(2, NOW - age, after), dict(raw_key="list", source="bet365", query=dict(league_id=1), fetched_at=NOW, payload=b"")]),
        c.OTHER_BOOK_LINKS: Table([dict(match_key=KEY, bet365_id="77", start_time=START)]), c.FIXTURES_CANONICAL: Table([fixture()]),
        c.COUNT_MODELS: Table([dict(_id=f"{AVERAGE}:1", version=AVERAGE, cutoff=NOW.timestamp() - 3600, stats={s: LEARNED for s in sl.FORM})]),
    })


def go(db, at=NOW, write=True):
    return standing_lines.place(db, at, write=write, clock=lambda: at)


def test_the_first_bet_is_stored_and_never_changed():
    db = world()
    assert len(go(db, write=False)) == 1 and not db[c.STANDING_TIPS].rows
    (tip,) = go(db)
    assert (tip["_id"], tip["bet"]["side"], tip["observed_at"]) == (f"{sl.VERSION}:{KEY}:shotsOnGoal", "over", NOW - timedelta(minutes=5)) and tip["quotes"]
    assert go(db) == [] and len(db[c.STANDING_TIPS].rows) == 1


def test_old_answers_and_matches_that_have_begun_are_left_alone():
    assert go(world(age=timedelta(minutes=31))) == [] and go(world(after=STILL)) == [] and go(world(), at=START + timedelta(minutes=1)) == []
    gone, old = world(), world()
    gone[c.FIXTURES_CANONICAL].rows[0]["status_type"] = "postponed"
    assert go(gone) == []
    old[c.COUNT_MODELS].rows[0]["cutoff"] -= 90 * 86400
    with pytest.raises(RuntimeError):
        go(old)


def test_the_watch_goes_on_when_a_bet_cannot_be_placed(monkeypatch):
    monkeypatch.setattr(watch.bet365_track, "track", lambda *a: dict(calls=1, read=1, problem=None))
    monkeypatch.setattr(watch.standing_lines, "place", lambda *a, **k: [dict(bet={"odds": 2.})])
    monkeypatch.setattr(watch.goal_bets, "place", lambda *a, **k: [])
    run = watch.Bet365Track(run=lambda at: watch.follow_bet365({}, [], at), now=lambda: NOW)
    assert run(NOW) == dict(calls=1, read=1, problems=0, standing_bets=1, goal_bets=0, asian_bets=0, lines_bets=0, adaptive_bets=0)
    monkeypatch.setattr(watch.standing_lines, "place", lambda *a, **k: 1 / 0)
    assert run(NOW) == dict(calls=1, read=1, problems=0, standing_errors=1, goal_bets=0, asian_bets=0, lines_bets=0, adaptive_bets=0)


def graded(stage="1d"):
    db = world()
    go(db)
    start = NOW - timedelta(hours=5)
    db[c.STANDING_TIPS].rows[0].update(match_start_time=start, stage=stage, observed_at=start - timedelta(hours=2))
    db[c.MARKET_SNAPSHOTS] = Table([dict(match_key=KEY, stat_key="shotsOnGoal", period="ALL", scope="home", line=4.5, over_odds=1.6, under_odds=None, snapshot_time=start - timedelta(minutes=10))])
    db[c.OTHER_BOOK_PRICES] = Table([dict(match_key=KEY, book="bet365", moment="track", fetched_at=start - timedelta(hours=1), ladders=LINE)])
    db[c.MATCH_RESULTS_CANONICAL] = Table([dict(match_key=KEY, status_type="finished", home_score=1, away_score=0)])
    db[c.MATCH_STATS_CANONICAL] = Table([dict(match_key=KEY, stat_key="shotsOnGoal", period="ALL", scope=s, actual_value=v, home_value=7, away_value=3, total_value=10) for s, v in (("home", 7), ("away", 3), ("all", 10))])
    db[c.STANDING_RESULTS] = Table()
    settle_bet365(db, NOW, dry_run=False, source=c.STANDING_TIPS, target=c.STANDING_RESULTS)
    return db


@pytest.mark.parametrize("stage", ["1d", "last"])
def test_the_bet_is_graded_by_unibets_last_odds(stage):
    db = graded(stage)
    (row,) = db[c.STANDING_RESULTS].rows
    assert (row["won"], row["profit"], row["closing_odds"], row["unibet_says"]["odds"]) == (True, .9, None, 1.6)
    found = next(m for m in read_leaderboard(db, now=NOW)["models"] if m["model"] == "standing")
    assert found["worth"]["average"] == pytest.approx(1.9 * (1 / 1.6 - .07) - 1, abs=1e-3) and found["books"]["bet365"]["profit"] == .9


def test_the_page_can_ask_for_it():
    status, body = dispatch_get(graded(), "/api/v1/bets/standing", {"status": ["settled"]})
    (bet,) = body["bets"]
    assert status == HTTPStatus.OK and body["needed"] == 300 and bet["book"] == "bet365" and "model" not in bet and bet["goalsNow"]["home"] > bet["goalsBefore"]["home"]
    assert body["worth"]["bets"] == 1 and bet["worth"] == pytest.approx(body["worth"]["average"]) and body["sides"]["over"]["settled"] == 1
    assert _cache_policy("/api/v1/bets/standing") is not None
    assert dispatch_get(Database(), "/api/v1/bets/standing", {})[1]["bets"] == []


def test_the_job_is_wired():
    assert {c.STANDING_TIPS, c.STANDING_RESULTS} <= {row["collection"] for row in build_core_index_plan()}
    text = open(".github/workflows/collect-other-books.yml", encoding="utf-8").read()
    assert text.index("collect_other_books.py") < text.index("place_standing_lines.py \\\n          --dry-run")
