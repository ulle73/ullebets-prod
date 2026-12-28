from datetime import UTC, datetime, timedelta
import json
import math
from types import SimpleNamespace

import pytest

pytest.importorskip("pandas")

from scripts.forward_v2 import collect_other_books as job, report_other_books as report
from tests.v2.test_average_model import average
from ullebets_v2.ev_model import average_model as am, bet365_model as bm, other_books_model as om
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.odds import other_books as ob, other_books_format as fmt
from ullebets_v2.storage.collections import (
    BET365_TIPS, CANONICAL_COLLECTION_NAMES, COUNT_MODELS, COUNT_RESULTS, COUNT_TIPS, FIXTURES_CANONICAL, MATCH_RESULTS_CANONICAL, MATCH_STATS_CANONICAL, OTHER_BOOK_LINKS, OTHER_BOOK_PRICES, OTHER_BOOK_TIPS, RAW_OTHER_BOOKS,
)
from ullebets_v2.storage.indexes import build_core_index_plan

NOW = datetime(2026, 12, 26, 12, tzinfo=UTC)
START = NOW + timedelta(hours=24)
KEY = "sofascore:1"
LEARNED = average()["stats"]["totalShots"]


class Table:
    """The few operations the job uses."""
    TESTS = {"$in": lambda a, b: a in b, "$ne": lambda a, b: a != b, "$nin": lambda a, b: a not in b, "$gt": lambda a, b: a is not None and a > b, "$gte": lambda a, b: a is not None and a >= b,
             "$lte": lambda a, b: a is not None and a <= b, "$lt": lambda a, b: a is not None and a < b}

    def __init__(self, rows=()):
        self.rows = list(rows)

    def find(self, query=None, projection=None):
        ok = lambda row, k, want: all(self.TESTS[o](row.get(k), v) for o, v in want.items()) if isinstance(want, dict) else row.get(k) == want
        return [dict(r) for r in self.rows if all(ok(r, k, want) for k, want in (query or {}).items())]

    def find_one(self, query=None, projection=None, sort=None):
        return max(self.find(query), key=lambda r: r["_id"], default=None)

    def bulk_write(self, operations, ordered):
        added = 0
        for op in operations:
            old = [r for r in self.rows if all(r.get(k) == v for k, v in op._filter.items())]
            if not old:
                self.rows.append(dict(next(iter(op._doc.values()))))
                added += 1
            elif "$set" in op._doc:
                old[0].update(op._doc["$set"])
        return SimpleNamespace(upserted_count=added)

    def insert_many(self, rows, ordered):
        self.rows += [dict(r) for r in rows]


class Database(dict):
    def __missing__(self, name):
        self[name] = Table()
        return self[name]


def price(outcome, odds, changed=START - timedelta(hours=30), **more):
    return dict(outcomeId=outcome, price=odds, changedAt=changed.timestamp() * 1000, **more)


def outcome(*meaning):
    return next(k for k, v in fmt.outcomes().items() if v == meaning)


def sides(mean, spread, line, margin=.08, stat="totalShots", scope="home"):
    p = over(line, mean, spread)
    return [(outcome(stat, scope, line, "over"), 1 / (p + margin / 2)), (outcome(stat, scope, line, "under"), 1 / (1 - p + margin / 2))]


def papi(books, moment=None):
    return dict(fixtureId="f1", startTime=int(START.timestamp()), bookmakers=dict(bet365=dict(bookmakerFixtureId="77")), odds={
        name: {str(i): (p if moment is None else {moment: p}) for i, p in enumerate(rows)} for name, rows in books.items()})


GOALS = [price(outcome("result", "all", None, s), o) for s, o in (("1", 2.1), ("X", 3.5), ("2", 3.6))] + [
    price(outcome("goals", "all", 2.5, "over"), 1.9), price(outcome("goals", "all", 2.5, "under"), 1.95)]


def test_oddspapi_answer_becomes_ladders_and_goal_odds():
    book = fmt.from_oddspapi(papi(dict(bet365=[*GOALS, *(price(o, v) for o, v in sides(14, 1.2, 13.5)), price(999999999, 2.0)])), "now")["bet365"]
    assert book["three"] == {"1": 2.1, "X": 3.5, "2": 3.6} and book["totals"] == [(2.5, 1.9, 1.95)]
    (row,) = book["ladders"]["totalShots"]
    assert (row["scope"], row["line"]) == ("home", 13.5) and row["under"]


def test_prices_set_after_kickoff_and_closed_prices_are_dropped():
    late, shut = [price(o, v, START) for o, v in sides(14, 1.2, 13.5)], [price(o, v, active=False) for o, v in sides(14, 1.2, 14.5)]
    assert fmt.from_oddspapi(papi(dict(bet365=late + shut)), "now") == {}
    assert fmt.from_oddspapi(papi(dict(bet365=late), "clv"), "closing") == {}
    assert fmt.from_oddspapi(papi(dict(bet365=GOALS), "olv"), "closing") == {}
    assert "bet365" in fmt.from_oddspapi(papi(dict(bet365=GOALS), "olv"), "opening")


def pinnacle(**changes):
    whole = lambda **more: dict(num_0=dict(period_status=1, **more))
    return dict(events=[
        dict(event_id=5, parent_id=None, league_id=1980, home="Aston Villa", away="Leeds United", starts=START.strftime("%Y-%m-%dT%H:%M:%S"),
             league_name="England - Premier League", last=9, periods=whole(
            money_line=dict(home=2.1, draw=3.5, away=3.6), totals={"2.5": dict(points=2.5, over=1.9, under=1.95), "2.25": dict(points=2.25, over=1.7, under=2.2)})),
        dict(event_id=6, parent_id=5, league_name="England - Premier League Corners", last=8, periods=whole(
            money_line=None, totals={"9.5": dict(points=9.5, over=1.9, under=1.9)}, team_total=dict(home=dict(points=5.5, over=2., under=1.8), away=None))),
        dict(event_id=7, parent_id=5, league_name="England - Premier League Bookings", last=8, periods=whole(money_line=None, totals={"4.5": dict(points=4.5, over=1.9, under=1.9)}))])


def test_pinnacle_puts_corners_beside_the_goals_of_the_same_match():
    books = fmt.from_pinnacle(pinnacle())
    assert list(books) == [5] and books[5]["totals"] == [(2.5, 1.9, 1.95)]
    assert [(r["scope"], r["line"]) for r in books[5]["ladders"]["cornerKicks"]] == [("all", 9.5), ("home", 5.5)]


def exchange(kind, prices, matched=5000., **more):
    names = ("Aston Villa", "Leeds", "The Draw") if kind == "MATCH_ODDS" else ("Under 2.5 Goals", "Over 2.5 Goals")
    return dict(market_id=f"1.{kind}", market_type=kind, status="OPEN", in_play=False, total_matched=matched, last_match_time="2026-12-26T01:57:30.736Z",
                runners=[dict(name=n, best_back_price=b, best_lay_price=a) for n, (b, a) in zip(names, prices)], **more)


EVENT = dict(event_id=9, name="Aston Villa v Leeds", start_time=START.strftime("%Y-%m-%dT%H:%M:%S.000Z"))
RESULT, GOALS25 = exchange("MATCH_ODDS", [(2.22, 2.24), (3.6, 3.65), (3.65, 3.7)]), exchange("OVER_UNDER_25", [(2.1, 2.12), (1.89, 1.91)])


def test_betfair_gives_the_middle_of_back_and_lay():
    book = fmt.from_betfair([{**m, "event": EVENT} for m in (RESULT, GOALS25)])[9]
    assert book["money"]["usable"] and book["ladders"] == {} and sum(1 / v for v in book["three"].values()) == pytest.approx(1)
    assert 2.22 < book["three"]["1"] < 2.24 and 3.6 < book["three"]["2"] < 3.65 and 3.65 < book["three"]["X"] < 3.7
    ((line, more, less),) = book["totals"]
    assert line == 2.5 and more == pytest.approx(1.9, abs=.01) and less == pytest.approx(2.11, abs=.01)
    assert am.goals_from_odds(book["three"], book["totals"]) == pytest.approx((1.58, 1.20), abs=.02)


@pytest.mark.parametrize("change", [
    dict(total_matched=99.), dict(status="SUSPENDED"), dict(in_play=True), dict(runners=[dict(name="Under 2.5 Goals", best_back_price=2.0, best_lay_price=2.2), GOALS25["runners"][1]]),
    dict(runners=[dict(name="Under 2.5 Goals", best_back_price=None, best_lay_price=2.12), GOALS25["runners"][1]])])
def test_a_thin_or_closed_betfair_market_gives_no_price(change):
    book = fmt.from_betfair([{**RESULT, "event": EVENT}, {**GOALS25, **change, "event": EVENT}])[9]
    assert not book["money"]["usable"] and book["three"] == {} and book["totals"] == [] and book["money"]["MATCH_ODDS"]["matched"] == 5000
    assert not fmt.from_betfair([{**RESULT, "event": EVENT}])[9]["money"]["usable"]


def test_team_names_of_betfair_and_sofascore():
    for a, b in (("Man Utd", "Manchester United"), ("Nottm Forest", "Nottingham Forest"), ("QPR", "Queens Park Rangers"), ("Paris St-G", "Paris Saint-Germain"), ("FC Koln", "1. FC Köln"),
                 ("Mgladbach", "Borussia M'gladbach"), ("Bayern Munich", "FC Bayern München"), ("Lyon", "Olympique Lyonnais"), ("West Brom", "West Bromwich Albion"),
                 ("CD Alaves", "Deportivo Alavés"), ("Hamburg", "Hamburger SV"), ("PSG", "Paris Saint-Germain")):
        assert fmt.same_team(a, b), (a, b)
    assert not fmt.same_team("Man City", "Manchester United") and not fmt.same_team("Bristol City", "Birmingham City") and not fmt.same_team("", "")


def test_a_betfair_match_is_paired_only_when_nothing_else_fits():
    link = dict(match_key=KEY, league_key="premier-league", start_time=START)
    names = {KEY: dict(home_team_name="Sydney FC", away_team_name="Perth Glory")}
    event = lambda number, name, start=EVENT["start_time"]: dict(event_id=number, name=name, start_time=start, market=dict(market_id=f"1.{number}"))
    pair = lambda *events: ob.pair_betfair({"MATCH_ODDS": list(events), "OVER_UNDER_25": list(events)}, [link], names)
    assert [r["betfair_id"] for r in pair(event(1, "Sydney FC v Perth Glory"), event(2, "Melbourne City v Perth Glory"))] == [1]
    assert pair(event(1, "Sydney FC v Perth Glory"), event(2, "Western Sydney Wanderers v Perth Glory")) == []
    assert pair(event(1, "Perth Glory v Sydney FC")) == [] and pair(event(1, "Sydney FC v Perth Glory", "2026-12-30T12:00:00.000Z")) == []


def test_pinnacle_and_betfair_are_read_for_every_match_without_oddspapi():
    db, answers, paths = world()
    transport = lambda url, headers, timeout: answer(429, left=0) if "odds-api1" in url else answers(url, headers, timeout)
    at = lambda hours: START - timedelta(hours=hours)
    collect = lambda now: ob.collect(db, ["k"], now, write=True, transport=transport, clock=lambda: now)[0]
    listed, prices = ob.EXCHANGE + "/event/upcoming", ob.EXCHANGE + "/market/prices"
    asked = lambda hours: (paths.clear(), collect(at(hours)), [p for p in paths if p.startswith(ob.EXCHANGE)])[2]
    assert asked(60) == [] and [r["book"] for r in db[OTHER_BOOK_PRICES].rows] == ["pinnacle"]  # Pinnacle at once, Betfair not yet
    assert asked(35) == [listed, listed]  # the list holds the prices, so nothing more is asked
    assert asked(33) == asked(21) == asked(5) == [] and asked(1) == [prices] and asked(.5) == []
    betfair = [(r["moment"], r["fetched_at"]) for r in db[OTHER_BOOK_PRICES].rows if r["book"] == "betfair"]
    assert betfair == [("now", at(35)), ("late", at(1))]
    (link,) = db[OTHER_BOOK_LINKS].rows
    assert link["pinnacle_id"] == 5 and link["betfair_id"] == 9 and "fixture_id" not in link


def test_a_match_listed_too_early_is_read_once_more_the_day_before():
    db, transport, paths = world()
    book = fmt.from_betfair([{**m, "event": EVENT} for m in (RESULT, GOALS25)])[9]
    db[OTHER_BOOK_LINKS].rows.append(dict(match_key=KEY, start_time=START, league_key="premier-league", betfair_id=9, betfair_markets=["1.MATCH_ODDS", "1.OVER_UNDER_25"]))
    db[OTHER_BOOK_PRICES].rows += ob.price_rows(KEY, dict(betfair=book), "now", START - timedelta(hours=70), ob.BETFAIR, 9)
    source = lambda now: ob.Source(ob.BETFAIR, ["k"], transport=transport, clock=lambda: now)
    read = lambda hours: ob._exchange(db, source(START - timedelta(hours=hours)), db[OTHER_BOOK_LINKS].rows, set(), set(), START - timedelta(hours=hours))
    assert read(40) == read(30) == [] and [r["moment"] for r in read(21)] == ["now"] and [r["moment"] for r in read(2)] == ["late"] and read(.1) == []


def test_a_fresh_betfair_price_is_used_again_and_late_comes_before_a_reading_beside_bet365():
    db, transport, _ = world()
    db[OTHER_BOOK_LINKS].rows.append(dict(match_key=KEY, start_time=START, league_key="premier-league", betfair_id=9, betfair_markets=["1.MATCH_ODDS", "1.OVER_UNDER_25"]))
    book = fmt.from_betfair([{**m, "event": EVENT} for m in (RESULT, GOALS25)])[9]
    db[OTHER_BOOK_PRICES].rows += ob.price_rows(KEY, dict(betfair=book), "now", START - timedelta(hours=30), ob.BETFAIR, 9)
    def read(hours, budget=None):
        at = START - timedelta(hours=hours)
        return [r["moment"] for r in ob._exchange(db, ob.Source(ob.BETFAIR, ["k"], transport=transport, clock=lambda: at, budget=budget), db[OTHER_BOOK_LINKS].rows, {KEY}, set(), at)]
    assert read(26) == [] and read(24) == ["now"]
    assert read(24, ob.LATE_CALLS[ob.BETFAIR]) == [] and read(24, ob.LATE_CALLS[ob.BETFAIR] + 1) == ["now"]
    assert read(1, 1) == ["late"]


def test_pinnacle_rests_between_runs_unless_a_match_is_near():
    db, transport, paths = world()
    def asked(hours):
        paths.clear()
        ob.collect(db, ["k"], START - timedelta(hours=hours), write=True, transport=transport, clock=lambda: START - timedelta(hours=hours))
        return paths.count("/kit/v1/markets")
    assert [asked(h) for h in (30, 28.7, 28, 26.9, 2.4, 1.1)] == [1, 0, 1, 0, 1, 1]


def test_the_job_follows_the_odds_job_and_stores_as_usual():
    from pathlib import Path
    text = (Path(__file__).parents[2] / ".github/workflows/collect-other-books.yml").read_text(encoding="utf-8")
    odds = (Path(__file__).parents[2] / ".github/workflows/v2-odds-scheduler.yml").read_text(encoding="utf-8")
    name = odds.splitlines()[0].removeprefix("name: ")
    assert f'workflows: ["{name}"]' in text and "types: [completed]" in text and "branches: [main]" in text and "schedule:" in text
    assert "dry_run: ${{ inputs.dry_run || false }}" in text  # inputs is empty when the run was not started by hand
    # A run that the guard started is not followed, so there it is a job of the odds workflow.
    job_there = odds[odds.index("  read-other-bookmakers:"):]
    assert "github.triggering_actor == 'github-actions[bot]'" in job_there and "uses: ./.github/workflows/collect-other-books.yml" in job_there and "workflow_call:" in text


def test_a_match_that_moves_keeps_its_ids_and_gets_the_new_time():
    db, transport, _ = world()
    db[OTHER_BOOK_LINKS].rows.append(dict(match_key=KEY, start_time=START - timedelta(days=1), league_key="premier-league", fixture_id="f1", pinnacle_id=5, betfair_id=9, betfair_markets=["a", "b"]))
    ob.collect(db, ["k"], NOW, write=True, transport=transport, clock=lambda: NOW)
    (link,) = db[OTHER_BOOK_LINKS].rows
    assert link["start_time"] == START and link["fixture_id"] == "f1" and link["betfair_markets"] == ["a", "b"]


UPCOMING = dict(results=[dict(id="77", time=str(int(START.timestamp())), league=dict(id="10041282"), home=dict(name="Aston Villa"), away=dict(name="Leeds"))])
BET365 = dict(results=[dict(others=[dict(sp=dict(
    match_shots_on_target=dict(odds=[dict(odds="1.8", header="Over", name="8.5"), dict(odds="1.9", header="Under", name="8.5")]),
    corners_2_way=dict(odds=[dict(odds="1.9", header="Over", name="9.5"), dict(odds="1.8", header="Under", name="9.5")]),
    team_shots_on_target=dict(odds=[dict(odds="1.8", header="1", handicap="Over 4.5"), dict(odds="1.9", header="1", handicap="Under 4.5"), dict(odds="", header="2", handicap="Over 3.5")]),
    shots_on_target=dict(odds=[dict(odds="1.3", header="1+", name="A Player")])))])])


def test_bet365_shots_on_target():
    book = fmt.from_bet365(BET365, 5.)
    assert [(r["scope"], r["line"], r["over"], r["under"]) for r in book["ladders"]["shotsOnGoal"]] == [("all", 8.5, 1.8, 1.9), ("home", 4.5, 1.8, 1.9)]
    assert [(r["scope"], r["line"], r["over"], r["under"]) for r in book["ladders"]["cornerKicks"]] == [("all", 9.5, 1.9, 1.8)]
    assert fmt.from_bet365(dict(results=[]), 5.) is None


def test_the_quota_is_spread_over_the_days_that_are_left():
    left = lambda remaining, days: {"x-ratelimit-requests-remaining": str(remaining), "x-ratelimit-requests-reset": str(days * 86400)}
    assert ob.allowance(left(250, 30), 10, 0) == 8 and ob.allowance(left(245, 30), 10, 5) == 3
    assert ob.allowance(left(10, 3), 10, 0) == 0 and ob.allowance(left(24, 1), 2, 0) == 22 and ob.allowance({}, 0, 0) == 0
    assert ob.allowance(left(230, 30), 20, 0, 2) == 14 and ob.allowance(left(25, 30), 20, 0, 2) == 2 and ob.allowance(left(21, 30), 20, 0, 2) == 1


def answer(status=200, body=b"[]", left=250, days=30):
    return ob.Answer(status, {"x-ratelimit-requests-remaining": str(left), "x-ratelimit-requests-reset": str(days * 86400)}, body)


def test_an_account_without_a_subscription_is_skipped_but_a_used_up_one_is_not():
    asked = []
    def transport(url, headers, timeout):
        asked.append(headers["x-rapidapi-key"])
        return answer(403) if headers["x-rapidapi-key"] == "a" else answer(429, left=0)
    source = ob.Source(ob.PINNACLE, ["a", "b", "c"], transport=transport)
    assert source.get("/x", "goals") is None and asked == ["a", "b"] and source.problem == "status 429"
    assert source.get("/x", "goals") is None and asked == ["a", "b"]


def fixture():
    return dict(match_key=KEY, start_time=START, league_key="premier-league", home_team_key="l:1", away_team_key="l:2", home_team_name="Aston Villa", away_team_name="Leeds United", league_name="L")


def world():
    """One match, all sources answering. Returns the database, the transport and the list of paths."""
    paths = []
    def transport(url, headers, timeout):
        path = url.split(".com", 1)[1]
        paths.append(path.split("?")[0])
        if path.startswith(ob.EXCHANGE):
            asked = {k: v for k, v in (x.split("=") for x in path.split("?")[1].split("&"))}
            markets = [{**m, "event": EVENT} for m in (RESULT, GOALS25)]
            body = markets if paths[-1].endswith("/prices") else dict(events=[{**EVENT, "market": m} for m in markets if m["market_type"] == asked["market_type"]])
            return answer(body=json.dumps(body).encode())
        body = {"/fixtures": [dict(fixtureId="f1", startTime=int(START.timestamp()), externalProviders=dict(sofascoreId=1, pinnacleId=5)),
                              dict(fixtureId="f2", startTime=int(START.timestamp()), externalProviders=dict(sofascoreId=None))],
                "/kit/v1/markets": pinnacle(), "/v3/bet365/prematch": BET365, "/v1/bet365/upcoming": UPCOMING,
                "/fixtures/odds": papi(dict(bet365=[*GOALS, *(price(o, v) for line in (12.5, 13.5, 14.5) for o, v in sides(14, 1.1, line))])),
                "/fixtures/odds/clv": papi(dict(bet365=[price(o, v) for o, v in sides(15, 1.1, 13.5)]), "clv")}[paths[-1]]
        return answer(body=json.dumps(body).encode())
    return Database({FIXTURES_CANONICAL: Table([fixture()])}), transport, paths


def test_a_dry_run_stores_nothing_and_a_second_run_asks_only_for_what_is_new():
    db, transport, paths = world()
    collect = lambda now, write: ob.collect(db, ["k"], now, write=write, transport=transport, clock=lambda: now)[0]
    first = collect(NOW, False)
    assert first["on"] == dict(oddspapi=1, pinnacle=1, betfair=1, bet365=1) and first["read"] == dict(pinnacle=1, betfair=1, bet365=1) and first["prices"] == 4 and not any(t.rows for n, t in db.items() if n != FIXTURES_CANONICAL)
    collect(NOW, True)
    assert {r["match_key"]: (r["pinnacle_id"], r["betfair_id"], len(r["betfair_markets"])) for r in db[OTHER_BOOK_LINKS].rows} == {KEY: (5, 9, 2)}
    assert {(r["book"], r["source"]) for r in db[OTHER_BOOK_PRICES].rows} == {("bet365", "oddspapi"), ("pinnacle", "pinnacle"), ("bet365", "bet365"), ("betfair", "betfair")}
    raw = db[RAW_OTHER_BOOKS].rows
    assert len(raw) == 7 and "k" not in {v for r in raw for v in r.values() if isinstance(v, str)}
    paths.clear()
    collect(NOW + timedelta(hours=2), True)
    assert paths == ["/kit/v1/markets"]


def test_closing_prices_are_read_only_for_matches_with_a_bet():
    db, transport, paths = world()
    ob.collect(db, ["k"], NOW, write=True, transport=transport, clock=lambda: NOW)
    after = START + timedelta(hours=5)
    paths.clear()
    tip = dict(match_key=KEY, match_start_time=START, stat_key="shotsOnGoal", bet=None)
    db[COUNT_TIPS].rows.append(tip)
    ob.collect(db, ["k"], after, write=True, transport=transport, clock=lambda: after)
    assert paths == []  # the match has started and there is no bet to measure
    tip["bet"] = dict(scope="home")
    soon = START - timedelta(hours=1)
    ob.collect(db, ["k"], soon, write=True, transport=transport, clock=lambda: soon)
    ob.collect(db, ["k"], after, write=True, transport=transport, clock=lambda: after)
    ob.collect(db, ["k"], after, write=True, transport=transport, clock=lambda: after)
    assert paths == ["/kit/v1/markets", "/v3/bet365/prematch", ob.EXCHANGE + "/market/prices", "/fixtures/odds/clv"]
    assert {r["moment"] for r in db[OTHER_BOOK_PRICES].rows} == {"now", "late", "closing"}


ROWS = [dict(scope="home", line=line, over=1 / (over(line, 14, 1.1) + .07), under=None) for line in (12.5, 13.5, 14.5)]
SAVED = dict(totalShots=dict(none=[14., 11.], early=[[math.log(13), .3, -.1], [math.log(11), .3, -.1]], late=[[math.log(13), .3, -.1], [math.log(11), .3, -.1]]))


def book(mean, three=None):
    return dict(three=three or {}, totals=[(2.5, 1.9, 1.95)] if three else [], ladders=dict(totalShots=[
        dict(scope="home", line=line, over=1 / (over(line, mean, 1.1) + .04), under=1 / (1 - over(line, mean, 1.1) + .04)) for line in (12.5, 13.5, 14.5)]))


def test_the_variant_is_218_until_another_book_says_something():
    args = "totalShots", ROWS, SAVED, LEARNED, (1.5, 1.2), 24., "first"
    base, same = am.decide(*args), om.decide(*args, {}, {})
    assert same["quotes"] == base["quotes"] and same["bet"] == base["bet"] and not same["market_moved"]
    # A count without a known usual difference is noted but moves nothing. The goals are used at once.
    noted = om.decide(*args, dict(bet365=book(15.)), {})
    assert noted["quotes"] == base["quotes"] and noted["markets"]["home"]["bet365"] == pytest.approx(15, rel=.01)
    sharp = om.decide(*args, dict(pinnacle=book(15., {"1": 1.5, "X": 4.5, "2": 7.})), {})
    assert sharp["goals_from"] == "pinnacle" and sharp["quotes"][0]["mean"] > base["quotes"][0]["mean"]
    moved = om.decide(*args, dict(bet365=book(15.)), {("totalShots", "home", "bet365"): 0.})
    assert moved["market_moved"] and moved["quotes"][0]["market_mean"] == pytest.approx(math.sqrt(14 * 15), rel=.01)
    # A book that usually lies this much higher says nothing new.
    level = om.decide(*args, dict(bet365=book(15.)), {("totalShots", "home", "bet365"): math.log(15 / 14)})
    assert level["quotes"][0]["market_mean"] == pytest.approx(14, rel=.01)
    assert not om.decide(*args, dict(bet365=book(20.)), {("totalShots", "home", "bet365"): 0.})["market_moved"]


def test_pinnacle_and_betfair_share_the_goals():
    sharp = lambda home: dict(three={"1": home, "X": 3.6, "2": 3.7}, totals=[(2.5, 1.9, 1.95)], ladders={})
    a, b = om.goals(dict(pinnacle=sharp(2.0)))[0], om.goals(dict(betfair=sharp(2.2)))[0]
    both, names = om.goals(dict(pinnacle=sharp(2.0), betfair=sharp(2.2), bet365=sharp(3.)))
    assert names == "pinnacle+betfair" and both == pytest.approx([math.sqrt(x * y) for x, y in zip(a, b)])
    thin = dict(three={}, totals=[], ladders={})
    assert om.goals(dict(pinnacle=sharp(2.0), betfair=thin))[1] == "pinnacle" and om.goals(dict(betfair=thin, bet365=sharp(2.)))[1] == "bet365"


def test_the_usual_difference_needs_forty_matches():
    tips = [dict(match_key=str(i), stat_key="totalShots", markets=dict(home=dict(unibet=10., bet365=10.5))) for i in range(40)]
    assert om.usual(tips[:39] + tips[:5]) == {}
    assert om.usual(tips) == {("totalShots", "home", "bet365"): pytest.approx(math.log(1.05))}


def test_value_against_a_price_without_margin():
    (row,) = [r for r in om.compare("totalShots", ROWS, dict(bet365=book(14.), unibet=book(14.)), LEARNED) if r["line"] == 13.5]
    chance = over(13.5, 14, 1.1)
    assert row["how"] == "line" and row["chance"] == pytest.approx(chance) and row["value_over"] == pytest.approx(chance / (chance + .07) - 1)
    bet = dict(scope="home", side="over", line=13.5, odds=2.2)
    closing = om.closing_value(bet, "totalShots", dict(bet365=book(15.), pinnacle=dict(ladders={})), LEARNED)
    assert list(closing) == ["bet365"] and closing["bet365"]["value"] == pytest.approx(over(13.5, 15, 1.1) * 2.2 - 1)
    assert om.closing_value({**bet, "side": "under"}, "totalShots", dict(bet365=book(15.)), LEARNED)["bet365"]["value"] == pytest.approx((1 - over(13.5, 15, 1.1)) * 2.2 - 1)
    assert om.closing_value({**bet, "line": 11.5}, "totalShots", dict(bet365=book(15.)), LEARNED)["bet365"]["how"] == "ladder"


def placed(db, **options):
    snapshots = [dict(match_key=KEY, event_id="1", stat_key="totalShots", period="ALL", scope=r["scope"], line=r["line"], over_odds=r["over"], under_odds=None,
                      snapshot_time=NOW, invalid_for_model=False) for r in ROWS]
    model = average(matches={KEY: SAVED})
    return job.place(db, NOW, {}, model=model, clock=lambda: NOW + timedelta(minutes=1), read=lambda targets, support, now: (snapshots, {KEY: (1.5, 1.2)}, []), **options)


def test_the_job_stores_one_decision_beside_218(monkeypatch):
    db, transport, _ = world()
    monkeypatch.setattr(job, "load_fixture_targets_from_database", lambda **_: [fixture()])
    prices = ob.collect(db, ["k"], NOW, write=False, transport=transport, clock=lambda: NOW)[1]
    (tip,) = placed(db, write=False, extra=prices)
    assert tip["goals_from"] == "pinnacle+betfair" and tip["base"]["goals"] == dict(home=1.5, away=1.2) and tip["compared"] and not db[OTHER_BOOK_TIPS].rows
    ob.collect(db, ["k"], NOW, write=True, transport=transport, clock=lambda: NOW)
    assert len(placed(db, write=True)) == 1 and len(db[OTHER_BOOK_TIPS].rows) == 1
    assert placed(db, write=True) == [] and COUNT_TIPS not in db.keys() - {n for n, t in db.items() if not t.rows}


def test_no_decision_without_a_reading_or_after_kickoff(monkeypatch):
    db, _, _ = world()
    monkeypatch.setattr(job, "load_fixture_targets_from_database", lambda **_: [fixture()])
    assert placed(db, write=True) == []
    stale = ob.price_rows(KEY, dict(bet365=book(14.) | dict(changed=None)), "now", NOW - timedelta(hours=7), ob.ODDSPAPI)
    assert job.fresh_books(stale, NOW.timestamp()) == {}


def daily(left, seconds=36000):
    return {"x-ratelimit-rate-limitation-remaining": str(left), "x-ratelimit-rate-limitation-reset": str(seconds), "x-ratelimit-remaining": "3176281"}


def bet365_only(matches, left=24, shots=True):
    """OddsPapi is used up. BetsAPI answers with its own names for the daily limit. Returns the database, the transport and the numbers read."""
    state, read = dict(left=left), []
    known = {str(i): f for i, f in enumerate(matches)}
    answer365 = BET365 if shots else dict(results=[dict(corners=dict(sp=dict(corners_2_way=BET365["results"][0]["others"][0]["sp"]["corners_2_way"])))])
    def transport(url, headers, timeout):
        if "betsapi2" not in url:
            return answer(429, left=0)
        state["left"] -= 1
        if "/upcoming" in url:
            league = url.split("league_id=")[1]
            body = dict(results=[dict(id=i, time=str(int(f["start_time"].timestamp())), league=dict(id=league), home=dict(name=f["home_team_name"]), away=dict(name=f["away_team_name"])) for i, f in known.items()])
        else:
            read.append(url.split("FI=")[1])
            body = dict(answer365, FI=read[-1])  # every answer is its own, as in reality
        return ob.Answer(200, daily(state["left"]), json.dumps(body).encode())
    return Database({FIXTURES_CANONICAL: Table(matches)}), transport, read


def many(n):
    word = lambda i: "".join(chr(97 + int(d)) for d in f"{i:03}")
    return [{**fixture(), "match_key": f"sofascore:{i}", "home_team_name": f"h{word(i)}", "away_team_name": f"a{word(i)}"} for i in range(n)]


def test_bet365_needs_no_oddspapi_and_starts_the_decision(monkeypatch):
    db, transport, read = bet365_only([fixture()])
    monkeypatch.setattr(job, "load_fixture_targets_from_database", lambda **_: [fixture()])
    report_, _ = ob.collect(db, ["k"], NOW, write=True, transport=transport, clock=lambda: NOW)
    assert report_["on"]["bet365"] == report_["read"]["bet365"] == 1 and report_["on"]["oddspapi"] == 0 and db[OTHER_BOOK_LINKS].rows[0]["bet365_id"] == "0"
    (row,) = db[OTHER_BOOK_PRICES].rows
    assert (row["book"], row["source"], row["moment"], sorted(row["ladders"])) == ("bet365", "bet365", "now", ["cornerKicks", "shotsOnGoal"])
    ob.collect(db, ["k"], NOW + timedelta(hours=2), write=True, transport=transport, clock=lambda: NOW + timedelta(hours=2))
    assert read == ["0"]
    totals = [dict(r, stat_key="shotsOnGoal", line=r["line"] - 9) for r in [dict(match_key=KEY, event_id="1", period="ALL", scope=r["scope"], line=r["line"], over_odds=r["over"], under_odds=None,
                                                                              snapshot_time=NOW, invalid_for_model=False) for r in ROWS]]
    model = average(matches={KEY: dict(shotsOnGoal=SAVED["totalShots"])})
    tips = job.place(db, NOW, {}, model=model, clock=lambda: NOW + timedelta(minutes=1), read=lambda *_: (totals, {KEY: (1.5, 1.2)}, []), write=False)
    assert [t["stat_key"] for t in tips] == ["shotsOnGoal"]


def test_the_matches_are_chosen_by_a_fixed_order_and_six_calls_are_left_for_late():
    matches = many(30)
    db, transport, read = bet365_only(matches)
    for minutes in (0, 20, 61, 122, 130):  # nine calls in an hour, one more just after it, then the reserve for late stops the rest
        at = NOW + timedelta(minutes=minutes)
        ob.collect(db, ["k"], at, write=True, transport=transport, clock=lambda: at)
        assert len(read) == {0: 8, 20: 8, 61: 9}.get(minutes, 15)
    order = sorted(range(30), key=lambda i: ob.sha256(f"sofascore:{i}".encode()).hexdigest())
    assert read == [str(i) for i in order[:len(read)]] and len(read) == 24 - ob.LATE_CALLS[ob.BET365] - ob.RESERVE[ob.BET365] - 1
    db[COUNT_TIPS].rows += [dict(match_key=m["match_key"], match_start_time=START, stat_key="shotsOnGoal", bet=dict(scope="home")) for m in matches[:3]]
    links = db[OTHER_BOOK_LINKS].rows
    source = ob.open_source(db, ob.BET365, ["k"], NOW + timedelta(minutes=122), transport=transport, clock=lambda: START - timedelta(hours=1))
    assert source.budget == 6 and len(ob._late(db, source, links, START - timedelta(hours=1))) == 3


def test_a_bet365_answer_without_shots_is_not_stored_and_is_asked_for_again_after_eight_hours():
    db, transport, read = bet365_only([fixture()], shots=False)
    go = lambda hours: ob.collect(db, ["k"], START - timedelta(hours=hours), write=True, transport=transport, clock=lambda: START - timedelta(hours=hours))
    for hours in (35, 33, 29):
        go(hours)
    assert read == ["0"] and db[OTHER_BOOK_PRICES].rows == [] and len(db[RAW_OTHER_BOOKS].rows) == 2
    go(26)
    assert read == ["0", "0"]


def test_the_hour_before_counts_in_proportion():
    ten, at = [datetime(2026, 12, 26, 11, 16, tzinfo=UTC)] * 10, datetime(2026, 12, 26, 12, 27, 30, tzinfo=UTC)
    assert ob.hour_load(ten, ten[0]) == 10 and round(ob.hour_load(ten, at), 2) == 5.42
    assert ob.hour_load(ten + [at] * 4, at) < 10 < ob.hour_load(ten + [at] * 5, at) and ob.hour_load(ten, at + timedelta(hours=1)) == 0


def test_a_daily_limit_is_read_and_forgotten_when_it_is_renewed():
    assert ob.quota(daily(20)) == (20, 36000) and ob.quota({"x-ratelimit-remaining": "9"}) == (None, None)
    assert ob.allowance(daily(20), 2, 4) == 18
    db = Database({RAW_OTHER_BOOKS: Table([dict(source=ob.BET365, fetched_at=NOW, quota=daily(2, 3600))])})
    assert ob.open_source(db, ob.BET365, ["k"], NOW + timedelta(minutes=50)).budget == 0
    assert ob.open_source(db, ob.BET365, ["k"], NOW + timedelta(minutes=70)).budget is None


def test_the_report_measures_bets_against_the_last_prices():
    start = NOW - timedelta(hours=5)
    bet = dict(scope="home", side="over", line=13.5, odds=2.2)
    tip = dict(_id="t", version="average_218", match_key=KEY, stat_key="totalShots", stage="first", observed_at=start, match_start_time=start, bet=bet)
    quote = lambda mean: [dict(scope=s, blend_mean=mean) for s in ("home", "away")]
    mine = dict(tip, version=om.VERSION, market_moved=True, quotes=quote(15.), base=dict(quotes=quote(12.), bet=None))
    db = Database({COUNT_TIPS: Table([tip]), OTHER_BOOK_TIPS: Table([mine]), COUNT_MODELS: Table([average()]),
                   COUNT_RESULTS: Table([dict(match_key=KEY, stat_key="totalShots", counts=dict(home=15, away=15, all=30))]),
                   OTHER_BOOK_PRICES: Table(ob.price_rows(KEY, dict(bet365=book(15.) | dict(changed=None)), "closing", NOW, ob.ODDSPAPI))})
    out = report.report(db, NOW, 30)
    row = out["average_218"]["totalShots"]
    assert row["bets"] == row["settled"] == 1 and row["profit_per_bet"] == 1.2 and row["books"]["bet365"]["value"] == pytest.approx(over(13.5, 15, 1.1) * 2.2 - 1, abs=1e-3)
    assert out["betfair"] == {}
    assert out["variant_against_218"] == dict(matches=1, verdict="UNPROVEN") and out["same_moment_218"] == {}
    assert report.count_loss(15, 15., 1.2) < report.count_loss(15, 12., 1.2)
    assert sum(math.exp(-report.count_loss(n, 5., 1.2)) for n in range(60)) == pytest.approx(1)


def test_the_report_tells_what_betfair_rests_on():
    books = fmt.from_betfair([{**m, "event": EVENT} for m in (RESULT, GOALS25)])
    rows = [*ob.price_rows(KEY, dict(betfair=books[9]), "now", NOW, ob.BETFAIR), *ob.price_rows(KEY, dict(pinnacle=fmt.from_pinnacle(pinnacle())[5]), "now", NOW, ob.PINNACLE)]
    out = report.exchange_summary(rows)
    assert set(out) == {"now"} and out["now"]["usable"] == out["now"]["readings"] == 1 and out["now"]["matched_1x2"] == 5000 and out["now"]["goals_from_pinnacle"] is not None


def test_a_reading_of_goals_alone_starts_no_decision(monkeypatch):
    db, _, _ = world()
    monkeypatch.setattr(job, "load_fixture_targets_from_database", lambda **_: [fixture()])
    books = fmt.from_betfair([{**m, "event": EVENT} for m in (RESULT, GOALS25)])
    assert placed(db, write=True, extra=ob.price_rows(KEY, dict(betfair=books[9]), "now", NOW, ob.BETFAIR)) == []


def test_the_new_collections_are_known_and_indexed():
    mine = {RAW_OTHER_BOOKS, OTHER_BOOK_LINKS, OTHER_BOOK_PRICES, OTHER_BOOK_TIPS, BET365_TIPS}
    assert mine <= set(CANONICAL_COLLECTION_NAMES) and mine <= {r["collection"] for r in build_core_index_plan()}


def line365(mean, scope="home"):
    """One line close to even, as bet365 sells it."""
    line = math.floor(mean) + .5
    p = over(line, mean, LEARNED["team_spread"])
    return dict(scope=scope, line=line, over=1 / (p + .04), under=1 / (1 - p + .04))


def test_bets_at_bet365_go_both_ways_and_need_a_gap():
    go = lambda mean, stat="totalShots", odds=None: bm.decide(stat, [line365(mean) | (odds or {})], {stat: SAVED["totalShots"]}, LEARNED, (1., 1.), 24., "first")  # our forecast is 13
    same = go(13.)  # no gap, so our chance is bet365's own and nothing is worth its margin
    assert same["bet"] is None and same["quotes"][0]["blend"] == pytest.approx(over(13.5, 13, LEARNED["team_spread"])) and same["quotes"][0]["market_mean"] == pytest.approx(13)
    low, high = go(10.)["bet"], go(17.)["bet"]
    assert (low["side"], high["side"]) == ("over", "under") and high["probability"] == pytest.approx(1 - go(17.)["quotes"][0]["blend"])
    assert high["ev"] == pytest.approx(high["probability"] * high["odds"] - 1) and high["ev"] > 0
    assert go(17., "cornerKicks")["bet"] is None and go(17., "cornerKicks")["quotes"]
    assert go(17., odds=dict(under=1.45))["bet"] is None and go(17., odds=dict(under=None)) == dict(quotes=[], bet=None)


def bet365_world(three=True):
    """A stored bet365 reading, with or without Pinnacle's goals."""
    rows = ob.price_rows(KEY, dict(bet365=dict(three={}, totals=[], changed=None, ladders=dict(totalShots=[line365(18.)]))), "now", NOW, ob.BET365)
    if three:
        rows += ob.price_rows(KEY, dict(pinnacle=dict(three={"1": 2.1, "X": 3.5, "2": 3.6}, totals=[(2.5, 1.9, 1.95)], changed=None, ladders={})), "now", NOW - timedelta(hours=1), ob.PINNACLE)
    return Database({FIXTURES_CANONICAL: Table([fixture()]), OTHER_BOOK_PRICES: Table(rows)})


def test_the_job_stores_bet365_decisions_without_unibet():
    go = lambda db, write=True, at=NOW + timedelta(minutes=1): job.place_bet365(db, at, write=write, model=average(matches={KEY: SAVED}), clock=lambda: at)
    db = bet365_world()
    assert len(go(db, write=False)) == 1 and db[BET365_TIPS].rows == []
    (tip,) = go(db)
    assert tip["bet"]["side"] == "under" and tip["observed_at"] == NOW and tip["goals_from"] == "pinnacle" and tip["stage"] == "1d" and tip["_id"] == f"{bm.VERSION}:{KEY}:totalShots"
    assert go(db) == [] and len(db[BET365_TIPS].rows) == 1 and not db[OTHER_BOOK_TIPS].rows
    assert go(bet365_world(three=False)) == []  # waits for goal odds
    assert go(bet365_world(), at=NOW + timedelta(hours=7)) == [] and go(bet365_world(), at=START + timedelta(minutes=1)) == []
    gone = bet365_world()
    gone[FIXTURES_CANONICAL].rows[0]["status_type"] = "postponed"
    assert go(gone) == []


def late_world(bets, early, budget, later=0):
    matches = many(12)
    links = [dict(match_key=m["match_key"], start_time=START + timedelta(hours=5 if i >= 12 - later else 0), bet365_id=str(i)) for i, m in enumerate(matches)]
    db, transport, read = bet365_only(matches, left=budget + ob.RESERVE[ob.BET365])
    db[OTHER_BOOK_PRICES].rows += [dict(match_key=f"sofascore:{i}", book="bet365", source="bet365", moment="now", fetched_at=NOW) for i in early]
    db[BET365_TIPS].rows += [dict(match_key=f"sofascore:{i}", stat_key="totalShots", bet=dict(side="under")) for i in (*bets, *range(12 - later, 12))]
    source = ob.Source(ob.BET365, ["k"], transport=transport, clock=lambda: START - timedelta(hours=1), budget=budget)
    ob._late(db, source, links, START - timedelta(hours=1))
    return [int(i) for i in read]


def test_the_last_price_is_read_with_or_without_a_bet_but_bets_come_first():
    read = late_world([4], [1, 2, 3], 22)
    assert len(read) == ob.HOURLY[ob.BET365] and read[0] == 4 and set(read[1:4]) == {1, 2, 3}  # then those with neither, as far as the hour goes
    assert late_world([4], [1, 2, 3], 2, later=2) == [4]  # two bets later in the day keep the last calls
    assert len(late_world([], [], 22)) == ob.HOURLY[ob.BET365]


def test_a_match_without_shots_the_day_before_is_read_until_the_last_hours():
    db, transport, read = bet365_only([fixture()], shots=False)
    seen = []
    def go(hours, use):
        at = START - timedelta(hours=hours)
        rows = ob.collect(db, ["k"], at, write=True, transport=use, clock=lambda: at)[1]
        seen.append([r["moment"] for r in rows if r["book"] == "bet365"])
    for hours in (30, 20, 11):
        go(hours, transport)
    assert seen == [[], [], []] and len(read) == 3
    _, shots, more = bet365_only([fixture()])
    go(3, shots), go(1, shots), go(.5, shots)
    assert seen[3:] == [["now"], ["late"], []] and len(more) == 2


def test_a_match_first_listed_the_same_day_gets_its_number_and_its_reading():
    db, transport, read = bet365_only([fixture()])
    empty = lambda url, headers, timeout: ob.Answer(200, daily(20), json.dumps(dict(results=[])).encode()) if "betsapi2" in url else answer(429, left=0)
    go = lambda hours, use: ob.collect(db, ["k"], START - timedelta(hours=hours), write=True, transport=use, clock=lambda: START - timedelta(hours=hours))[0]["on"]["bet365"]
    assert [go(24, empty), go(20, transport), go(15, transport)] == [0, 0, 1] and read == ["0"]


def test_the_coverage_counts_only_played_matches():
    matches = [*many(4), {**fixture(), "match_key": "sofascore:off", "status_type": "postponed"}]
    row = lambda i, moment: dict(match_key=f"sofascore:{i}", book="bet365", moment=moment)
    db = Database({FIXTURES_CANONICAL: Table(matches), OTHER_BOOK_PRICES: Table([row(0, "now"), row(0, "late"), row(1, "late"), dict(row(2, "late"), book="pinnacle")]),
                   BET365_TIPS: Table([dict(match_key="sofascore:0")])})
    out = report.coverage(db, START + timedelta(hours=3))
    assert out["all"] == out[fixture()["league_key"]] == dict(matches=4, before=1, late=2, both=1, decided=1)
    assert report.coverage(db, START - timedelta(hours=3))["all"]["matches"] == 0


def test_the_report_grades_bets_at_bet365_and_follows_the_price():
    start, quotes = NOW - timedelta(hours=5), lambda market, mean: [dict(scope=s, market_mean=market, mean=mean, blend_mean=mean) for s in ("home", "away")]
    tip = lambda key: dict(_id=key, version=bm.VERSION, match_key=key, stat_key="totalShots", stage="1d", observed_at=start, match_start_time=start,
                           bet=dict(scope="home", side="under", line=13.5, odds=1.9), quotes=quotes(16., 13.))
    keys, middle = ("a", "b"), math.sqrt(16 * 13)
    late = [r for k in keys for r in ob.price_rows(k, dict(bet365=dict(three={}, totals=[], changed=None, ladders=dict(totalShots=[line365(middle), line365(middle, scope="away")]))), "late", start, ob.BET365)]
    stats = [dict(match_key=k, stat_key="totalShots", period="ALL", scope=s, actual_value=v, home_value=12, away_value=13, total_value=25) for k in keys for s, v in (("home", 12), ("away", 13), ("all", 25))]
    db = Database({BET365_TIPS: Table([tip(k) for k in keys]), OTHER_BOOK_PRICES: Table(late), COUNT_MODELS: Table([average()]), MATCH_STATS_CANONICAL: Table(stats),
                   MATCH_RESULTS_CANONICAL: Table([dict(match_key=k, status_type="finished", home_score=1, away_score=0) for k in keys])})
    out = report.report(db, NOW, 30)["bet365"]
    assert out["matches"] == out["with_late_price"] == 2 and out["over"] == {} and out["price_moves"]["share"] == pytest.approx(.5, abs=.01)
    row = out["under"]["totalShots"]
    assert row["bets"] == row["settled"] == 2 and row["profit_per_bet"] == .9 and row["books"]["bet365"]["bets"] == 2
    assert out["counts_against_the_price"]["matches"] == 2 and out["counts_against_the_price"]["difference"] < 0


def accounts(quota, matches=30):
    """BetsAPI with several accounts. quota: key -> calls left, None for no subscription. Returns the database, a run and who answered."""
    state, used = dict(quota), []
    db, single, _ = bet365_only(many(matches))
    def transport(url, headers, timeout):
        key = headers["x-rapidapi-key"]
        if "betsapi2" not in url:
            return answer(429, left=0)
        used.append(key)
        if state[key] is None:
            return ob.Answer(403, {}, b"{}")
        if state[key] <= 0:
            return ob.Answer(429, daily(0), b"{}")
        state[key] -= 1
        return ob.Answer(200, daily(state[key]), single(url, headers, timeout).body)
    def run(at=NOW):
        return ob.collect(db, list(quota), at, write=True, transport=transport, clock=lambda: at)[0]["sources"]["bet365"]
    return db, run, used


def test_bet365_uses_every_account_each_inside_its_own_limits():
    db, run, used = accounts(dict(a=24, b=None, c=24, d=24))
    said = run()
    assert [used.count(k) for k in "abcd"] == [9, 1, 9, 9] and said["calls"] == 27  # nine an hour each
    stored = {r.get("account") for r in db[RAW_OTHER_BOOKS].rows if r["source"] == ob.BET365}
    assert stored == {ob.account_id(k) for k in "abcd"} and not {"a", "b", "c", "d"} & stored
    run(NOW + timedelta(hours=2, minutes=1))
    assert used.count("b") == 1 and len({r["match_key"] for r in db[OTHER_BOOK_PRICES].rows}) == 30  # the refused one rests a day


def test_a_used_up_account_gives_way_and_old_answers_count_for_the_first():
    db, run, used = accounts(dict(a=0, c=24), matches=3)
    assert run()["problem"] is None and used[0] == "a" and used.count("a") == 1 and used.count("c") == 4
    old = Database({RAW_OTHER_BOOKS: Table([dict(source=ob.BET365, kind="before", fetched_at=NOW, quota=daily(5))])})
    pool = ob.open_accounts(old, ob.BET365, ["a", "c"], NOW)
    assert [s.budget for s in pool.each] == [3, None] and pool.budget is None


def test_a_fault_at_the_provider_does_not_burn_the_other_accounts():
    used = []
    pool = ob.open_accounts(Database(), ob.BET365, ["a", "c"], NOW, transport=lambda url, headers, timeout: used.append(1) or ob.Answer(500, {}, b""), clock=lambda: NOW)
    assert pool.get("/x", "before") is None and pool.get("/x", "before") is None and pool.problem == "status 500" and len(used) == 1
