from datetime import UTC, datetime, timedelta
import json
import math
from types import SimpleNamespace

import pytest

pytest.importorskip("pandas")

from scripts.forward_v2 import collect_other_books as job, report_other_books as report
from tests.v2.test_average_model import average
from ullebets_v2.ev_model import average_model as am, other_books_model as om
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.odds import other_books as ob, other_books_format as fmt
from ullebets_v2.storage.collections import (
    CANONICAL_COLLECTION_NAMES, COUNT_MODELS, COUNT_RESULTS, COUNT_TIPS, FIXTURES_CANONICAL, OTHER_BOOK_LINKS, OTHER_BOOK_PRICES, OTHER_BOOK_TIPS, RAW_OTHER_BOOKS,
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
                 ("Mgladbach", "Borussia M'gladbach"), ("Bayern Munich", "FC Bayern München"), ("Lyon", "Olympique Lyonnais"), ("West Brom", "West Bromwich Albion")):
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


def test_a_match_that_moves_keeps_its_ids_and_gets_the_new_time():
    db, transport, _ = world()
    db[OTHER_BOOK_LINKS].rows.append(dict(match_key=KEY, start_time=START - timedelta(days=1), league_key="premier-league", fixture_id="f1", pinnacle_id=5, betfair_id=9, betfair_markets=["a", "b"]))
    ob.collect(db, ["k"], NOW, write=True, transport=transport, clock=lambda: NOW)
    (link,) = db[OTHER_BOOK_LINKS].rows
    assert link["start_time"] == START and link["fixture_id"] == "f1" and link["betfair_markets"] == ["a", "b"]


BET365 = dict(results=[dict(others=[dict(sp=dict(
    match_shots_on_target=dict(odds=[dict(odds="1.8", header="Over", name="8.5"), dict(odds="1.9", header="Under", name="8.5")]),
    team_shots_on_target=dict(odds=[dict(odds="1.8", header="1", handicap="Over 4.5"), dict(odds="1.9", header="1", handicap="Under 4.5"), dict(odds="", header="2", handicap="Over 3.5")]),
    shots_on_target=dict(odds=[dict(odds="1.3", header="1+", name="A Player")])))])])


def test_bet365_shots_on_target():
    book = fmt.from_bet365(BET365, 5.)
    assert [(r["scope"], r["line"], r["over"], r["under"]) for r in book["ladders"]["shotsOnGoal"]] == [("all", 8.5, 1.8, 1.9), ("home", 4.5, 1.8, 1.9)]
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
                "/kit/v1/markets": pinnacle(), "/v3/bet365/prematch": BET365,
                "/fixtures/odds": papi(dict(bet365=[*GOALS, *(price(o, v) for line in (12.5, 13.5, 14.5) for o, v in sides(14, 1.1, line))])),
                "/fixtures/odds/clv": papi(dict(bet365=[price(o, v) for o, v in sides(15, 1.1, 13.5)]), "clv")}[paths[-1]]
        return answer(body=json.dumps(body).encode())
    return Database({FIXTURES_CANONICAL: Table([fixture()])}), transport, paths


def test_a_dry_run_stores_nothing_and_a_second_run_asks_only_for_what_is_new():
    db, transport, paths = world()
    collect = lambda now, write: ob.collect(db, ["k"], now, write=write, transport=transport, clock=lambda: now)[0]
    first = collect(NOW, False)
    assert first["on"] == dict(oddspapi=1, pinnacle=1, betfair=1) and first["read"] == dict(pinnacle=1, betfair=1) and first["prices"] == 4 and not any(t.rows for n, t in db.items() if n != FIXTURES_CANONICAL)
    collect(NOW, True)
    assert {r["match_key"]: (r["pinnacle_id"], r["betfair_id"], len(r["betfair_markets"])) for r in db[OTHER_BOOK_LINKS].rows} == {KEY: (5, 9, 2)}
    assert {(r["book"], r["source"]) for r in db[OTHER_BOOK_PRICES].rows} == {("bet365", "oddspapi"), ("pinnacle", "pinnacle"), ("bet365", "bet365"), ("betfair", "betfair")}
    raw = db[RAW_OTHER_BOOKS].rows
    assert len(raw) == 6 and "k" not in {v for r in raw for v in r.values() if isinstance(v, str)}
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
    mine = {RAW_OTHER_BOOKS, OTHER_BOOK_LINKS, OTHER_BOOK_PRICES, OTHER_BOOK_TIPS}
    assert mine <= set(CANONICAL_COLLECTION_NAMES) and mine <= {r["collection"] for r in build_core_index_plan()}
