"""When does bet365 put up shots, shots on target and corners, and how much do they move until our ordinary reading? No bets are decided here.

Written on 29 December 2026, after a look at sixteen matches: England and Australia had all three 56 to 114 hours before kickoff, Spain and Italy had
shots but no corners at 87 to 96 hours and nothing at 120, France had corners only. The ordinary reading comes 18 to 36 hours before kickoff.
  matches  one for each league and day, the first in the order of sha256(match_key), from AHEAD until the ordinary reading takes over
  when     every twelfth hour, and every eighth the last SOON while something is not out yet
  calls    at most CALLS a day and A_RUN a run, and only while more than KEEP are left over all accounts. Everything else goes first
  stored   as raw answers with a kind of their own, also when nothing was out, since that is what tells the time. No price row is written, so no model,
           bet, grading or alarm can read them. The matches' numbers at bet365 are stored with the others, which saves the ordinary reading a call
"""
from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, time, timedelta
from hashlib import sha256
import json
from math import log
from statistics import median
import zlib

from ullebets_v2.ev_model.bet365_model import market_mean
from ullebets_v2.ev_model.other_books_model import two_sided
from ullebets_v2.odds.book_comparison import STATS, utc
from ullebets_v2.odds.other_books import BEFORE, BET365, BET365_LEAGUES, NOT_PLAYED, REFUSED, Accounts, fetch, open_accounts, pair
from ullebets_v2.odds.other_books_format import from_bet365
from ullebets_v2.storage.bulk import upsert_rows
from ullebets_v2.storage.collections import FIXTURES_CANONICAL, OTHER_BOOK_LINKS, OTHER_BOOK_PRICES, RAW_OTHER_BOOKS

READ, LISTED = "opening", "opening_links"
AHEAD, SOON = timedelta(days=8), timedelta(days=5)
AGAIN, SOON_AGAIN, LIST_AGAIN = timedelta(hours=12), timedelta(hours=8), timedelta(hours=24)
CALLS, A_RUN, KEEP = 40, 8, 80
RENEWED = 20  # calls of an account that has a subscription but has not told what is left since it was renewed


def order(key: str) -> str:
    return sha256(key.encode()).hexdigest()


def left(accounts: Accounts, known: set[str]) -> int:
    """Calls left over all accounts. One that has not answered for a week may have no subscription and counts as nothing."""
    return sum(s.budget if s.budget is not None else RENEWED if s.account in known else 0 for s in accounts.each if not s.problem)


def subscribed(db, now: datetime) -> set[str]:
    """The accounts that have answered in a week."""
    return {r.get("account") for r in db[RAW_OTHER_BOOKS].find({"source": BET365, "kind": {"$ne": REFUSED}, "fetched_at": {"$gte": now - timedelta(days=7)}}, {"account": 1})}


def coming(db, now: datetime) -> tuple[dict, list[str]]:
    """The matches of the days within AHEAD, and those that are followed. Whole days, so that the choice stays the same from run to run."""
    low, high = (datetime.combine((now + part).astimezone(UTC).date(), time(), UTC) for part in (BEFORE[1], AHEAD))
    rows = {f["match_key"]: {**f, "start_time": utc(f["start_time"])} for f in db[FIXTURES_CANONICAL].find(
        {"start_time": {"$gte": low, "$lt": high + timedelta(days=1)}, "league_key": {"$in": list(BET365_LEAGUES)}},
        {"match_key": 1, "start_time": 1, "league_key": 1, "status_type": 1, "home_team_name": 1, "away_team_name": 1}) if f.get("status_type") not in NOT_PLAYED}
    first: dict = {}
    for key in sorted(rows, key=order):
        first.setdefault((rows[key]["league_key"], rows[key]["start_time"].astimezone(UTC).date()), key)
    return rows, [k for k in first.values() if BEFORE[1] < rows[k]["start_time"] - now <= AHEAD]


def wait(ahead: timedelta, ladders: dict) -> timedelta:
    return SOON_AGAIN if ahead <= SOON and any(not ladders.get(stat) for stat in STATS) else AGAIN


def follow(db, keys: list[str], now: datetime, *, transport=fetch, clock=lambda: datetime.now(UTC)) -> dict:
    """Read and store. Everything read is stored, so it has no dry run."""
    matches, mine = coming(db, now)
    if not mine:
        return dict(followed=0, calls=0, read=0, open=0, problem=None)
    numbers = {r["match_key"]: r["bet365_id"] for r in db[OTHER_BOOK_LINKS].find({"match_key": {"$in": sorted(matches)}}, {"match_key": 1, "bet365_id": 1}) if r.get("bet365_id")}
    asked, seen, today = set(), {}, 0
    for r in db[RAW_OTHER_BOOKS].find({"source": BET365, "kind": {"$in": [READ, LISTED]}, "fetched_at": {"$gte": now - LIST_AGAIN}}, {"payload": 0}):
        today += 1
        if r["kind"] == LISTED:
            asked.add(r["query"]["league_id"])
        elif r["query"]["FI"] not in seen or utc(r["fetched_at"]) > utc(seen[r["query"]["FI"]]["fetched_at"]):
            seen[r["query"]["FI"]] = r
    accounts, links, read = open_accounts(db, BET365, keys, now, transport=transport, clock=clock), [], {}
    known = subscribed(db, now) if any(s.budget is None for s in accounts.each) else set()
    may = lambda: accounts.calls < min(A_RUN, CALLS - today) and left(accounts, known) > KEEP  # noqa: E731
    for league in sorted({matches[k]["league_key"] for k in mine if k not in numbers}):
        if BET365_LEAGUES[league] in asked or not may():
            continue
        found = accounts.get("/v1/bet365/upcoming", LISTED, sport_id=1, league_id=BET365_LEAGUES[league])
        events = {e["id"]: dict(home=e["home"]["name"], away=e["away"]["name"], start=datetime.fromtimestamp(int(e["time"]), UTC))
                  for e in (found[0].get("results") or [] if found else []) if e["league"]["id"] == str(BET365_LEAGUES[league])}
        fresh = pair(events, [m for k, m in matches.items() if m["league_key"] == league and k not in numbers], matches)
        links += [dict(match_key=k, league_key=league, start_time=matches[k]["start_time"], bet365_id=number) for k, number in fresh.items()]
        numbers |= fresh
    due = [k for k in mine if k in numbers and (numbers[k] not in seen or now - utc(seen[numbers[k]]["fetched_at"]) >= wait(
        matches[k]["start_time"] - now, seen[numbers[k]].get("ladders") or {}))]
    for key in sorted(due, key=lambda k: (utc(seen[numbers[k]]["fetched_at"]) if numbers[k] in seen else datetime.min.replace(tzinfo=UTC), order(k))):
        found = accounts.get("/v3/bet365/prematch", READ, FI=numbers[key]) if may() else None
        if not found:
            break
        read[numbers[key]] = dict(match_key=key, start_time=matches[key]["start_time"], ladders=(from_bet365(found[0], found[1].timestamp()) or {}).get("ladders") or {})
    raw = [{**r, **(read.get(r["query"].get("FI"), {}) if r["kind"] == READ else {})} for r in accounts.raw]
    for name, part, key, insert in ((RAW_OTHER_BOOKS, raw, "raw_key", True), (OTHER_BOOK_LINKS, links, "match_key", False)):
        if part:
            upsert_rows(db[name], part, key_fields=(key,), insert_only=insert)
    return dict(followed=len(mine), calls=accounts.calls, read=len(read), open=sum(bool(r["ladders"]) for r in read.values()), problem=accounts.problem)


def _ladders(row: dict) -> dict:
    """The sixteen first answers were stored without them."""
    if "ladders" in row:
        return row["ladders"]
    return (from_bet365(json.loads(zlib.decompress(row["payload"])), utc(row["fetched_at"]).timestamp()) or {}).get("ladders") or {}


def moved(first: list[dict], last: list[dict], learned: dict) -> list[tuple[bool, float]]:
    """Per team and for both together: whether the line is another one, and how far the count that the odds point at has moved, as a share."""
    out = []
    for scope in ("all", "home", "away"):
        a, b = ([r for r in two_sided(rows) if r["scope"] == scope and r["line"] % 1 == .5] for rows in (first, last))
        means = [market_mean(rows, learned, scope) if rows else None for rows in (a, b)]
        if all(means):
            out.append(({r["line"] for r in a} != {r["line"] for r in b}, abs(log(means[1] / means[0]))))
    return out


def summary(db, stats: dict, now: datetime, days: int = 28) -> dict:
    """league -> statistic -> when it came out, in hours before kickoff, and how much it moved from the first price seen to the ordinary reading.

    opened   [last reading without it, first reading with it] for every match that was seen both ways
    already  the earliest reading of a match that had it from the start: it came out before that
    missing  the latest reading of a match where it has not been seen yet"""
    rows, numbers = defaultdict(list), {}
    found = list(db[RAW_OTHER_BOOKS].find({"source": BET365, "kind": READ, "fetched_at": {"$gte": now - timedelta(days=days)}}, {"payload": 0}))
    bare = {r["raw_key"] for r in found if "ladders" not in r}
    if bare:
        found = [r for r in found if r["raw_key"] not in bare] + list(db[RAW_OTHER_BOOKS].find({"raw_key": {"$in": sorted(bare)}}))
        numbers = {r["bet365_id"]: r["match_key"] for r in db[OTHER_BOOK_LINKS].find({"bet365_id": {"$in": sorted({r["query"]["FI"] for r in found})}}, {"match_key": 1, "bet365_id": 1})}
    for r in found:
        if key := r.get("match_key") or numbers.get(r["query"]["FI"]):
            rows[key].append((utc(r["fetched_at"]), _ladders(r)))
    keys = sorted(rows)
    fixtures = {f["match_key"]: f for f in db[FIXTURES_CANONICAL].find({"match_key": {"$in": keys}}, {"match_key": 1, "start_time": 1, "league_key": 1})} if keys else {}
    ordinary = defaultdict(list)
    for r in db[OTHER_BOOK_PRICES].find({"match_key": {"$in": keys}, "book": BET365, "source": BET365, "moment": "now"}, {"_id": 0}) if keys else ():
        ordinary[r["match_key"]].append((utc(r["fetched_at"]), r["ladders"]))
    out: dict = {}
    for key in (k for k in keys if k in fixtures):
        start = utc(fixtures[key]["start_time"])
        hours, seen = lambda at: round((start - at).total_seconds() / 3600), sorted(rows[key], key=lambda r: r[0])  # noqa: E731, B023
        for stat in STATS:
            cell = out.setdefault(fixtures[key]["league_key"], {}).setdefault(stat, dict(matches=0, opened=[], already=[], missing=[], moves=[]))
            cell["matches"] += 1
            i = next((i for i, (_, ladders) in enumerate(seen) if ladders.get(stat)), None)
            if i is None:
                cell["missing"].append(hours(seen[-1][0]))
                continue
            cell["opened" if i else "already"].append([hours(seen[i - 1][0]), hours(seen[i][0])] if i else hours(seen[0][0]))
            last = max((r for r in ordinary[key] if r[0] > seen[i][0] and r[1].get(stat)), key=lambda r: r[0], default=None)
            if last and stat in stats:
                cell["moves"] += moved(seen[i][1][stat], last[1][stat], stats[stat])
    for cells in out.values():
        for cell in cells.values():
            moves = cell.pop("moves")
            cell |= dict(followed_to_the_end=len(moves), new_line=round(sum(m[0] for m in moves) / len(moves), 2), count_moved=round(median(m[1] for m in moves), 3)) if moves else {}
    return out
