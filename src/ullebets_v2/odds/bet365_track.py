"""bet365 read again every time Unibet has just been read, to see which of them changes its mind first. Standard library only. No bets are decided here.

Unibet is read about five hours before kickoff, when the line-ups are known, and 35 and 10 minutes before. Two readings close in time say who was
where at that moment. Several such pairs in a row say who follows whom: odds/price_lag.py. Written on 28 December 2026, before the first reading.
  matches  at most TRACKED a day, in the order of sha256(match_key), so that a match is followed all the way or not at all. The order knows nothing of
           teams, odds, bets or results
  when     within AHEAD of kickoff, Unibet read less than FRESH ago, and no answer from bet365 since then, whatever that one was asked for
  calls    only while more than KEEP are left over all accounts. The ordinary readings in other_books.py go first
  moment   stored as "track", which no model and no bet reads. The lock model looks for its second bet here, and since 29 December 2026 the grading
           takes the last odds of a bet at bet365 from it, see last_reading in scripts/forward_v2/settle_count_bets.py
"""
from __future__ import annotations

from datetime import UTC, datetime, time, timedelta
from hashlib import sha256

from ullebets_v2.odds.book_comparison import STATS, utc
from ullebets_v2.odds.other_books import BET365, BET365_LEAGUES, LATE, NOT_PLAYED, fetch, open_accounts, price_rows
from ullebets_v2.odds.other_books_format import from_bet365
from ullebets_v2.storage.bulk import upsert_rows
from ullebets_v2.storage.collections import FIXTURES_CANONICAL, LINEUP_PRICES, MARKET_SNAPSHOTS, OTHER_BOOK_LINKS, OTHER_BOOK_PRICES, RAW_OTHER_BOOKS

MOMENT = "track"
TRACKED, KEEP = 25, 60
AHEAD, FRESH = timedelta(hours=8), timedelta(minutes=45)
NEAR_KICKOFF, FURTHER = (timedelta(0), LATE[1]), (LATE[1], AHEAD)  # read by the closing watch, and by the job that follows the odds job


def chosen(fixtures: list[dict]) -> set[str]:
    """The matches that are followed: the first TRACKED of each day."""
    days: dict = {}
    for f in fixtures:
        days.setdefault(utc(f["start_time"]).astimezone(UTC).date(), []).append(f["match_key"])
    return {key for keys in days.values() for key in sorted(keys, key=lambda k: sha256(k.encode()).hexdigest())[:TRACKED]}


def due(db, now: datetime, window: tuple[timedelta, timedelta]) -> list[dict]:
    """Matches where Unibet was read just now and bet365 has not been read since."""
    low, high = (datetime.combine((now + part).astimezone(UTC).date(), time(), UTC) for part in window)
    fixtures = [f for f in db[FIXTURES_CANONICAL].find({"start_time": {"$gte": low, "$lt": high + timedelta(days=1)}, "league_key": {"$in": list(BET365_LEAGUES)}},
                                                       {"match_key": 1, "start_time": 1, "status_type": 1}) if f.get("status_type") not in NOT_PLAYED]
    mine = chosen(fixtures)
    start = {f["match_key"]: utc(f["start_time"]) for f in fixtures if f["match_key"] in mine and window[0] < utc(f["start_time"]) - now <= window[1]}
    if not start:
        return []
    where, unibet = {"match_key": {"$in": sorted(start)}, "snapshot_time": {"$gte": now - FRESH}, "period": "ALL", "stat_key": {"$in": list(STATS)}}, {}
    for table in (MARKET_SNAPSHOTS, LINEUP_PRICES):
        for r in db[table].find(where, {"match_key": 1, "snapshot_time": 1}):
            unibet[r["match_key"]] = max(utc(r["snapshot_time"]), unibet.get(r["match_key"], utc(r["snapshot_time"])))
    if not unibet:
        return []
    numbers = {r["match_key"]: r["bet365_id"] for r in db[OTHER_BOOK_LINKS].find({"match_key": {"$in": sorted(unibet)}}, {"match_key": 1, "bet365_id": 1}) if r.get("bet365_id")}
    answered: dict = {}
    for r in db[RAW_OTHER_BOOKS].find({"source": BET365, "fetched_at": {"$gte": min(unibet.values())}}, {"query": 1, "fetched_at": 1}):
        number = (r.get("query") or {}).get("FI")
        answered[number] = max(utc(r["fetched_at"]), answered.get(number, utc(r["fetched_at"])))
    return [dict(match_key=k, start_time=start[k], bet365_id=numbers[k]) for k in sorted(unibet, key=lambda k: (start[k], k))
            if k in numbers and not (numbers[k] in answered and answered[numbers[k]] >= unibet[k])]


def track(db, keys: list[str], now: datetime, window: tuple[timedelta, timedelta], *, transport=fetch, clock=lambda: datetime.now(UTC)) -> dict:
    """Read and store. Everything read is stored, so it has no dry run."""
    matches = due(db, now, window)
    if not matches:
        return dict(due=0, calls=0, read=0, problem=None)
    accounts, rows = open_accounts(db, BET365, keys, now, transport=transport, clock=clock), []
    for m in matches:
        if accounts.budget is not None and accounts.budget <= KEEP:
            break
        found = accounts.get("/v3/bet365/prematch", MOMENT, FI=m["bet365_id"])
        if not found:
            break
        book = from_bet365(found[0], found[1].timestamp())
        if book and found[1] < m["start_time"]:
            rows += price_rows(m["match_key"], {BET365: book}, MOMENT, found[1], BET365, m["bet365_id"])
    for name, part, key in ((RAW_OTHER_BOOKS, accounts.raw, "raw_key"), (OTHER_BOOK_PRICES, rows, "price_key")):
        if part:
            upsert_rows(db[name], part, key_fields=(key,), insert_only=True)
    return dict(due=len(matches), calls=accounts.calls, read=len(rows), problem=accounts.problem)
