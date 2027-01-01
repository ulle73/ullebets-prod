"""Collect the odds of bet365, Pinnacle, Betfair and unibet.com as a reference for the Swedish Unibet prices.

Pinnacle, Betfair and bet365 are paired with our own fixtures on league, kickoff and both names, so none of them waits for OddsPapi, whose
free plan reaches only a few matches a day.

Eight kinds of calls, each inside the free plan of its source:
  goals    Pinnacle's goals and corners for every coming match in one call
  list     Betfair's coming matches in a league, with ids, prices and money, when a match within 36 hours has no id yet
  exchange Betfair's 1X2 and 2.5 goals with the money behind them, up to twelve matches in one call: once 18 to 36 hours before kickoff,
           once more 10 to 150 minutes before, and together with before
  links    OddsPapi's list of matches per league, with SofaScore's and Pinnacle's match ids
  numbers  bet365's list of matches in a league, when a match within 36 hours has no number yet, at most every eighth hour
  before   one reading per match 18 to 36 hours before kickoff: shots, shots on target and corners from bet365 itself, and as many of the same
           matches as OddsPapi's plan allows: bet365, Pinnacle and unibet.com. A match that bet365 had no number or shots for by then is
           still read from bet365 until 150 minutes before kickoff
  late     bet365 once more, 10 to 150 minutes before kickoff, for every match: those with a bet on shots first, then those with an earlier
           reading, then the rest, so that the last prices are not known only where there was a bet. No source keeps a closing price for them
  after    opening and closing prices of a played match that has a bet

Which matches are read first when the calls do not reach all: the order of sha256(match_key). It knows nothing of teams, odds, bets or results.
A bet365 answer without any shot line is kept raw only, and the match is asked for again after eight hours: a reading of corners alone would
otherwise use up the one decision the match gets. The last LATE_CALLS of the day are kept for late.
The same goes for Betfair: a reading beside bet365 is skipped before a late one is, since Pinnacle has the goals of every match.

One account per source is used, the first that has a subscription. When it is used up the source rests until its quota is renewed.
bet365 is the exception, by the owner's decision on 28 December 2026: every account with BetsAPI is used, one after the other, each inside its own
limits a day and an hour.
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
    ADAPTIVE_CORNER_TIPS,
    ASIAN_CORNER_TIPS,
    CORNER_LINE_TIPS,
    FRESH_CORNER_TIPS,
    TEAM_CORNER_TIPS,
    TEAM_SHOT_TIPS,
    DAILY_TIPS,
    TEAM_TARGET_TIPS,
    BEST_PRICE_TIPS, BET365_TIPS, CONDITIONS_TIPS, COUNT_TIPS, DISAGREEMENT_TIPS, FIXTURES_CANONICAL, GOAL_TIPS, LOCK_TIPS, OTHER_BOOK_LINKS, OTHER_BOOK_PRICES, OTHER_BOOK_TIPS, RAW_OTHER_BOOKS,
)

ODDSPAPI, PINNACLE, BET365, BETFAIR = "oddspapi", "pinnacle", "bet365", "betfair"
BET365DATA = "bet365data"  # another provider of bet365, read by bet365_builder.py only
GOALS_ONLY = (PINNACLE, BETFAIR)  # a reading of these alone is no reason to make a decision about shots
HOSTS = {ODDSPAPI: "odds-api1.p.rapidapi.com", PINNACLE: "pinnacle-betting-odds.p.rapidapi.com", BET365: "betsapi2.p.rapidapi.com",
         BETFAIR: "betfair-exchange.p.rapidapi.com", BET365DATA: "bet365data.p.rapidapi.com"}
REFUSED = "refused"  # kind of the row that remembers an account without a subscription
RESERVE = {ODDSPAPI: 10, PINNACLE: 20, BET365: 2, BETFAIR: 20, BET365DATA: 10}  # calls that are always left
HOURLY = {BET365: 9}  # BetsAPI takes ten calls an hour, counted as hour_load does. One is left as a margin
BURST = {BETFAIR: 2, BET365DATA: 3}  # may use this many times its even share in a day: matches come at weekends, a month needs less than the plan gives
# League key -> SofaScore's id, which OddsPapi shares, and Pinnacle's league and corner league.
LEAGUES = {
    "premier-league": (17, 1980, 5487), "la-liga": (8, 2196, 5490), "serie-a": (23, 2436, 5488), "bundesliga": (35, 1842, 5874),
    "ligue-1": (34, 2036, 6267), "brasileirao-serie-a": (325, 1834, 6310), "a-league-men": (136, 1766, 6782),
    "championship": (18, 1977, 5938), "eredivisie": (37, 1928, 6312),
}
# Betfair's competitions. The last two had no markets on 26 December 2026, so their numbers have not been seen to work yet.
COMPETITIONS = {"premier-league": 10932509, "championship": 7129730, "la-liga": 117, "serie-a": 81, "bundesliga": 59, "ligue-1": 55, "a-league-men": 12117172,
                "eredivisie": 9404054, "brasileirao-serie-a": 13}
# bet365's leagues at BetsAPI, read from its own lists on 26 December 2026. Brazil had no matches then, so its number is unknown.
BET365_LEAGUES = {"premier-league": 10041282, "championship": 10041101, "la-liga": 10083364, "serie-a": 10041315, "bundesliga": 10041095, "ligue-1": 10041100,
                  "a-league-men": 10040882, "eredivisie": 10041391}
LATE_CALLS = {BET365: 6, BETFAIR: 9}  # calls a day that readings which can be done without leave for the last hours before kickoff
EXCHANGE = "/api/betfair/v1"
MARKETS = 24  # ids in one call, two for each match. The provider takes 25
BEFORE = timedelta(hours=18), timedelta(hours=36)
LATE = timedelta(minutes=10), timedelta(minutes=150)
SAME_DAY = timedelta(hours=12)  # a late reading without a bet leaves calls for the matches with a bet that start this soon
AFTER = timedelta(hours=3), timedelta(days=14)
LINK_AHEAD, LINK_AGAIN = timedelta(days=4), timedelta(days=2)
NUMBERS_AGAIN = SHOTS_AGAIN = timedelta(hours=8)
GOALS_AGAIN = timedelta(minutes=110)  # Pinnacle's prices are at least this old before they are asked for again, unless a match starts within LATE
KEEP = timedelta(hours=5)  # a Betfair price this new is used again beside bet365: a decision takes prices up to six hours old
URGENT = timedelta(hours=22)  # Betfair waits until a match is this close, so that a whole round fits in one call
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


def quota(headers: dict) -> tuple[int | None, int | None]:
    """Calls left and seconds until they are renewed. BetsAPI has a limit a day and names it differently from the others."""
    for name in ("requests", "rate-limitation"):
        try:
            return int(headers[f"x-ratelimit-{name}-remaining"]), int(headers[f"x-ratelimit-{name}-reset"])
        except (KeyError, TypeError, ValueError):
            continue
    return None, None


def hour_load(calls: list[datetime], now: datetime) -> float:
    """Calls this clock hour, plus those of the hour before in proportion to how much of it is still within sixty minutes.

    Read from two refusals on 26 December 2026: ten calls at 11:15 to 11:20 stopped the eleventh, and only five more were taken at 12:27.
    """
    hour = now.replace(minute=0, second=0, microsecond=0)
    before = sum(hour - timedelta(hours=1) <= c < hour for c in calls)
    return sum(c >= hour for c in calls) + before * (1 - (now - hour) / timedelta(hours=1))


def allowance(headers: dict, reserve: int, spent_today: int, burst: int = 1) -> int:
    """Calls that may still be made today when what is left is spread evenly over the days until the quota is renewed."""
    left, seconds = quota(headers)
    if left is None:
        return 0
    free, days = left - reserve, max(1, ceil(seconds / 86400))
    return max(0, min(free, burst * ceil((free + spent_today) / days) - spent_today))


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
    hour: float = 0
    problem: str | None = None
    raw: list = field(default_factory=list)
    account: str | None = None  # which account a stored answer came from, see account_id

    def get(self, path: str, kind: str, **query) -> tuple[Any, datetime] | None:
        if self.problem or self.budget is not None and self.budget <= 0 or self.hour >= HOURLY.get(self.name, 1000):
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
        self.calls, self.spent, self.hour = self.calls + 1, self.spent + 1, self.hour + 1
        at = self.clock()
        self.budget = allowance(answer.headers, RESERVE[self.name], self.spent, BURST.get(self.name, 1))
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
                             **({"account": self.account} if self.account else {}),
                             quota={k: v for k, v in answer.headers.items() if k.startswith(("x-ratelimit-requests", "x-ratelimit-rate-limitation"))}))
        return data, at


def account_id(key: str) -> str:
    """Tells accounts apart in the database without storing the key."""
    return sha256(key.encode()).hexdigest()[:8]


@dataclass
class Accounts:
    """Several accounts at one provider, used like one Source. The next one is asked when an account is used up, resting for the hour or refused."""
    name: str
    each: list[Source]
    clock: Callable[[], datetime]
    problem: str | None = None
    refused: list = field(default_factory=list)
    new_first: bool = False  # an account that has not told what it has left is asked before the others, not after them

    def _open(self) -> list[Source]:
        return [s for s in self.each if not s.problem and (s.budget is None or s.budget > 0)]

    @property
    def budget(self) -> int | None:
        """Calls left today over all accounts. None while an account has not told."""
        left = [s.budget for s in self._open()]
        return None if None in left else sum(left)

    @property
    def calls(self) -> int:
        return sum(s.calls for s in self.each)

    @property
    def raw(self) -> list[dict]:
        return [r for s in self.each for r in s.raw] + self.refused

    def get(self, path: str, kind: str, **query) -> tuple[Any, datetime] | None:
        if self.problem:
            return None
        for source in sorted(self._open(), key=lambda s: (s.budget is None) != self.new_first):  # those known to have calls left come first
            if source.hour >= HOURLY.get(self.name, 1000):
                continue
            found = source.get(path, kind, **query)
            if found:
                return found
            if source.problem == "no subscription":
                at = self.clock()
                self.refused.append(dict(raw_key=f"{self.name}|{REFUSED}|{source.account}|{at.date()}", source=self.name, kind=REFUSED, query={}, fetched_at=at, account=source.account, quota={}))
            elif source.problem != "status 429":  # the provider is at fault, not the account
                self.problem = source.problem
                return None
        if not self._open():
            self.problem = "no account left"
        return None


def open_accounts(db, name: str, keys: list[str], now: datetime, **options) -> Accounts:
    """One Source per key. An account that was refused is left alone for a day. Answers stored before accounts were noted came from the first key."""
    since = {"source": name, "fetched_at": {"$gte": now - timedelta(days=1)}}
    refused = {r.get("account") for r in db[RAW_OTHER_BOOKS].find({**since, "kind": REFUSED}, {"account": 1})}
    keys = list(dict.fromkeys(keys))
    each = [open_source(db, name, [key], now, account=account_id(key), only={"account": {"$in": [account_id(key), *([None] if i == 0 else [])]}}, **options)
            for i, key in enumerate(keys) if account_id(key) not in refused]
    return Accounts(name, each, options.get("clock") or (lambda: datetime.now(UTC)))


def open_source(db, name: str, keys: list[str], now: datetime, only: dict | None = None, **options) -> Source:
    """Remembers what was spent the last day and what the provider last said was left."""
    recent = list(db[RAW_OTHER_BOOKS].find({"source": name, "kind": {"$ne": REFUSED}, "fetched_at": {"$gte": now - timedelta(days=1)}, **(only or {})}, {"quota": 1, "fetched_at": 1}))
    source = Source(name, keys, spent=len(recent), hour=hour_load([r["fetched_at"] for r in recent], now), **options)
    if recent:
        last = max(recent, key=lambda r: (r["fetched_at"], -(quota(r["quota"])[0] or 0)))
        seconds = quota(last["quota"])[1]
        if seconds is None or last["fetched_at"] + timedelta(seconds=seconds) > now:  # otherwise renewed since, and the next answer tells
            source.budget = allowance(last["quota"], RESERVE[name], len(recent), BURST.get(name, 1))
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
    known = {r["match_key"] for r in db[OTHER_BOOK_LINKS].find({"match_key": {"$in": list(coming)}}, {"match_key": 1, "fixture_id": 1}) if r.get("fixture_id")} if coming else set()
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


def pair(events: dict, links: list[dict], names: dict) -> dict:
    """match_key -> event id. events: id -> home, away, start. Paired only when exactly one event fits, and that event fits no other match."""
    fits = {}
    for link in links:
        f = names[link["match_key"]]
        fits[link["match_key"]] = [number for number, e in events.items() if abs(e["start"] - link["start_time"]) <= timedelta(minutes=15)
                                   and same_team(e["home"], f.get("home_team_name") or "") and same_team(e["away"], f.get("away_team_name") or "")]
    taken = [number for found in fits.values() for number in found]
    return {key: found[0] for key, found in fits.items() if len(found) == 1 and taken.count(found[0]) == 1}


def _goals(db, source: Source, links: list[dict], names: dict, now: datetime, also: tuple[int, ...] = ()) -> tuple[list[dict], dict]:
    """Price rows, and the Pinnacle id of every match that was found. also: more leagues for the same call, see corner_leagues.py."""
    if not any(r["start_time"] - now <= LATE[1] for r in links) and list(db[RAW_OTHER_BOOKS].find({"source": PINNACLE, "fetched_at": {"$gt": now - GOALS_AGAIN}}, {"_id": 1})):
        return [], {}
    leagues = sorted({x for r in links for x in LEAGUES[r["league_key"]][1:]} | set(also))
    found = source.get("/kit/v1/markets", "goals", sport_id=1, league_ids=",".join(map(str, leagues)), is_have_odds="true", event_type="prematch") if leagues else None
    if not found:
        return [], {}
    data, at = found
    events, ids = {}, {}
    for e in data.get("events") or []:
        if e.get("parent_id") is None:
            events.setdefault(e["league_id"], {})[e["event_id"]] = dict(home=e["home"], away=e["away"], start=datetime.fromisoformat(e["starts"].replace("Z", "")).replace(tzinfo=UTC))
    for league, (_, number, _) in LEAGUES.items():
        mine, there = [r for r in links if r["league_key"] == league], events.get(number, {})
        ids |= pair(there, mine, names) | {r["match_key"]: r["pinnacle_id"] for r in mine if r.get("pinnacle_id") in there}  # an id we already have is safer
    books, start = from_pinnacle(data), {r["match_key"]: r["start_time"] for r in links}
    return [row for key, event in ids.items() if event in books and start[key] > at
            for row in price_rows(key, {"pinnacle": books[event]}, "now", at, PINNACLE)], ids


def _spare(source: Source) -> bool:
    return source.budget is None or source.budget > LATE_CALLS[source.name]


def _numbers(db, source: Source, links: list[dict], names: dict, now: datetime) -> dict:
    """match_key -> bet365's number, asked for one league at a time."""
    asked = {(r.get("query") or {}).get("league_id") for r in db[RAW_OTHER_BOOKS].find(
        {"source": BET365, "kind": "links", "fetched_at": {"$gte": now - NUMBERS_AGAIN}}, {"query": 1})}
    ids = {}
    for league, number in BET365_LEAGUES.items():
        missing = [r for r in links if r["league_key"] == league and not r.get("bet365_id")]
        if number in asked or not any(r["start_time"] <= now + BEFORE[1] for r in missing) or not _spare(source):
            continue
        found = source.get("/v1/bet365/upcoming", "links", sport_id=1, league_id=number)
        events = {e["id"]: dict(home=e["home"]["name"], away=e["away"]["name"], start=datetime.fromtimestamp(int(e["time"]), UTC))
                  for e in (found[0].get("results") or [] if found else []) if e["league"]["id"] == str(number)}
        ids |= pair(events, missing, names)
    return ids


def _before(db, papi: Source, bet365: Source | Accounts, links: list[dict], now: datetime) -> list[dict]:
    order = lambda r: sha256(r["match_key"].encode()).hexdigest()
    due = sorted((r for r in links if LATE[1] < r["start_time"] - now <= BEFORE[1]), key=order)
    read = {r["match_key"] for r in db[OTHER_BOOK_PRICES].find({"match_key": {"$in": [r["match_key"] for r in due]}, "source": {"$in": [ODDSPAPI, BET365]}, "moment": "now"},
                                                              {"match_key": 1})} if due else set()
    due, rows = [r for r in due if r["match_key"] not in read], []
    for link in due:
        if not link.get("fixture_id") or link["start_time"] - now <= BEFORE[0]:
            continue
        found = papi.get("/fixtures/odds", "before", fixtureId=link["fixture_id"], bookmakers="bet365,pinnacle,unibet")
        if not found:
            break
        data, at = found[0][0] if isinstance(found[0], list) and found[0] else found[0], found[1]
        if not data or at >= link["start_time"]:
            continue
        rows += price_rows(link["match_key"], from_oddspapi(data, "now"), "now", at, ODDSPAPI)
        number = ((data.get("bookmakers") or {}).get("bet365") or {}).get("bookmakerFixtureId")
        if number and not link.get("bet365_id"):
            link["bet365_id"] = str(number)
    # A match gets one decision, so what OddsPapi was just read for goes first. Then those never asked for, then those that had no shots.
    first, asked = {r["match_key"] for r in rows}, {}
    for r in db[RAW_OTHER_BOOKS].find({"source": BET365, "kind": "before", "fetched_at": {"$gte": now - BEFORE[1]}}, {"query": 1, "fetched_at": 1}) if due else ():
        asked[r["query"]["FI"]] = max(r["fetched_at"], asked.get(r["query"]["FI"], r["fetched_at"]))
    for link in sorted((r for r in due if r.get("bet365_id")), key=lambda r: (r["match_key"] not in first, r["bet365_id"] in asked, order(r))):
        number = link["bet365_id"]
        if number in asked and asked[number] > now - SHOTS_AGAIN or not _spare(bet365):
            continue
        found = bet365.get("/v3/bet365/prematch", "before", FI=number)
        book = from_bet365(found[0], found[1].timestamp()) if found else None
        if book and {"shotsOnGoal", "totalShots"} & set(book["ladders"]) and found[1] < link["start_time"]:
            rows += price_rows(link["match_key"], {"bet365": book}, "now", found[1], BET365, number)
    return rows


def _late(db, bet365: Source | Accounts, links: list[dict], now: datetime) -> list[dict]:
    soon = {r["match_key"]: r for r in links if r.get("bet365_id") and LATE[0] <= r["start_time"] - now <= SAME_DAY}
    if not soon:
        return []
    where = {"match_key": {"$in": sorted(soon)}}
    read = {(r["match_key"], r["moment"]) for r in db[OTHER_BOOK_PRICES].find({**where, "book": BET365, "moment": {"$in": ["now", "late"]}}, {"match_key": 1, "moment": 1})}
    bets = {r["match_key"] for name in (COUNT_TIPS, OTHER_BOOK_TIPS, BET365_TIPS, DISAGREEMENT_TIPS, BEST_PRICE_TIPS, CONDITIONS_TIPS)
            for r in db[name].find({**where, "bet": {"$ne": None}, "stat_key": {"$in": ["shotsOnGoal", "totalShots"]}}, {"match_key": 1})}
    bets |= {r["match_key"] for name in (LOCK_TIPS, GOAL_TIPS, ASIAN_CORNER_TIPS, CORNER_LINE_TIPS, ADAPTIVE_CORNER_TIPS, FRESH_CORNER_TIPS, TEAM_CORNER_TIPS, TEAM_SHOT_TIPS, TEAM_TARGET_TIPS, DAILY_TIPS) for r in db[name].find({**where, "bet": {"$ne": None}}, {"match_key": 1})}  # corners and goals as well
    due = [r for k, r in soon.items() if r["start_time"] - now <= LATE[1] and (k, "late") not in read]
    later, rows = sum(soon[k]["start_time"] - now > LATE[1] for k in bets), []
    for link in sorted(due, key=lambda r: (r["match_key"] not in bets, (r["match_key"], "now") not in read, sha256(r["match_key"].encode()).hexdigest())):
        if link["match_key"] not in bets and bet365.budget is not None and bet365.budget <= later:
            break
        found = bet365.get("/v3/bet365/prematch", "late", FI=link["bet365_id"])
        book = from_bet365(found[0], found[1].timestamp()) if found else None
        if book and found[1] < link["start_time"]:
            rows += price_rows(link["match_key"], {"bet365": book}, "late", found[1], BET365, link["bet365_id"])
    return rows


def pair_betfair(found: dict, links: list[dict], names: dict) -> list[dict]:
    """found: market type -> Betfair's events. Only events with every market count."""
    events = {}
    for kind, rows in found.items():
        for e in rows:
            if e.get("market"):
                home, _, away = e["name"].partition(" v ")
                events.setdefault(e["event_id"], dict(home=home, away=away, start=datetime.fromisoformat(e["start_time"].replace("Z", "+00:00")), markets={}))["markets"][kind] = e["market"]["market_id"]
    events = {number: e for number, e in events.items() if len(e["markets"]) == len(found)}
    ids = pair(events, links, names)
    return [{**r, "betfair_id": ids[r["match_key"]], "betfair_markets": sorted(events[ids[r["match_key"]]]["markets"].values())} for r in links if r["match_key"] in ids]


def _betfair_list(db, source: Source, links: list[dict], names: dict, now: datetime) -> tuple[list[dict], list[dict]]:
    """Two calls per league, when it has a match within 36 hours without Betfair's ids, at most every second day. The answer holds the prices too."""
    asked = {(r.get("query") or {}).get("competition_id") for r in db[RAW_OTHER_BOOKS].find(
        {"source": BETFAIR, "kind": "links", "fetched_at": {"$gte": now - LINK_AGAIN}}, {"query": 1})}
    paired, prices = [], []
    for league, competition in COMPETITIONS.items():
        mine = [r for r in links if r["league_key"] == league]
        if competition in asked or not any(r["start_time"] <= now + BEFORE[1] and not r.get("betfair_id") for r in mine) or source.budget is not None and source.budget < 2:
            continue
        found, at = {}, now
        for kind in ("MATCH_ODDS", "OVER_UNDER_25"):
            answer = source.get(f"{EXCHANGE}/event/upcoming", "links", sport_id=1, competition_id=competition, market_type=kind, currency="GBP", sort="start_time", page=1)
            if answer:
                found[kind], at = answer[0].get("events") or [], answer[1]
        if len(found) < 2:
            continue
        paired += (rows := pair_betfair(found, mine, names))
        books = from_betfair([{**e["market"], "event": e} for events in found.values() for e in events if e.get("market")])
        prices += [p for r in rows if r["start_time"] > at for p in price_rows(r["match_key"], {"betfair": books[r["betfair_id"]]}, "now", at, BETFAIR, r["betfair_id"])]
    return paired, prices


def _exchange(db, source: Source, links: list[dict], read_now: set, listed: set, now: datetime) -> list[dict]:
    """Betfair for every match: shortly before kickoff first, since that moment never returns, then a day before.

    read_now: matches the other books were just read for. Those with a price newer than KEEP are not read again, the calls are needed for late. listed: matches whose price came with the list in this pass.
    """
    known = {r["match_key"]: r for r in sorted(links, key=lambda r: (r["start_time"], r["match_key"])) if r.get("betfair_id")}
    near = [k for k, r in known.items() if r["start_time"] - now <= BEFORE[1]]
    seen = list(db[OTHER_BOOK_PRICES].find({"match_key": {"$in": near}, "source": BETFAIR}, {"match_key": 1, "moment": 1, "fetched_at": 1})) if near else []
    closed = {r["match_key"] for r in seen if r["moment"] == "late"}
    late = [k for k in near if LATE[0] <= known[k]["start_time"] - now <= LATE[1] and k not in closed]
    done = listed | {r["match_key"] for r in seen if r["moment"] == "now" and known[r["match_key"]]["start_time"] - r["fetched_at"] <= BEFORE[1]}
    recent = listed | {r["match_key"] for r in seen if r["moment"] == "now" and now - r["fetched_at"] <= KEEP}
    wait = [k for k in near if k not in done and known[k]["start_time"] - now > LATE[1]]
    if not any(known[k]["start_time"] - now <= URGENT for k in wait):
        wait = []
    rows = []
    for moment, keys in (("late", late), ("now", [k for k in known if k in wait or k in read_now - recent and _spare(source)])):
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
        if key in done or not links.get(key, {}).get("fixture_id"):
            continue
        found = papi.get("/fixtures/odds/clv", "after", fixtureId=links[key]["fixture_id"], bookmakers="bet365,pinnacle,unibet")
        if not found:
            break
        for moment in ("opening", "closing"):
            rows += price_rows(key, from_oddspapi(found[0], moment), moment, found[1], ODDSPAPI)
    return rows


def collect(db, keys: list[str], now: datetime, *, write: bool, transport=fetch, clock=lambda: datetime.now(UTC), also: tuple[int, ...] = ()) -> tuple[dict, list[dict]]:
    """One pass. Without write nothing is stored, but the calls are made and count against the quota."""
    papi, pinnacle, bet365, betfair = sources = tuple((open_accounts if name == BET365 else open_source)(db, name, keys, now, transport=transport, clock=clock)
                                                            for name in (ODDSPAPI, PINNACLE, BET365, BETFAIR))
    coming = {f["match_key"]: f for f in db[FIXTURES_CANONICAL].find({"start_time": {"$gt": now, "$lte": now + timedelta(days=8)}, "league_key": {"$in": list(LEAGUES)}},
                                                                     {"match_key": 1, "start_time": 1, "league_key": 1, "status_type": 1, "home_team_name": 1, "away_team_name": 1})
              if f.get("status_type") not in NOT_PLAYED}
    stored = {r["match_key"]: {k: v for k, v in r.items() if k != "_id"} for r in db[OTHER_BOOK_LINKS].find({"match_key": {"$in": list(coming)}})} if coming else {}
    listed = {r["match_key"]: r for r in _links(db, papi, coming, now) if r["match_key"] in coming}
    # Our own fixtures decide which matches there are and when they start. The sources only add their ids.
    links = {k: {**stored.get(k, {}), **listed.get(k, {}), "match_key": k, "league_key": f["league_key"], "start_time": f["start_time"]} for k, f in coming.items()}
    # What cannot be read again comes first: a closing price can be read for two weeks, a price before kickoff only once.
    rows, ids = _goals(db, pinnacle, list(links.values()), coming, now, also)
    for key, number in ids.items():
        links[key]["pinnacle_id"] = number
    rows += _late(db, bet365, list(links.values()), now)
    for key, number in _numbers(db, bet365, list(links.values()), coming, now).items():
        links[key]["bet365_id"] = number
    rows += _before(db, papi, bet365, list(links.values()), now)
    paired, prices = _betfair_list(db, betfair, list(links.values()), coming, now)
    links |= {r["match_key"]: r for r in paired}
    rows += prices + _exchange(db, betfair, list(links.values()), {r["match_key"] for r in rows if r["moment"] == "now" and r["source"] not in GOALS_ONLY}, {r["match_key"] for r in prices}, now)
    rows += _after(db, papi, now)
    fresh = [r for k, r in links.items() if r != stored.get(k) and (k in stored or len(r) > 3)]
    if write:
        raw = [r for s in sources for r in s.raw]
        for name, part, key, insert in ((RAW_OTHER_BOOKS, raw, "raw_key", True), (OTHER_BOOK_LINKS, fresh, "match_key", False), (OTHER_BOOK_PRICES, rows, "price_key", True)):
            if part:
                upsert_rows(db[name], part, key_fields=(key,), insert_only=insert)
    report = dict(matches=len(coming), new_links=len(fresh), prices=len(rows), write=write,
                  on={name: sum(bool(r.get(field)) for r in links.values()) for name, field in ((ODDSPAPI, "fixture_id"), (PINNACLE, "pinnacle_id"), (BETFAIR, "betfair_id"), (BET365, "bet365_id"))},
                  read={b: len({r["match_key"] for r in rows if r["book"] == b}) for b in (*GOALS_ONLY, BET365)},
                  moments={m: len({r["match_key"] for r in rows if r["moment"] == m}) for m in ("now", "late", "opening", "closing")},
                  sources={s.name: dict(calls=s.calls, left_today=s.budget, problem=s.problem) for s in sources})
    return report, rows
