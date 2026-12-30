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
  first    added later on 30 December 2026, before any bet had been placed on such an answer: a move can only be followed in a match bet365 has answered
           for once, and of 55 matches one to four days ahead it had for six. So every watched match gets a first answer from FIRST until the ordinary
           reading, and another after AGAIN while one of the three statistics had no lines. The soonest match goes first, never by odds. After the moves,
           at most FIRST_RUN a run and FIRST_CALLS a day with the lists that give bet365's numbers, and the same KEEP
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from urllib.error import URLError

from ullebets_v2.ev_model.average_model import goals_from_payload
from ullebets_v2.ev_model.standing_line_model import moved, read as lines_in
from ullebets_v2.odds.bet365_opening import LISTED, READ as OPENING, left, order
from ullebets_v2.odds.book_comparison import STATS, utc
from ullebets_v2.odds.fetch import fetch_list_view_payload
from ullebets_v2.odds.other_books import BEFORE, BET365, BET365_LEAGUES, LATE, NOT_PLAYED, REFUSED, fetch, open_accounts, pair
from ullebets_v2.storage.bulk import upsert_rows
from ullebets_v2.storage.collections import FIXTURES_CANONICAL, GOAL_WATCH, OTHER_BOOK_LINKS, RAW_OTHER_BOOKS

READ = "goals_moved"
AHEAD, NEAR = timedelta(days=5), LATE[1]
BACK = timedelta(days=9)     # the first answers from bet365 are from eight days before kickoff
BESIDE = timedelta(minutes=15)  # one run: the list and bet365 are not read in the same second
MOVED = .02
A_RUN, CALLS, KEEP = 8, 40, 80
FIRST_READ, FIRST_LISTED = "first_answer", "first_links"
FIRST, AGAIN = timedelta(hours=72), timedelta(hours=12)
FIRST_RUN, FIRST_CALLS = 8, 30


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


def stats_in(payload: dict) -> list[str]:
    """The statistics that have lines the model for lines that stand still can use."""
    return sorted((lines_in(payload) or {}).get("ladders") or ())


def unanswered(matches: dict, watched: set[str], answered: dict[str, datetime], complete: set[str], now: datetime) -> list[str]:
    """The matches that need a first answer: those never asked for first, then the soonest. complete: had lines on all three statistics."""
    mine = [k for k in watched if BEFORE[1] < matches[k]["start_time"] - now <= FIRST and k not in complete and (k not in answered or now - answered[k] >= AGAIN)]
    return sorted(mine, key=lambda k: (k in answered, matches[k]["start_time"], order(k)))


def follow(db, keys: list[str], now: datetime, urls: dict[str, str], *, transport=fetch, unibet=None, clock=lambda: datetime.now(UTC)) -> dict:
    """Read and store. Everything read is stored, so it has no dry run."""
    rows, matches, failed = watch(db, now, urls, transport=unibet)
    report = dict(watched=len(rows), failed_lists=failed, moved=0, calls=0, read=0, waiting=0, first=0, first_complete=0, problem=None)
    if not rows:
        return report
    there = {"match_key": {"$in": sorted(r["match_key"] for r in rows)}}
    earlier = list(db[GOAL_WATCH].find({**there, "at": {"$gte": now - BACK}}, {"_id": 0}))
    upsert_rows(db[GOAL_WATCH], rows, key_fields=("goal_key",), insert_only=True)
    numbers = {r["match_key"]: r["bet365_id"] for r in db[OTHER_BOOK_LINKS].find(there, {"match_key": 1, "bet365_id": 1}) if r.get("bet365_id")}
    match_of, answered, complete, listed, today, firsts = {number: key for key, number in numbers.items()}, {}, set(), set(), 0, 0
    for r in db[RAW_OTHER_BOOKS].find({"source": BET365, "kind": {"$ne": REFUSED}, "fetched_at": {"$gte": now - BACK}}, {"query": 1, "fetched_at": 1, "kind": 1, "ladders": 1}):
        at, query = utc(r["fetched_at"]), r.get("query") or {}
        key, day = match_of.get(query.get("FI")), at >= now - timedelta(days=1)
        today += r["kind"] == READ and day
        firsts += r["kind"] in (FIRST_READ, FIRST_LISTED) and day
        if r["kind"] in (FIRST_LISTED, LISTED) and at >= now - AGAIN:
            listed.add(query.get("league_id"))
        if key:
            answered[key] = max(at, answered.get(key, at))
            if r["kind"] not in (READ, FIRST_READ, OPENING) or set(STATS) <= set(r.get("ladders") or ()):  # the others are from the ordinary reading and later
                complete.add(key)
    wanted = [key for key, _ in due(rows, earlier, answered) if matches[key]["start_time"] - now > NEAR]
    waiting = unanswered(matches, {r["match_key"] for r in rows}, answered, complete, now)
    report |= dict(moved=len(wanted), waiting=len(waiting))
    wanted = wanted[:max(0, min(A_RUN, CALLS - today))]
    if not wanted and (not waiting or firsts >= FIRST_CALLS):
        return report
    accounts = open_accounts(db, BET365, keys, now, transport=transport, clock=clock)
    subscribed = {r.get("account") for r in db[RAW_OTHER_BOOKS].find({"source": BET365, "kind": {"$ne": REFUSED}, "fetched_at": {"$gte": now - timedelta(days=7)}}, {"account": 1})
                  } if any(s.budget is None for s in accounts.each) else set()
    ladders: dict = {}
    for key in wanted:
        found = accounts.get("/v3/bet365/prematch", READ, FI=numbers[key]) if left(accounts, subscribed) > KEEP else None
        if not found:
            break
        report["read"] += 1
        ladders[numbers[key]] = stats_in(found[0])
    until, links = accounts.calls + min(FIRST_RUN, FIRST_CALLS - firsts), []
    may = lambda: accounts.calls < until and left(accounts, subscribed) > KEEP  # noqa: E731
    for league in sorted({matches[k]["league_key"] for k in waiting if k not in numbers}):
        if BET365_LEAGUES[league] in listed or not may():
            continue
        found = accounts.get("/v1/bet365/upcoming", FIRST_LISTED, sport_id=1, league_id=BET365_LEAGUES[league])
        events = {e["id"]: dict(home=e["home"]["name"], away=e["away"]["name"], start=datetime.fromtimestamp(int(e["time"]), UTC))
                  for e in (found[0].get("results") or [] if found else []) if e["league"]["id"] == str(BET365_LEAGUES[league])}
        fresh = pair(events, [m for k, m in matches.items() if m["league_key"] == league and k not in numbers], matches)
        links += [dict(match_key=k, league_key=league, start_time=matches[k]["start_time"], bet365_id=number) for k, number in fresh.items()]
        numbers |= fresh
    for key in (k for k in waiting if k in numbers and k not in wanted):
        found = accounts.get("/v3/bet365/prematch", FIRST_READ, FI=numbers[key]) if may() else None
        if not found:
            break
        ladders[numbers[key]] = stats_in(found[0])
        report["first"] += 1
        report["first_complete"] += set(STATS) <= set(ladders[numbers[key]])
    raw = [{**r, "ladders": ladders.get(r["query"]["FI"], [])} if r["kind"] in (READ, FIRST_READ) else r for r in accounts.raw]
    for name, part, key, insert in ((RAW_OTHER_BOOKS, raw, "raw_key", True), (OTHER_BOOK_LINKS, links, "match_key", False)):
        if part:
            upsert_rows(db[name], part, key_fields=(key,), insert_only=insert)
    return {**report, "calls": accounts.calls, "problem": accounts.problem}
