from datetime import timedelta
import json
import zlib

import pytest

pytest.importorskip("pandas")

from scripts.forward_v2 import collect_other_books as job
from scripts.forward_v2 import watch_closing_window as watch
from scripts.forward_v2.settle_count_bets import LAST_ASIDE, last_reading, settle_bet365
from tests.v2.test_bet365_bets import Table
from tests.v2.test_other_books import NOW, Database
from ullebets_v2.odds import corner_leagues as cl
from ullebets_v2.odds import other_books as ob
from ullebets_v2.odds.service import load_fixture_targets_from_database
from ullebets_v2.read_api.http import dispatch_get
from ullebets_v2.storage import collections as c
from ullebets_v2.storage.indexes import build_core_index_plan
from ullebets_v2.support.corner_leagues import CORNER_LEAGUES, LINES_ONLY, Aside, support_documents

START, KEY = NOW + timedelta(hours=30), "sofascore:7"
NEW = {c.CORNER_MATCHES, c.CORNER_PRICES, c.CORNER_SNAPSHOTS, c.CORNER_COUNTS}


def event(number=7, league=238, home="Sporting Braga", away="CD Nacional", start=START, status="notstarted", **more):
    return dict(id=number, homeTeam=dict(name=home), awayTeam=dict(name=away), tournament=dict(uniqueTournament=dict(id=league)), startTimestamp=int(start.timestamp()), status=dict(type=status), **more)


def days(monkeypatch, events):
    """SofaScore's lists: country -> matches."""
    asked = []
    def fetch(*, date, support_docs, **_):
        asked.append((support_docs["leagues"][0]["category_id"], date))
        return [dict(events=[e for e in events if e["tournament"]["uniqueTournament"]["id"] in {x["league_id"] for x in support_docs["leagues"]}])]
    monkeypatch.setattr(cl, "fetch_live_fixture_batches", fetch)
    return asked


def pinnacle(over=1.9, under=1.95, at=NOW):
    team = dict(points=5.5, over=over, under=under)
    base = dict(starts=START.isoformat().replace("+00:00", ""), home="Braga", away="Nacional", last=int(at.timestamp()))
    data = dict(events=[dict(base, event_id=1, parent_id=None, league_id=2386, league_name="Portugal - Primeira Liga", periods={}),
                        dict(base, event_id=2, parent_id=1, league_id=6600, league_name="Portugal - Primeira Liga Corners", periods=dict(num_0=dict(period_status=1, team_total=dict(home=team))))])
    return dict(raw_key=f"p{at}", source="pinnacle", kind="goals", query={}, quota={}, fetched_at=at, payload=zlib.compress(json.dumps(data).encode()))


def unibet(over, asked=None, minutes=1):
    def read(targets, support, now):
        if asked is not None:
            asked.append([(t["home_team_name"], t["away_team_name"]) for t in targets])
        return [dict(match_key=t["match_key"], stat_key=stat, period="ALL", scope="home", line=5.5, over_odds=over, under_odds=1.6, snapshot_time=now) for t in targets for stat in ("cornerKicks", "totalShots")], {}, []
    return read


class Bet365:
    """Hands out the league's list and one match at a time."""
    def __init__(self, book=None, budget=200):
        self.calls, self.budget, self.raw, self.problem, self.book, self.asked = 0, budget, [], None, book, []

    def get(self, path, kind, **query):
        self.calls, self.asked = self.calls + 1, self.asked + [(kind, query.get("FI") or query["league_id"])]
        self.raw.append(dict(raw_key=f"b{NOW}{self.calls}{kind}{query}", source="bet365", kind=kind, query=query, fetched_at=NOW, quota={}))
        if kind == "corner_links":
            return dict(results=[dict(id="99", league=dict(id=str(query["league_id"])), home=dict(name="SC Braga"), away=dict(name="CD Nacional de Madeira"), time=str(int(START.timestamp())))]), NOW
        return dict(found=self.book), NOW


@pytest.fixture(autouse=True)
def sources(monkeypatch):
    monkeypatch.setattr(cl, "fetch_list_view_payload", lambda url, transport=None: (url, dict(events=[dict(event=dict(id=5, homeName="S.C. Braga", awayName="Nacional Madeira", start=START.isoformat()))])))
    monkeypatch.setattr(cl, "from_bet365", lambda data, at: data["found"] and dict(three=None, totals=[], changed=at, ladders=data["found"]))


def world(monkeypatch, over=2.2):
    db = Database()
    days(monkeypatch, [event()])
    cl.read_matches(db, NOW, None)
    db[c.RAW_OTHER_BOOKS].rows.append(pinnacle())
    assert cl.read_pinnacle(db, NOW) == 1 and cl.read_unibet(db, NOW, unibet(over)) == 1
    return db


def test_names_that_differ_are_paired_and_doubt_is_left_alone():
    at = dict(start=START)
    match = lambda home, away, key="a": dict(match_key=key, home_team_name=home, away_team_name=away, start_time=START)
    found = lambda e, *m: cl.pair({1: dict(at, home=e[0], away=e[1])}, list(m))
    assert found(("S.C. Braga", "Nacional Madeira"), match("Sporting Braga", "CD Nacional")) == {"a": 1}
    assert found(("Sheff Wed", "Mansfield"), match("Sheffield Wednesday", "Mansfield Town")) == {"a": 1}
    assert found(("Bradford City", "Notts County"), match("Lincoln City", "Derby County")) == {}  # only words that many teams have
    assert found(("Braga", "Porto"), match("Braga", "Benfica")) == {}
    assert found(("Braga", "Porto"), match("Braga", "Porto"), match("SC Braga", "FC Porto", "b")) == {}
    for theirs, ours in ((("Hearts", "Kilmarnock"), ("Heart of Midlothian", "Kilmarnock")), (("Reims", "Laval"), ("Stade de Reims", "Stade Lavallois")),
                         (("Kocaelispor", "Kasimpasa"), ("Kocaelispor", "Kas\u0131mpa\u015fa")), (("AE Kifisias", "Asteras Tripolis"), ("AE Kifisia", "Asteras Aktor"))):
        assert found(theirs, match(*ours)) == {"a": 1}
    assert found(("Real Oviedo", "Real Valladolid"), match("Real Sociedad B", "Real Zaragoza")) == {}
    late = match("Braga", "Porto")
    late["start_time"] += timedelta(minutes=16)
    assert found(("Braga", "Porto"), late) == {}


def test_the_matches_never_reach_the_ordinary_collections(monkeypatch):
    db = Database()
    asked = days(monkeypatch, [event(), event(8, 24, "Luton", "Barnsley"), event(9, 17, "Arsenal", "Chelsea")])
    assert cl.read_matches(db, NOW, None) == dict(seen=6, failed=0) and {d for _, d in asked} == {"2026-12-26", "2026-12-27", "2026-12-28"}
    assert len(asked) == 30  # ten countries
    assert {m["match_key"]: m["league_key"] for m in db[c.CORNER_MATCHES].rows} == {KEY: "primeira-liga", "sofascore:8": "league-one"}
    assert not db[c.FIXTURES_CANONICAL].rows and load_fixture_targets_from_database(database=db, reference_time=NOW) == []
    assert cl.pinnacle_leagues(db, NOW) == (1957, 2386, 6303, 6600)
    asked.clear()
    assert cl.read_matches(db, NOW + timedelta(hours=1), None)["seen"] == 0 and not asked
    cl.read_matches(db, NOW + timedelta(hours=9), None)
    assert {country for country, _ in asked} >= {1, 44} and {day for country, day in asked if country not in (1, 44)} <= {"2026-12-29"}  # the new ones once a day


def test_the_ordinary_call_to_pinnacle_holds_the_leagues_too(monkeypatch):
    urls, db = [], Database({c.FIXTURES_CANONICAL: type(Database()["x"])([dict(match_key="m", league_key="premier-league", start_time=START, home_team_name="A", away_team_name="B")])})
    ob._goals(db, type("S", (), dict(get=lambda self, path, kind, **q: urls.append(q["league_ids"])))(), [dict(match_key="m", league_key="premier-league", start_time=START)], {}, NOW, (2386, 6600))
    assert len(urls) == 1 and {"2386", "6600", str(ob.LEAGUES["premier-league"][1])} <= set(urls[0].split(","))


def test_pinnacle_and_unibet_are_compared_and_the_bet_says_which_league(monkeypatch):
    db = world(monkeypatch)
    assert {r["stat_key"] for r in db[c.CORNER_SNAPSHOTS].rows} == {"cornerKicks"} and not db[c.MARKET_SNAPSHOTS].rows and not db[c.OTHER_BOOK_PRICES].rows
    (tip,) = job.place_pinnacle(Aside(db), NOW, write=True, clock=lambda: NOW)
    assert (tip["league_key"], tip["bet"]["book"], tip["bet"]["side"], tip["bet"]["agrees_218"], tip["home_team_name"]) == ("primeira-liga", "unibet", "over", None, "Sporting Braga")
    assert job.place_pinnacle(Aside(db), NOW, write=True, clock=lambda: NOW) == [] and job.place_pinnacle(db, NOW, write=True, clock=lambda: NOW) == []
    _, body = dispatch_get(db, "/api/v1/bets/pinnacle", {})
    assert [(b["leagueName"], b["cornerLeague"]) for b in body["bets"]] == [("Primeira Liga", True)] and body["groups"]["cornerLeagues"]["bets"] == 1 and body["groups"]["oldLeagues"]["bets"] == 0


def test_unibet_is_read_again_only_when_another_bookmaker_was(monkeypatch):
    db, asked = world(monkeypatch), []
    later = NOW + timedelta(minutes=50)
    assert cl.read_unibet(db, later, unibet(2.2, asked)) == 0 and not asked
    db[c.RAW_OTHER_BOOKS].rows.append(pinnacle(at=later))
    assert cl.read_pinnacle(db, later) == 1 and cl.read_unibet(db, later + timedelta(minutes=1), unibet(2.2, asked)) == 1 and asked == [[("S.C. Braga", "Nacional Madeira")]]


def test_bet365_is_read_once_and_again_near_kickoff_only_with_a_bet(monkeypatch):
    db = Database()
    days(monkeypatch, [event()])
    cl.read_matches(db, NOW, None)
    book = dict(cornerKicks=[dict(scope="home", line=5.5, over=1.8, under=2.2)], totalShots=[dict(scope="home", line=9.5, over=1.8, under=2.)])
    source = Bet365(book)
    assert cl.read_bet365(db, NOW, source)["read"] == 1 and source.asked == [("corner_links", 10042035), ("corner_before", "99")]
    assert [set(r["ladders"]) for r in db[c.CORNER_PRICES].rows] == [{"cornerKicks"}] and cl.read_bet365(db, NOW, Bet365(book))["calls"] == 0
    near = START - timedelta(minutes=60)
    assert cl.read_bet365(db, near, Bet365(book))["calls"] == 0
    db[c.PINNACLE_TIPS].rows.append(dict(_id="t", match_key=KEY, match_start_time=START, bet=dict(book="bet365")))
    last = Bet365(book)
    assert cl.read_bet365(db, near, last)["calls"] == 1 and last.asked == [("corner_late", "99")] and cl.read_bet365(db, near, Bet365(book))["calls"] == 0


def test_bet365_rests_without_corners_and_leaves_calls_for_the_ordinary_leagues(monkeypatch):
    db = Database()
    days(monkeypatch, [event()])
    cl.read_matches(db, NOW, None)
    assert cl.read_bet365(db, NOW, Bet365(budget=cl.KEEP))["calls"] == 0
    assert cl.read_bet365(db, NOW, Bet365(None))["calls"] == 2 and not db[c.CORNER_PRICES].rows
    assert cl.read_bet365(db, NOW + timedelta(hours=1), Bet365(None))["calls"] == 0
    assert cl.read_bet365(db, NOW + ob.NUMBERS_AGAIN + timedelta(minutes=1), Bet365(None))["calls"] == 1
    db[c.RAW_OTHER_BOOKS].rows += [dict(raw_key=str(i), source="bet365", kind="corner_before", query=dict(FI=str(i)), fetched_at=NOW) for i in range(cl.BET365_CALLS)]
    assert cl.read_bet365(db, NOW + timedelta(hours=9), Bet365(None))["calls"] == 0


def near(monkeypatch, *books, minutes=30, book=dict(cornerKicks=[dict(scope="home", line=5.5, over=1.8, under=2.2)])):
    db = Database()
    days(monkeypatch, [event()])
    cl.read_matches(db, NOW, None)
    db[c.CORNER_MATCHES].rows[0]["bet365_id"] = "99"
    db[c.PINNACLE_TIPS].rows += [dict(_id=b, match_key=KEY, match_start_time=START, observed_at=NOW, stat_key="cornerKicks", bet=dict(book=b, scope="home", line=5.5, side="over")) for b in books]
    def go(left=minutes, budget=200, book=book, over=2.):
        source, asked, at = Bet365(book, budget), [], START - timedelta(minutes=left)
        source.get = lambda path, kind, _get=source.get, **query: (_get(path, kind, **query)[0], at)
        found = cl.read_last(db, at, lambda: source, unibet(over, asked), clock=lambda: at)
        return found, source.asked, len(asked)
    return db, go


def test_the_last_odds_are_read_once_half_an_hour_before_and_only_where_there_is_a_bet(monkeypatch):
    db, go = near(monkeypatch, "bet365", "unibet")
    nothing = (dict(calls=0, read=0, problem=False), [], 0)
    assert go(31) == nothing and go(9) == nothing
    assert go(30) == (dict(calls=1, read=2, problem=False), [("corner_last", "99")], 1) and go(20) == nothing
    assert [r["moment"] for r in db[c.CORNER_PRICES].rows] == ["track"] and {r["stat_key"] for r in db[c.CORNER_SNAPSHOTS].rows} == {"cornerKicks"}
    assert last_reading(db[c.PINNACLE_TIPS].rows[0], list(Aside(db)[c.OTHER_BOOK_PRICES].rows)) == [dict(scope="home", line=5.5, over=1.8, under=2.2)]
    assert near(monkeypatch)[1]() == nothing
    assert near(monkeypatch, "bet365")[1]()[1:] == ([("corner_last", "99")], 0) and near(monkeypatch, "unibet")[1]()[1:] == ([], 1)


def test_an_older_reading_does_not_do_and_a_missing_one_is_asked_for_again(monkeypatch):
    db, go = near(monkeypatch, "bet365")
    late = START - timedelta(minutes=100)
    db[c.CORNER_PRICES].rows.append(dict(price_key="x", match_key=KEY, book="bet365", moment="late", fetched_at=late, ladders={}))
    assert go(30, book=None)[0] == dict(calls=1, read=0, problem=True)
    assert go(20, budget=cl.KEEP_NEAR)[0] == dict(calls=0, read=0, problem=True)  # the ordinary leagues come first
    assert go(20)[0] == dict(calls=1, read=1, problem=False)


def test_no_bet_is_decided_from_the_last_reading(monkeypatch):
    db, go = near(monkeypatch, "bet365")
    go(30)
    db[c.PINNACLE_TIPS].rows.clear()
    at = START - timedelta(minutes=30)
    db[c.CORNER_PRICES].rows.append(dict(price_key="p", match_key=KEY, book="pinnacle", source="pinnacle", moment="now", fetched_at=at, ladders=dict(cornerKicks=[dict(scope="home", line=5.5, over=1.5, under=2.6)])))
    assert job.place_pinnacle(Aside(db), at, write=True, clock=lambda: at) == [] and job.place_disagreement(Aside(db), at, write=True, clock=lambda: at) == []


def test_the_watch_reads_them_with_the_reader_of_the_job(monkeypatch):
    db, _ = near(monkeypatch, "unibet")
    monkeypatch.setattr(job, "read_unibet", unibet(2.))
    monkeypatch.setattr(watch, "open_accounts", lambda *a: pytest.fail("no bet at bet365"))
    assert watch.read_last_corners(db, [], START - timedelta(minutes=30)) == dict(calls=0, read=1, problem=False)


STATS = [dict(period="ALL", groups=[dict(statisticsItems=[dict(key="cornerKicks", homeValue=7, awayValue=3)])]), dict(period="1ST", groups=[dict(statisticsItems=[dict(key="cornerKicks", homeValue=1, awayValue=1)])])]


def played(monkeypatch, **more):
    db = world(monkeypatch)
    db[c.PINNACLE_RESULTS] = Table()
    job.place_pinnacle(Aside(db), NOW, write=True, clock=lambda: NOW)
    cl.read_unibet(db, START - timedelta(minutes=100), unibet(2.0))
    days(monkeypatch, [event(**{**dict(status="finished", homeScore=dict(current=2), awayScore=dict(current=0)), **more})])
    asked = []
    monkeypatch.setattr(cl, "fetch_match_statistics", lambda match_id, **_: asked.append(match_id) or type("R", (), dict(data=STATS))())
    return db, asked


def grade(db, now):
    return settle_bet365(db, now, dry_run=False, source=c.PINNACLE_TIPS, target=c.PINNACLE_RESULTS, last_minutes=LAST_ASIDE)


def test_a_bet_is_graded_with_the_corners_and_the_last_odds(monkeypatch):
    db, asked = played(monkeypatch)
    now = START + timedelta(hours=4)
    assert cl.read_counts(db, now, None, None) == dict(waiting=1, asked=1, counted=1) and asked == ["7"]
    assert grade(db, now)["graded"] == 0 and grade(Aside(db), now)["graded"] == 1  # the ordinary grading does not know the match
    (row,) = db[c.PINNACLE_RESULTS].rows
    assert (row["actual"], row["won"], row["closing_odds"]) == (7, True, 2.0) and row["profit"] == pytest.approx(1.2)
    assert not db[c.MATCH_RESULTS_CANONICAL].rows and not db[c.MATCH_STATS_CANONICAL].rows and cl.read_counts(db, now, None, None)["waiting"] == 0


@pytest.mark.parametrize("more", [dict(status="inprogress"), dict(status="postponed"), dict(start=START + timedelta(hours=4)), dict(number=70)])
def test_a_match_that_is_not_over_or_was_moved_is_not_graded(monkeypatch, more):
    db, asked = played(monkeypatch, **more)
    now = START + timedelta(hours=4)
    assert cl.read_counts(db, now, None, None) == dict(waiting=1, asked=1, counted=0) and not asked and grade(Aside(db), now)["graded"] == 0
    assert cl.read_counts(db, now + timedelta(hours=1), None, None)["waiting"] == 0 and cl.read_counts(db, now + timedelta(hours=6), None, None)["waiting"] == 1


def test_a_match_without_a_bet_costs_nothing_to_grade(monkeypatch):
    db, asked = played(monkeypatch)
    db[c.PINNACLE_TIPS].rows[0]["bet"] = None
    assert cl.read_counts(db, START + timedelta(hours=4), None, None) == dict(waiting=0, asked=0, counted=0) and not asked


def test_a_full_round_is_counted_over_several_runs(monkeypatch):
    db, asked = played(monkeypatch)
    match, tip = db[c.CORNER_MATCHES].rows[0], db[c.PINNACLE_TIPS].rows[0]
    for i in range(100, 109):
        db[c.CORNER_MATCHES].rows.append({**match, "match_key": f"m{i}", "source_match_id": str(i)})
        db[c.PINNACLE_TIPS].rows.append({**tip, "_id": f"m{i}", "match_key": f"m{i}"})
    days(monkeypatch, [event(i, status="finished", homeScore=dict(current=1), awayScore=dict(current=1)) for i in (7, *range(100, 109))])
    now = START + timedelta(hours=4)
    assert [cl.read_counts(db, now, None, None) for _ in range(3)] == [dict(waiting=10, asked=6, counted=6), dict(waiting=4, asked=4, counted=4), dict(waiting=0, asked=0, counted=0)] and len(asked) == 10


def test_the_whole_run_reads_before_it_decides_and_stores_nothing_elsewhere(monkeypatch):
    db = Database()
    days(monkeypatch, [event()])
    db[c.RAW_OTHER_BOOKS].rows.append(pinnacle())
    monkeypatch.setattr(job, "open_accounts", lambda *a, **k: Bet365(dict(cornerKicks=[dict(scope="home", line=5.5, over=1.8, under=2.2)])))
    report = job.corners_aside(db, NOW, {}, [], read=unibet(2.2), clock=lambda: NOW)
    assert (report["pinnacle"], report["unibet"], report["bet365"]["read"], report["disagreement"]["decisions"], report["pinnacle_judge"]["decisions"]) == (1, 1, 1, 1, 2)
    assert set(k for k, t in db.items() if t.rows) <= NEW | {c.RAW_OTHER_BOOKS, c.DISAGREEMENT_TIPS, c.PINNACLE_TIPS}


def test_the_leagues_are_apart_from_the_ordinary_ones():
    assert not set(CORNER_LEAGUES) & set(ob.LEAGUES) and NEW <= set(c.CANONICAL_COLLECTION_NAMES) and NEW <= {r["collection"] for r in build_core_index_plan()}
    assert set(Aside.NAMES.values()) == NEW and {x["league_key"] for x in support_documents()["leagues"]} == set(CORNER_LEAGUES) - LINES_ONLY == {"league-one", "league-two", "primeira-liga"}
    numbers = [n for x in CORNER_LEAGUES.values() for n in (x.pinnacle[0], x.pinnacle[1])]
    assert len(LINES_ONLY) == 8 and len(set(numbers)) == 22 and len({x.sofascore for x in CORNER_LEAGUES.values()}) == len({x.bet365 for x in CORNER_LEAGUES.values()}) == 11
    assert Aside({c.PINNACLE_TIPS: 1, c.CORNER_MATCHES: 2})[c.PINNACLE_TIPS] == 1


# --- The eight leagues followed for one model only -----------------------------------------------------------------------
BOOK = dict(cornerKicks=[dict(scope="home", line=5.5, over=1.8, under=2.2)])


class Day(Bet365):
    """Has a league's list, the list of a day in two pages, and the matches."""
    def __init__(self, *events, **more):
        super().__init__(**{"book": BOOK, **more})
        self.events = events

    def get(self, path, kind, **query):
        self.calls, self.asked = self.calls + 1, self.asked + [query.get("FI") or query.get("league_id") or (query["day"], query["page"])]
        self.raw.append(dict(raw_key=f"d{NOW}{self.calls}{kind}{query}", source="bet365", kind=kind, query=query, fetched_at=NOW, quota={}))
        if "FI" in query:
            return dict(found=self.book), NOW
        mine = [e for e in self.events if "day" not in query and e["league"]["id"] == str(query["league_id"]) or query.get("page") == 2]
        return dict(results=mine, pager=dict(per_page=50, total=60)), NOW


def listed(number, league, name, home, away, start=START):
    return dict(id=str(number), league=dict(id=str(league), name=name), home=dict(name=home), away=dict(name=away), time=str(int(start.timestamp())))


def lines(monkeypatch, *matches, sharp=NOW):
    """matches: number, league and teams, all read at SofaScore and with corner odds at Pinnacle."""
    db = Database()
    days(monkeypatch, [event(*m) for m in matches])
    cl.read_matches(db, NOW, None)
    db[c.CORNER_PRICES].rows += [dict(price_key=f"p{m[0]}", match_key=f"sofascore:{m[0]}", book="pinnacle", moment="lines", fetched_at=sharp, ladders=BOOK) for m in matches]
    return db


DUNDEE = (21, 36, "Dundee FC", "Dundee United")
AT_BET365 = listed(501, 10041335, "Scotland Premiership", "Dundee", "Dundee Utd")


def test_the_new_leagues_get_one_reading_of_their_own_kind(monkeypatch):
    db = lines(monkeypatch, DUNDEE)
    source = Day(AT_BET365)
    assert cl.read_lines(db, NOW, source) == dict(due=1, calls=2, read=1, problem=None) and source.asked == [10041335, "501"]
    assert {r["moment"] for r in db[c.CORNER_PRICES].rows} == {"lines"} and cl.read_lines(db, NOW, Day(AT_BET365))["calls"] == 0
    # No other model, and no other reading, knows that they are there.
    assert cl.read_bet365(db, NOW, Bet365(BOOK))["calls"] == 0 and cl.read_unibet(db, NOW, unibet(2.2)) == 0
    for place in (job.place_pinnacle, job.place_disagreement):
        assert place(Aside(db), NOW, write=True, clock=lambda: NOW) == []


def test_pinnacles_odds_on_them_are_marked_too(monkeypatch):
    db = Database()
    days(monkeypatch, [event(*DUNDEE)])
    cl.read_matches(db, NOW, None)
    raw = pinnacle()
    data = json.loads(zlib.decompress(raw["payload"]).decode().replace("2386", "2421").replace("6600", "6519").replace("Braga", "Dundee").replace("Nacional", "Dundee United"))
    db[c.RAW_OTHER_BOOKS].rows.append({**raw, "payload": zlib.compress(json.dumps(data).encode())})
    assert cl.pinnacle_leagues(db, NOW) == (2421, 6519) and cl.read_pinnacle(db, NOW) == 1 and db[c.CORNER_PRICES].rows[0]["moment"] == "lines"


@pytest.mark.parametrize("sharp", [None, NOW - timedelta(minutes=21)])
def test_nothing_is_asked_without_odds_from_pinnacle_at_the_same_moment(monkeypatch, sharp):
    db = lines(monkeypatch, DUNDEE, sharp=sharp or NOW)
    if not sharp:
        db[c.CORNER_PRICES].rows.clear()
    assert cl.read_lines(db, NOW, Day(AT_BET365)) == dict(due=0, calls=0, read=0)


def test_the_other_leagues_go_first(monkeypatch):
    db = lines(monkeypatch, DUNDEE)
    assert cl.read_lines(db, NOW, Day(AT_BET365, budget=cl.LINES_KEEP))["calls"] == 0 and cl.LINES_KEEP > cl.KEEP
    # What they have spent never takes a call from the first three leagues.
    db[c.RAW_OTHER_BOOKS].rows += [dict(raw_key=str(i), source="bet365", kind="lines_before", query=dict(FI=f"x{i}"), fetched_at=NOW) for i in range(cl.LINES_CALLS - 1)]
    assert cl.read_lines(db, NOW, Day(AT_BET365))["calls"] == 1
    days(monkeypatch, [event()])
    cl.read_matches(db, NOW + timedelta(hours=9), None)
    assert cl.read_bet365(db, NOW + timedelta(hours=9), Bet365(BOOK))["calls"] == 2


def test_the_first_to_begin_goes_first_whatever_the_league(monkeypatch):
    early = START - timedelta(hours=5)
    db = lines(monkeypatch, DUNDEE, (22, 182, "Metz", "Nancy", early), (23, 54, "Eibar", "Burgos"))
    source = Day(AT_BET365, listed(502, 10041083, "France Ligue 2", "Metz", "Nancy", early), listed(503, 10036538, "Spain Segunda", "Eibar", "Burgos"))
    monkeypatch.setattr(cl, "LINES_RUN", 5)
    assert cl.read_lines(db, NOW, source)["read"] == 2 and source.asked[3] == "502" and len(source.asked) == 5


def test_a_match_without_corners_rests(monkeypatch):
    db = lines(monkeypatch, DUNDEE)
    assert cl.read_lines(db, NOW, Day(AT_BET365, book=None)) == dict(due=1, calls=2, read=0, problem=None)
    assert cl.read_lines(db, NOW + timedelta(minutes=10), Day(AT_BET365))["calls"] == 0


def test_a_league_without_a_number_is_found_in_the_list_of_the_day_and_remembered(monkeypatch):
    db = lines(monkeypatch, (31, 52, "Gaziantep FK", "Galatasaray"))
    turkish = [listed(601, 777, "Turkey Super Lig", "Gaziantep", "Galatasaray"), listed(602, 778, "Turkey 1 Lig", "Gaziantep", "Galatasaray")]
    source = Day(*turkish)
    day = f"{START:%Y%m%d}"
    assert cl.read_lines(db, NOW, source)["read"] == 1 and source.asked == [(day, 1), (day, 2), "601"]
    (match,) = db[c.CORNER_MATCHES].rows
    assert (match["bet365_id"], match["bet365_league"]) == ("601", 777)
    db[c.CORNER_MATCHES].rows.append({k: v for k, v in {**match, "match_key": "sofascore:32", "home_team_name": "Rizespor", "away_team_name": "Fenerbahçe"}.items() if k not in ("bet365_id", "bet365_league")})
    db[c.CORNER_PRICES].rows.append(dict(price_key="p32", match_key="sofascore:32", book="pinnacle", moment="lines", fetched_at=NOW, ladders=BOOK))
    db[c.RAW_OTHER_BOOKS].rows.clear()
    again = Day(listed(603, 777, "Turkey Super Lig", "Rizespor", "Fenerbahce"))
    assert cl.read_lines(db, NOW, again)["read"] == 1 and again.asked == [777, "603"]


def test_their_last_odds_come_after_those_of_the_others(monkeypatch):
    db = Database()
    days(monkeypatch, [event(*DUNDEE), event()])
    cl.read_matches(db, NOW, None)
    for row in db[c.CORNER_MATCHES].rows:
        row["bet365_id"] = row["source_match_id"]
        db[c.CORNER_LINE_TIPS].rows.append(dict(_id=row["match_key"], match_key=row["match_key"], match_start_time=START, bet=dict(book="bet365")))
    db[c.CORNER_MATCHES].rows.sort(key=lambda m: m["league_key"] == "primeira-liga")
    source, at = Day(), START - timedelta(minutes=30)
    source.get = lambda path, kind, _get=source.get, **query: (_get(path, kind, **query)[0], at)
    assert cl.read_last(db, at, lambda: source, unibet(2.), clock=lambda: at)["read"] == 2 and source.asked == ["7", "21"]
