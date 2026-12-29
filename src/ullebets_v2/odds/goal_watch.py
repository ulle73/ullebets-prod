"""Read bet365 again when the goal odds have moved, instead of only at fixed times. No bets are decided here.

Written on 30 December 2026, before the first reading. The ordinary readings of bet365 come the day before and a few hours before kickoff, so most moves
of the goal odds were never followed by a look at its lines. Unibet's list of a league has 1X2 and goals for every coming match in one open call.
  watched  Unibet's goal odds for the matches within AHEAD, at every run of the job for other bookmakers. Expected goals are stored, also when nothing moved
  moved    the expected shots, shots on target or corners of a team or of both should have moved MOVED or more, as ev_model/standing_line_model.py
           counts it, since Unibet's goal odds at the time of the last answer from bet365. The same two percent as in test 383
  read     those that moved most first, at most A_RUN a run and CALLS a day, and only while more than KEEP calls are left over all accounts.
           The ordinary readings go first, the search for opening odds after. Not the last hours before kickoff: they belong to odds/bet365_track.py
  stored   as a raw answer with a kind of its own. No price row is written, so the other models, the grading and the lag report cannot read it.
           The model for lines that stand still looks at every raw answer. Its rule is the same, it only gets more to look at
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from urllib.error import URLError

from ullebets_v2.ev_model.average_model import goals_from_payload
from ullebets_v2.ev_model.standing_line_model import moved
from ullebets_v2.odds.bet365_opening import left
from ullebets_v2.odds.book_comparison import STATS, utc
from ullebets_v2.odds.fetch import fetch_list_view_payload
from ullebets_v2.odds.other_books import BET365, BET365_LEAGUES, LATE, NOT_PLAYED, REFUSED, fetch, open_accounts, pair
from ullebets_v2.storage.bulk import upsert_rows
from ullebets_v2.storage.collections import FIXTURES_CANONICAL, GOAL_WATCH, OTHER_BOOK_LINKS, RAW_OTHER_BOOKS

READ = "goals_moved"
AHEAD, NEAR = timedelta(days=5), LATE[1]
BACK = timedelta(days=9)     # the first answers from bet365 are from eight days before kickoff
BESIDE = timedelta(minutes=15)  # one run: the list and bet365 are not read in the same second
MOVED = .02
A_RUN, CALLS, KEEP = 8, 40, 80


def watch(db, now: datetime, urls: dict[str, str], *, transport=None) -> tuple[list[dict], dict, int]:
    """The rows of this moment, the matches by key, and how many lists could not be read. urls: league -> its list at Unibet."""
    matches = {f["match_key"]: {**f, "start_time": utc(f["start_time"])} for f in db[FIXTURES_CANONICAL].find(
        {"start_time": {"$gt": now, "$lte": now + AHEAD}, "league_key": {"$in": list(BET365_LEAGUES)}},
        {"_id": 0, "match_key": 1, "start_time": 1, "league_key": 1, "status_type": 1, "home_team_name": 1, "away_team_name": 1}) if f.get("status_type") not in NOT_PLAYED}
    rows, failed = [], 0
    for league in sorted({m["league_key"] for m in matches.values()} & set(urls)):
        try:
            payload = fetch_list_view_payload(urls[league], transport=transport)[1]
        except (RuntimeError, URLError, TimeoutError, ValueError):
            failed += 1
            continue
        found = {str(e["event"]["id"]): e for e in (payload.get("events") if isinstance(payload, dict) else None) or [] if (e.get("event") or {}).get("homeName")}
        events = {n: dict(home=e["event"]["homeName"], away=e["event"]["awayName"], start=datetime.fromisoformat(e["event"]["start"].replace("Z", "+00:00")))
                  for n, e in found.items()}
        for key, number in pair(events, [m for m in matches.values() if m["league_key"] == league], matches).items():
            if goals := goals_from_payload(found[number].get("betOffers")):
                rows.append(dict(goal_key=f"{key}|{now.isoformat()}", match_key=key, at=now, home=goals[0], away=goals[1]))
    return rows, matches, failed


def size(before: dict, after: dict) -> float:
    """How far the count that should have moved most has moved, in logs."""
    pair_of = lambda r: (r["home"], r["away"])  # noqa: E731
    return max(abs(v) for stat in STATS for v in moved(stat, pair_of(before), pair_of(after)).values())


def due(rows: list[dict], earlier: list[dict], answered: dict[str, datetime]) -> list[tuple[str, float]]:
    """(match, move) for the matches to read, the largest move first. rows: now. earlier: what was stored. answered: match -> bet365's last answer."""
    past: dict = {}
    for r in sorted(earlier, key=lambda r: utc(r["at"])):
        past.setdefault(r["match_key"], []).append(r)
    out = []
    for now in rows:
        key = now["match_key"]
        if key not in answered or key not in past:
            continue
        before = next((r for r in reversed(past[key]) if utc(r["at"]) <= answered[key] + BESIDE), past[key][0])
        if (by := size(before, now)) >= MOVED:
            out.append((key, by))
    return sorted(out, key=lambda r: (-r[1], r[0]))


def follow(db, keys: list[str], now: datetime, urls: dict[str, str], *, transport=fetch, unibet=None, clock=lambda: datetime.now(UTC)) -> dict:
    """Read and store. Everything read is stored, so it has no dry run."""
    rows, matches, failed = watch(db, now, urls, transport=unibet)
    report = dict(watched=len(rows), failed_lists=failed, moved=0, calls=0, read=0, problem=None)
    if not rows:
        return report
    there = {"match_key": {"$in": sorted(r["match_key"] for r in rows)}}
    earlier = list(db[GOAL_WATCH].find({**there, "at": {"$gte": now - BACK}}, {"_id": 0}))
    upsert_rows(db[GOAL_WATCH], rows, key_fields=("goal_key",), insert_only=True)
    numbers = {r["match_key"]: r["bet365_id"] for r in db[OTHER_BOOK_LINKS].find(there, {"match_key": 1, "bet365_id": 1}) if r.get("bet365_id")}
    match_of, answered, today = {number: key for key, number in numbers.items()}, {}, 0
    for r in db[RAW_OTHER_BOOKS].find({"source": BET365, "kind": {"$ne": REFUSED}, "fetched_at": {"$gte": now - BACK}}, {"query": 1, "fetched_at": 1, "kind": 1}):
        at, key = utc(r["fetched_at"]), match_of.get((r.get("query") or {}).get("FI"))
        today += r["kind"] == READ and at >= now - timedelta(days=1)
        if key:
            answered[key] = max(at, answered.get(key, at))
    wanted = [key for key, _ in due(rows, earlier, answered) if matches[key]["start_time"] - now > NEAR]
    report["moved"] = len(wanted)
    if not wanted or today >= CALLS:
        return report
    accounts = open_accounts(db, BET365, keys, now, transport=transport, clock=clock)
    subscribed = {r.get("account") for r in db[RAW_OTHER_BOOKS].find({"source": BET365, "kind": {"$ne": REFUSED}, "fetched_at": {"$gte": now - timedelta(days=7)}}, {"account": 1})
                  } if any(s.budget is None for s in accounts.each) else set()
    for key in wanted[:min(A_RUN, CALLS - today)]:
        if left(accounts, subscribed) <= KEEP or not accounts.get("/v3/bet365/prematch", READ, FI=numbers[key]):
            break
        report["read"] += 1
    if accounts.raw:
        upsert_rows(db[RAW_OTHER_BOOKS], accounts.raw, key_fields=("raw_key",), insert_only=True)
    return {**report, "calls": accounts.calls, "problem": accounts.problem}
