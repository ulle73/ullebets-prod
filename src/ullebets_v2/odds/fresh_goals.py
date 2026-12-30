"""Reads bet365 and Pinnacle from OddsPapi's own address for the coming matches of five leagues at a time, and places the bets of ev_model/fresh_goals_model.py.

One call holds one bookmaker and at most TOGETHER leagues, so a reading is two calls. The free plan has 250. Written on 30 December 2026:
  which    the leagues with most matches SOON before kickoff that have not been read for AGAIN, and only when they have ENOUGH such matches together. Chosen for the
           number of bets, by playing August to December through with 250 calls a month: about 20 bets a month from twenty leagues. What those bets were worth was seen
           then too. Every match of a league that is read is compared, up to three days ahead. Teams, odds, bets and results play no part
  calls    /account says how many are spent and costs none. What is left is spread over the days until the plan's next month, at most BURST times an even share in
           a day since matches come at weekends. Whether the plan really is renewed each month is not known: if not, the reading stops with KEPT calls left
  stored   the goals and corner lines of both as they came, not the rest of the answer, which is 14 MB. No model reads the corners
The key goes in the address, so an address is never stored or shown.
"""
from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import json
from math import ceil
import time
from typing import Callable
from urllib.parse import urlencode
import zlib

from pymongo.errors import BulkWriteError

from ullebets_v2.ev_model import fresh_goals_model as fm, goals_model as gm
from ullebets_v2.ev_model.count_bet_rules import window
from ullebets_v2.odds import goal_bets
from ullebets_v2.odds.book_comparison import utc
from ullebets_v2.odds.other_books import LEAGUES, NOT_PLAYED, Answer, fetch
from ullebets_v2.storage.collections import CORNER_MATCHES, FIXTURES_CANONICAL, FRESH_GOAL_TIPS, OTHER_BOOK_LINKS, RAW_OTHER_BOOKS
from ullebets_v2.support.corner_leagues import CORNER_LEAGUES

SOURCE, KIND, HOST = "oddspapi_own", "fresh_goals", "https://api.oddspapi.io/v4"
TOURNAMENTS = {**{key: ids[0] for key, ids in LEAGUES.items()}, **{key: x.sofascore for key, x in CORNER_LEAGUES.items()}}
SOON, AGAIN = (timedelta(hours=1), timedelta(hours=10)), timedelta(hours=3)
TOGETHER, ENOUGH, BURST, KEPT = 5, 8, 3, 10
NAMED = timedelta(hours=6)  # how far back Pinnacle's stored answers are searched for a match
WAITS = (5, 15, 30)  # seconds before the second bookmaker, and after each refusal: two calls in a row are refused with 429, which costs nothing
MATCH = ("league_key", "league_name", "home_team_key", "away_team_key", "home_team_name", "away_team_name")
# The number of an over, and the one after it is the under of the same line.
OVERS = {"106": ("goals", "all", .5), "108": ("goals", "all", 1.5), **{str(1010 + 2 * n): ("goals", "all", 2.5 + n) for n in range(7)},
         **{str(first + 4 * n): ("cornerKicks", scope, .5 + n) for first, scope, many in ((10767, "all", 20), (101412, "home", 15), (101472, "away", 15)) for n in range(many)}}


def share(account: dict, spent_today: int, now: datetime) -> int:
    """Calls that may still be made today."""
    plan = next((s for s in account.get("subscriptions") or [] if s.get("is_active") and s["subscription_id"] == account.get("current_subscription_id")), None)
    if not plan or not isinstance(plan.get("request_limit"), int):
        return 0
    left = plan["request_limit"] - plan["request_count"] - KEPT
    renewed = timedelta(days=30) - (now - datetime.fromisoformat(plan["valid_from"])) % timedelta(days=30)
    return max(0, min(left, BURST * ceil((left + spent_today) / max(1, ceil(renewed / timedelta(days=1)))) - spent_today))


def _at_pinnacle(db, matches: dict, now: datetime) -> dict:
    """match_key -> Pinnacle's number, by the names in its stored answers. The leagues followed for corners get no other number until a few hours before kickoff."""
    out: dict = {}
    if matches:
        for _, call, _ in sorted(goal_bets.calls(db, now - NAMED, now, goal_bets.GOALS), key=lambda c: c[0]):
            out |= goal_bets.events(call, matches, {})
    return out


def linked(db, now: datetime) -> dict:
    """match_key -> the match with every number it is known by, for the matches a bet can be placed on."""
    when = {"start_time": {"$gt": now + fm.LATEST, "$lte": now + fm.EARLIEST}}
    matches = {f["match_key"]: {**f, "start_time": utc(f["start_time"])} for name in (CORNER_MATCHES, FIXTURES_CANONICAL) for f in db[name].find(when)
               if f.get("league_key") in TOURNAMENTS and f.get("status_type") not in NOT_PLAYED}
    if not matches:
        return {}
    links = {r["match_key"]: r for r in db[OTHER_BOOK_LINKS].find({"match_key": {"$in": sorted(matches)}})}
    by_name = _at_pinnacle(db, {key: m for key, m in matches.items() if not links.get(key, {}).get("pinnacle_id")}, now)
    for key, m in matches.items():
        link = links.get(key, {})
        m["numbers"] = {("fixture", link.get("fixture_id")), (gm.BOOK, str(link.get("bet365_id") or m.get("bet365_id") or "")), (gm.JUDGE, str(link.get("pinnacle_id") or by_name.get(key) or ""))} - {("fixture", None), (gm.BOOK, ""), (gm.JUDGE, "")}
    return {key: m for key, m in matches.items() if m["numbers"]}


def due(matches: dict, read: dict, now: datetime) -> list[str]:
    """The leagues to read now, or none. read: match_key -> when it was read last."""
    waiting = Counter(m["league_key"] for key, m in matches.items() if SOON[0] < m["start_time"] - now <= SOON[1] and not (key in read and now - read[key] < AGAIN))
    leagues = sorted(waiting, key=lambda league: (-waiting[league], league))[:TOGETHER]
    return leagues if sum(waiting[league] for league in leagues) >= ENOUGH else []


def trimmed(answer: list[dict], book: str) -> list[dict]:
    """What is kept of one answer: every goals and corner line that can be bet on now, one row a match."""
    out = []
    for f in answer:
        at = (f.get("bookmakerOdds") or {}).get(book) or {}
        if not at.get("bookmakerIsActive") or at.get("suspended"):
            continue
        prices = []
        for number, market in (at.get("markets") or {}).items():
            if number not in OVERS or not market.get("marketActive"):
                continue
            for outcome, side in ((number, "over"), (str(int(number) + 1), "under")):
                p = (((market.get("outcomes") or {}).get(outcome) or {}).get("players") or {}).get("0") or {}
                if p.get("active") and (p.get("price") or 0) > 1:
                    prices.append([*OVERS[number], side, float(p["price"]), p.get("changedAt")])
        out.append(dict(fixture=f["fixtureId"], start=f["startTime"], number=str(at.get("bookmakerFixtureId") or ""), prices=prices))
    return out


def lines(row: dict) -> dict:
    """line -> side -> odds and when they last changed, for the goals of both teams."""
    out: dict = {}
    for stat, scope, line, side, odds, changed in row["prices"]:
        if (stat, scope) == ("goals", "all"):
            out.setdefault(line, {})[side] = dict(odds=odds, changed=datetime.fromisoformat(changed) if changed else None)
    return out


def paired(rows: dict, matches: dict) -> dict:
    """match_key -> bookmaker -> its row. rows: bookmaker -> trimmed answer. A match is found on any of its numbers, and the kickoff must agree."""
    known = {number: key for key, m in matches.items() for number in m["numbers"]}
    fixtures: dict = {}
    for book, found in rows.items():
        for r in found:
            fixtures.setdefault(r["fixture"], {})[book] = r
    out = {}
    for fixture, books in fixtures.items():
        keys = {known[n] for n in (("fixture", fixture), *((book, r["number"]) for book, r in books.items())) if n in known}
        if len(keys) == 1 and len(books) == 2:
            (key,) = keys
            if all(abs(datetime.fromisoformat(r["start"]) - matches[key]["start_time"]) <= timedelta(minutes=15) for r in books.values()):
                out[key] = books
    return out


def _get(key: str, path: str, transport: Callable[..., Answer], **query):
    answer = transport(f"{HOST}{path}?{urlencode({**query, 'apiKey': key}, safe=',')}", {"accept": "application/json", "accept-encoding": "gzip", "user-agent": "odds-reader/1.0"}, 90)
    try:
        return answer.status, json.loads(answer.body) if answer.status == 200 else None, answer.body
    except ValueError:
        return 0, None, b""


def read(db, key: str, leagues: list[str], *, transport, clock, sleep=time.sleep) -> tuple[list[dict], dict, str | None]:
    """Both bookmakers for these leagues: rows to store, bookmaker -> (when, what), and what went wrong. Pinnacle first, so that the odds to bet on are the newest."""
    stored, found = [], {}
    for book in (gm.JUDGE, gm.BOOK):
        query = dict(bookmaker=book, tournamentIds=",".join(str(TOURNAMENTS[x]) for x in leagues))
        if found:
            sleep(WAITS[0])
        status, data, body = _get(key, "/odds-by-tournaments", transport, **query)
        for seconds in WAITS[1:]:
            if status == 429:
                sleep(seconds)
                status, data, body = _get(key, "/odds-by-tournaments", transport, **query)
        at = clock()
        kept = trimmed(data, book) if isinstance(data, list) else []
        stored.append(dict(raw_key=f"{SOURCE}|{KIND}|{at.isoformat()}|{book}", source=SOURCE, kind=KIND, query=query, fetched_at=at, status=status, leagues=leagues,
                           payload=zlib.compress(json.dumps(kept).encode(), 9), bytes=len(body), sha256=sha256(body).hexdigest()))
        if not isinstance(data, list):
            return stored, {}, f"{book}: status {status}"
        found[book] = at, kept
    return stored, found, None


def place(db, matches: dict, found: dict, now: datetime) -> list[dict]:
    """The first bet on each match, and once that a match was compared without one."""
    pairs, done = paired({book: rows for book, (_, rows) in found.items()}, matches), set()
    if pairs:
        done = {r["_id"] for r in db[FRESH_GOAL_TIPS].find({"match_key": {"$in": sorted(pairs)}}, {"_id": 1})}
    out = []
    for key, books in sorted(pairs.items()):
        m, name = matches[key], f"{fm.VERSION}:{key}"
        at = found[gm.BOOK][0]
        if name in done or not fm.LATEST <= m["start_time"] - at <= fm.EARLIEST:
            continue
        options = fm.compared(lines(books[gm.BOOK]), lines(books[gm.JUDGE]), at, found[gm.JUDGE][0])
        if not options:
            continue
        bets = gm.options(options)
        name, version = (name, fm.VERSION) if bets else (f"{name}:seen", f"{fm.VERSION}_seen")
        if name in done:
            continue
        number = books[gm.JUDGE]["number"]
        out.append(dict(_id=name, version=version, match_key=key, stat_key=fm.STAT, stage=window((m["start_time"] - at).total_seconds() / 60), observed_at=at, created_at=now, match_start_time=m["start_time"],
                        bet365_id=books[gm.BOOK]["number"], pinnacle_id=int(number) if number.isdigit() else None, fixture_id=books[gm.BOOK]["fixture"], **{field: m.get(field) for field in MATCH},
                        compared=len(options), options=bets, bet=bets[0] if bets else None))
    return out


def run(db, key: str | None, now: datetime, *, write: bool, transport=fetch, clock=lambda: datetime.now(UTC), sleep=time.sleep) -> tuple[dict, list[dict]]:
    """One round: decide, read, store, place. The answers are stored before the bets."""
    recent = list(db[RAW_OTHER_BOOKS].find({"source": SOURCE, "fetched_at": {"$gte": now - timedelta(days=1)}}, {"fetched_at": 1, "matches": 1}))
    last: dict = {}
    for r in sorted(recent, key=lambda r: utc(r["fetched_at"])):
        last |= {k: utc(r["fetched_at"]) for k in r.get("matches") or []}
    matches = linked(db, now)
    leagues = due(matches, last, now)
    report = dict(matches=len(matches), leagues=leagues, calls=0, left_today=None, compared=0, bets=0, problem=None)
    if not leagues:
        return report, []
    if not key:
        return {**report, "problem": "no key"}, []
    status, account, _ = _get(key, "/account", transport)
    if not isinstance(account, dict):
        return {**report, "problem": f"account: status {status}"}, []
    report["left_today"] = share(account, len(recent), now)
    if report["left_today"] < 2:
        return report, []
    stored, found, problem = read(db, key, leagues, transport=transport, clock=clock, sleep=sleep)
    # What was asked for counts as read, so that a match the source lacks is not asked for each hour. After a failure nothing does.
    asked = [] if problem else sorted(k for k, m in matches.items() if m["league_key"] in leagues)
    report |= dict(calls=len(stored), problem=problem)
    if write:
        db[RAW_OTHER_BOOKS].insert_many([{**r, "matches": asked} for r in stored])
    rows = place(db, matches, found, clock()) if found else []
    report |= dict(compared=len(rows), bets=sum(bool(r["bet"]) for r in rows))
    if write and rows:
        try:
            db[FRESH_GOAL_TIPS].insert_many(rows, ordered=False)
        except BulkWriteError as error:  # another run may have stored the same bet first. That one stands.
            if any(e["code"] != 11000 for e in error.details["writeErrors"]):
                raise
    return report, rows
