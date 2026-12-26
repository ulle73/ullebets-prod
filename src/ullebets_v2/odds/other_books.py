"""Collect the odds of bet365, Pinnacle, Betfair and unibet.com as a reference for the Swedish Unibet prices.

Six kinds of calls, each inside the free plan of its source:
  links    OddsPapi's list of matches per league. It carries SofaScore's and Pinnacle's match ids, so no team names are compared.
  goals    Pinnacle's goals and corners for every coming match in one call
  before   one reading per match 18 to 36 hours before kickoff: bet365, Pinnacle and unibet.com, and bet365's shots on target
  late     bet365's shots on target once more, 10 to 150 minutes before kickoff, when there is a bet. No source keeps a closing price for them
  exchange Betfair's 1X2 and 2.5 goals with the money behind them, up to twelve matches in one call, together with before and late
  after    opening and closing prices of a played match that has a bet

One account per source is used, the first that has a subscription. When it is used up the source rests until its quota is renewed.
Everything lives in collections of its own. Models, closing lines and the page read none of it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
import gzip
from hashlib import sha256
import json
from math import ceil
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import zlib

from ullebets_v2.odds.other_books_format import from_bet365, from_betfair, from_oddspapi, from_pinnacle, same_team
from ullebets_v2.storage.bulk import upsert_rows
from ullebets_v2.storage.collections import (
    COUNT_TIPS, FIXTURES_CANONICAL, OTHER_BOOK_LINKS, OTHER_BOOK_PRICES, OTHER_BOOK_TIPS, RAW_OTHER_BOOKS,
)

ODDSPAPI, PINNACLE, BET365, BETFAIR = "oddspapi", "pinnacle", "bet365", "betfair"
GOALS_ONLY = (PINNACLE, BETFAIR)  # a reading of these alone is no reason to make a decision about shots
HOSTS = {ODDSPAPI: "odds-api1.p.rapidapi.com", PINNACLE: "pinnacle-betting-odds.p.rapidapi.com", BET365: "betsapi2.p.rapidapi.com",
         BETFAIR: "betfair-exchange.p.rapidapi.com"}
RESERVE = {ODDSPAPI: 10, PINNACLE: 20, BET365: 2, BETFAIR: 20}  # calls that are always left
# League key -> SofaScore's id, which OddsPapi shares, and Pinnacle's league and corner league.
LEAGUES = {
    "premier-league": (17, 1980, 5487), "la-liga": (8, 2196, 5490), "serie-a": (23, 2436, 5488), "bundesliga": (35, 1842, 5874),
    "ligue-1": (34, 2036, 6267), "brasileirao-serie-a": (325, 1834, 6310), "a-league-men": (136, 1766, 6782),
    "championship": (18, 1977, 5938), "eredivisie": (37, 1928, 6312),
}
# Betfair's competitions. It has no SofaScore id, so matches are paired on league, kickoff and both names.
COMPETITIONS = {"premier-league": 10932509, "championship": 7129730, "la-liga": 117, "serie-a": 81, "bundesliga": 59, "ligue-1": 55, "a-league-men": 12117172}
EXCHANGE = "/api/betfair/v1"
MARKETS = 24  # ids in one call, two for each match. The provider takes 25
BEFORE = timedelta(hours=18), timedelta(hours=36)
LATE = timedelta(minutes=10), timedelta(minutes=150)
AFTER = timedelta(hours=3), timedelta(days=14)
LINK_AHEAD, LINK_AGAIN = timedelta(days=4), timedelta(days=2)
NOT_PLAYED = ("postponed", "cancelled", "canceled")


@dataclass
class Answer:
    status: int
    headers: dict
    body: bytes


def fetch(url: str, headers: dict, timeout: int) -> Answer:
    try:
        with urlopen(Request(url, headers=headers), timeout=timeout) as response:
            status, seen, body = response.status, dict(response.headers.items()), response.read()
    except HTTPError as error:
        status, seen, body = error.code, dict(error.headers.items()), b""
    except (URLError, TimeoutError):
        return Answer(0, {}, b"")
    return Answer(status, {k.lower(): v for k, v in seen.items()}, gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body)


def allowance(headers: dict, reserve: int, spent_today: int) -> int:
    """Calls that may still be made today when what is left is spread evenly over the days until the quota is renewed."""
    try:
        left, seconds = int(headers["x-ratelimit-requests-remaining"]), int(headers["x-ratelimit-requests-reset"])
    except (KeyError, TypeError, ValueError):
        return 0
    free, days = left - reserve, max(1, ceil(seconds / 86400))
    return max(0, min(free, ceil((free + spent_today) / days) - spent_today))


@dataclass
class Source:
    """One provider. budget: calls left today, None until the first answer has told."""
    name: str
    keys: list[str]
    transport: Callable[..., Answer] = fetch
    clock: Callable[[], datetime] = lambda: datetime.now(UTC)
    budget: int | None = None
    spent: int = 0
    slot: int = 0
    calls: int = 0
    problem: str | None = None
    raw: list = field(default_factory=list)

    def get(self, path: str, kind: str, **query) -> tuple[Any, datetime] | None:
        if self.problem or self.budget is not None and self.budget <= 0:
            return None
        while self.slot < len(self.keys):
            url = f"https://{HOSTS[self.name]}{path}?{urlencode(query, safe=',')}"
            answer = self.transport(url, {"x-rapidapi-host": HOSTS[self.name], "x-rapidapi-key": self.keys[self.slot],
                                          "accept": "application/json", "user-agent": "odds-reader/1.0"}, 60)
            if answer.status in (401, 403) and not self.calls:
                self.slot += 1  # this account has no subscription. An account that runs out is never swapped for another.
                continue
            break
        else:
            self.problem = "no subscription"
            return None
        self.calls, self.spent = self.calls + 1, self.spent + 1
        at = self.clock()
        self.budget = allowance(answer.headers, RESERVE[self.name], self.spent)
        if answer.status != 200:
            self.problem = f"status {answer.status}"
            return None
        try:
            data = json.loads(answer.body)
        except ValueError:
            self.problem = "not json"
            return None
        self.raw.append(dict(raw_key=f"{self.name}|{kind}|{at.isoformat()}|{sha256(answer.body).hexdigest()[:16]}", source=self.name, kind=kind, query=query,
                             fetched_at=at, payload=zlib.compress(answer.body, 9), bytes=len(answer.body), sha256=sha256(answer.body).hexdigest(),
                             quota={k: v for k, v in answer.headers.items() if k.startswith("x-ratelimit-requests")}))
        return data, at


def open_source(db, name: str, keys: list[str], now: datetime, **options) -> Source:
    """Remembers what was spent the last day and what the provider last said was left."""
    recent = list(db[RAW_OTHER_BOOKS].find({"source": name, "fetched_at": {"$gte": now - timedelta(days=1)}}, {"quota": 1, "fetched_at": 1}))
    source = Source(name, keys, spent=len(recent), **options)
    if recent:
        source.budget = allowance(max(recent, key=lambda r: r["fetched_at"])["quota"], RESERVE[name], len(recent))
    return source


def price_rows(match_key: str, books: dict, moment: str, at: datetime, source: str, event_id=None) -> list[dict]:
    return [dict(price_key=f"{match_key}|{source}|{name}|{moment}|{at.isoformat()}", match_key=match_key, book=name, source=source, moment=moment, fetched_at=at,
                 changed_at=datetime.fromtimestamp(book["changed"], UTC) if book["changed"] else None, three=book["three"],
                 totals=[list(t) for t in book["totals"]], ladders=book["ladders"], event_id=event_id,
                 **({"money": book["money"]} if "money" in book else {})) for name, book in books.items()]


def link_rows(fixtures: list[dict], league: str, at: datetime) -> list[dict]:
    rows = []
    for f in fixtures:
        ids = f.get("externalProviders") or {}
        if ids.get("sofascoreId"):
            rows.append(dict(match_key=f"sofascore:{ids['sofascoreId']}", league_key=league, fixture_id=f["fixtureId"],
                             pinnacle_id=ids.get("pinnacleId"), start_time=datetime.fromtimestamp(f["startTime"], UTC), seen_at=at))
    return rows


def _links(db, source: Source, coming: dict, now: datetime) -> list[dict]:
    """Ask again for a league that has a match within four days without a link, at most every second day."""
    known = {r["match_key"] for r in db[OTHER_BOOK_LINKS].find({"match_key": {"$in": list(coming)}}, {"match_key": 1})} if coming else set()
    asked = {(r.get("query") or {}).get("tournamentId") for r in db[RAW_OTHER_BOOKS].find(
        {"source": ODDSPAPI, "kind": "links", "fetched_at": {"$gte": now - LINK_AGAIN}}, {"query": 1})}
    rows = []
    for league, (tournament, *_) in LEAGUES.items():
        missing = any(f["league_key"] == league and k not in known and f["start_time"] <= now + LINK_AHEAD for k, f in coming.items())
        if not missing or tournament in asked:
            continue
        found = source.get("/fixtures", "links", tournamentId=tournament, startTimeFrom=int(now.timestamp()), startTimeTo=int((now + timedelta(days=9)).timestamp()))
        if found:
            rows += link_rows(found[0] if isinstance(found[0], list) else [], league, found[1])
    return rows


def _goals(source: Source, links: list[dict]) -> list[dict]:
    leagues = sorted({x for r in links for x in LEAGUES[r["league_key"]][1:] if x})
    matches = {r["pinnacle_id"]: r for r in links if r.get("pinnacle_id")}
    if not leagues or not matches:
        return []
    found = source.get("/kit/v1/markets", "goals", sport_id=1, league_ids=",".join(map(str, leagues)), is_have_odds="true", event_type="prematch")
    if not found:
        return []
    data, at = found
    return [row for event, book in from_pinnacle(data).items() if event in matches and matches[event]["start_time"] > at
            for row in price_rows(matches[event]["match_key"], {"pinnacle": book}, "now", at, PINNACLE)]


def _before(db, papi: Source, bet365: Source, links: list[dict], now: datetime) -> list[dict]:
    due = sorted((r for r in links if BEFORE[0] < r["start_time"] - now <= BEFORE[1]), key=lambda r: (r["start_time"], r["match_key"]))
    read = {r["match_key"] for r in db[OTHER_BOOK_PRICES].find({"match_key": {"$in": [r["match_key"] for r in due]}, "source": ODDSPAPI, "moment": "now"},
                                                              {"match_key": 1})} if due else set()
    rows = []
    for link in due:
        if link["match_key"] in read:
            continue
        found = papi.get("/fixtures/odds", "before", fixtureId=link["fixture_id"], bookmakers="bet365,pinnacle,unibet")
        if not found:
            break
        data, at = found[0][0] if isinstance(found[0], list) and found[0] else found[0], found[1]
        if not data or at >= link["start_time"]:
            continue
        rows += price_rows(link["match_key"], from_oddspapi(data, "now"), "now", at, ODDSPAPI)
        number = ((data.get("bookmakers") or {}).get("bet365") or {}).get("bookmakerFixtureId")
        shots = bet365.get("/v3/bet365/prematch", "before", FI=number) if number else None
        book = from_bet365(shots[0], shots[1].timestamp()) if shots else None
        if book and shots[1] < link["start_time"]:
            rows += price_rows(link["match_key"], {"bet365": book}, "now", shots[1], BET365, number)
    return rows


def _late(db, bet365: Source, now: datetime) -> list[dict]:
    window = {"match_start_time": {"$gte": now + LATE[0], "$lte": now + LATE[1]}, "bet": {"$ne": None}, "stat_key": "shotsOnGoal"}
    start = {r["match_key"]: r["match_start_time"] for name in (COUNT_TIPS, OTHER_BOOK_TIPS) for r in db[name].find(window, {"match_key": 1, "match_start_time": 1})}
    known = list(db[OTHER_BOOK_PRICES].find({"match_key": {"$in": sorted(start)}, "source": BET365}, {"match_key": 1, "moment": 1, "event_id": 1})) if start else []
    done, rows = {r["match_key"] for r in known if r["moment"] == "late"}, []
    for key, number in sorted({r["match_key"]: r["event_id"] for r in known if r.get("event_id")}.items(), key=lambda x: (start[x[0]], x[0])):
        found = bet365.get("/v3/bet365/prematch", "late", FI=number) if key not in done else None
        book = from_bet365(found[0], found[1].timestamp()) if found else None
        if book and found[1] < start[key]:
            rows += price_rows(key, {"bet365": book}, "late", found[1], BET365, number)
    return rows


def pair_betfair(found: dict, links: list[dict], names: dict) -> list[dict]:
    """found: market type -> Betfair's events. A match is paired only when exactly one event fits, and that event fits no other match."""
    events = {}
    for kind, rows in found.items():
        for e in rows:
            if e.get("market"):
                events.setdefault(e["event_id"], dict(name=e["name"], start=datetime.fromisoformat(e["start_time"].replace("Z", "+00:00")), markets={}))["markets"][kind] = e["market"]["market_id"]
    fits = {}
    for link in links:
        f = names[link["match_key"]]
        for event, e in events.items():
            home, _, away = e["name"].partition(" v ")
            if abs(e["start"] - link["start_time"]) <= timedelta(minutes=15) and len(e["markets"]) == len(found) and same_team(home, f["home_team_name"] or "") and same_team(away, f["away_team_name"] or ""):
                fits.setdefault(link["match_key"], []).append(event)
    taken = [e for found_events in fits.values() for e in found_events]
    return [{**link, "betfair_id": fits[link["match_key"]][0], "betfair_markets": sorted(events[fits[link["match_key"]][0]]["markets"].values())}
            for link in links if len(fits.get(link["match_key"], [])) == 1 and taken.count(fits[link["match_key"]][0]) == 1]


def _betfair_links(db, source: Source, links: list[dict], coming: dict, now: datetime) -> list[dict]:
    """Two calls per league, when it has a match within four days without Betfair's ids, at most every second day."""
    asked = {(r.get("query") or {}).get("competition_id") for r in db[RAW_OTHER_BOOKS].find(
        {"source": BETFAIR, "kind": "links", "fetched_at": {"$gte": now - LINK_AGAIN}}, {"query": 1})}
    rows = []
    for league, competition in COMPETITIONS.items():
        missing = [r for r in links if r["league_key"] == league and not r.get("betfair_id")]
        if competition in asked or not any(r["start_time"] <= now + LINK_AHEAD for r in missing):
            continue
        found = {}
        for kind in ("MATCH_ODDS", "OVER_UNDER_25"):
            answer = source.get(f"{EXCHANGE}/event/upcoming", "links", sport_id=1, competition_id=competition, market_type=kind, currency="GBP", sort="start_time", page=1)
            if answer:
                found[kind] = answer[0].get("events") or []
        if len(found) == 2:
            rows += pair_betfair(found, missing, coming)
    return rows


def _exchange(db, source: Source, links: list[dict], read_now: set, now: datetime) -> list[dict]:
    """Betfair for the matches the other books were just read for, then once more shortly before kickoff when there is a bet."""
    known = {r["match_key"]: r for r in links if r.get("betfair_id")}
    window = {"match_start_time": {"$gte": now + LATE[0], "$lte": now + LATE[1]}, "bet": {"$ne": None}}
    soon = {r["match_key"] for name in (COUNT_TIPS, OTHER_BOOK_TIPS) for r in db[name].find(window, {"match_key": 1})} & set(known)
    soon -= {r["match_key"] for r in db[OTHER_BOOK_PRICES].find({"match_key": {"$in": sorted(soon)}, "source": BETFAIR, "moment": "late"}, {"match_key": 1})} if soon else set()
    rows = []
    for moment, keys in (("now", sorted(read_now & set(known))), ("late", sorted(soon))):
        for i in range(0, len(keys), MARKETS // 2):
            part = {known[k]["betfair_id"]: k for k in keys[i:i + MARKETS // 2]}
            found = source.get(f"{EXCHANGE}/market/prices", "exchange", market_ids=",".join(m for k in part.values() for m in known[k]["betfair_markets"]), currency="GBP")
            for event, book in from_betfair(found[0]).items() if found else ():
                if event in part and known[part[event]]["start_time"] > found[1]:
                    rows += price_rows(part[event], {"betfair": book}, moment, found[1], BETFAIR, event)
    return rows


def _after(db, papi: Source, now: datetime) -> list[dict]:
    """Closing prices, first for matches with a bet from 218 or its variant. Without a bet there is nothing to measure."""
    window = {"match_start_time": {"$gte": now - AFTER[1], "$lte": now - AFTER[0]}, "bet": {"$ne": None}}
    wanted = {r["match_key"]: r["match_start_time"] for name in (COUNT_TIPS, OTHER_BOOK_TIPS) for r in db[name].find(window, {"match_key": 1, "match_start_time": 1})}
    keys, links, done = sorted(wanted, key=lambda k: (wanted[k], k)), {}, set()
    for i in range(0, len(keys), 100):
        where = {"match_key": {"$in": keys[i:i + 100]}}
        links |= {r["match_key"]: r for r in db[OTHER_BOOK_LINKS].find(where)}
        done |= {r["match_key"] for r in db[OTHER_BOOK_PRICES].find({**where, "moment": "closing"}, {"match_key": 1})}
    rows = []
    for key in keys:
        if key in done or key not in links:
            continue
        found = papi.get("/fixtures/odds/clv", "after", fixtureId=links[key]["fixture_id"], bookmakers="bet365,pinnacle,unibet")
        if not found:
            break
        for moment in ("opening", "closing"):
            rows += price_rows(key, from_oddspapi(found[0], moment), moment, found[1], ODDSPAPI)
    return rows


def collect(db, keys: list[str], now: datetime, *, write: bool, transport=fetch, clock=lambda: datetime.now(UTC)) -> tuple[dict, list[dict]]:
    """One pass. Without write nothing is stored, but the calls are made and count against the quota."""
    papi, pinnacle, bet365, betfair = sources = tuple(open_source(db, name, keys, now, transport=transport, clock=clock) for name in (ODDSPAPI, PINNACLE, BET365, BETFAIR))
    coming = {f["match_key"]: f for f in db[FIXTURES_CANONICAL].find({"start_time": {"$gt": now, "$lte": now + timedelta(days=8)}, "league_key": {"$in": list(LEAGUES)}},
                                                                     {"match_key": 1, "start_time": 1, "league_key": 1, "status_type": 1, "home_team_name": 1, "away_team_name": 1})
              if f.get("status_type") not in NOT_PLAYED}
    fresh = _links(db, papi, coming, now)
    links = {r["match_key"]: r for r in db[OTHER_BOOK_LINKS].find({"start_time": {"$gt": now, "$lte": now + timedelta(days=8)}})}
    fresh = [{**{k: v for k, v in links.get(r["match_key"], {}).items() if k != "_id"}, **r} for r in fresh]  # keeps Betfair's ids
    links |= {r["match_key"]: r for r in fresh}
    links = [r for k, r in links.items() if k in coming and r["start_time"] > now]
    # The bets come first: a closing price can be read for two weeks, a price before kickoff only once.
    rows = _goals(pinnacle, links) + _late(db, bet365, now) + _before(db, papi, bet365, links, now)
    paired = {r["match_key"]: r for r in _betfair_links(db, betfair, links, coming, now)}
    links = [paired.get(r["match_key"], r) for r in links]
    rows += _exchange(db, betfair, links, {r["match_key"] for r in rows if r["moment"] == "now" and r["source"] == ODDSPAPI}, now) + _after(db, papi, now)
    fresh = [*({r["match_key"]: r for r in fresh} | {k: {n: v for n, v in r.items() if n != "_id"} for k, r in paired.items()}).values()]
    if write:
        raw = [r for s in sources for r in s.raw]
        for name, part, key, insert in ((RAW_OTHER_BOOKS, raw, "raw_key", True), (OTHER_BOOK_LINKS, fresh, "match_key", False), (OTHER_BOOK_PRICES, rows, "price_key", True)):
            if part:
                upsert_rows(db[name], part, key_fields=(key,), insert_only=insert)
    report = dict(matches=len(coming), linked=len(links), new_links=len(fresh), on_betfair=sum(bool(r.get("betfair_id")) for r in links), prices=len(rows), write=write,
                  moments={m: len({r["match_key"] for r in rows if r["moment"] == m}) for m in ("now", "late", "opening", "closing")},
                  sources={s.name: dict(calls=s.calls, left_today=s.budget, problem=s.problem) for s in sources})
    return report, rows
