"""Matches, corner odds and corner counts of the leagues in support/corner_leagues.py. No bets are decided here.

  matches  SofaScore's list for a country and a day, for the days up to 36 hours ahead, at most every eighth hour
  pinnacle nothing is asked: the ordinary call holds these leagues too (also), and its stored answer is read here
  bet365   the league's numbers, then each match once from 36 hours before kickoff, and once more 10 to 150 minutes before when a bet was made there.
           A league whose match had no corners rests for eight hours. At most BET365_CALLS a day, and never the last KEEP: the ordinary leagues come first
  unibet   each time one of the others has been read, so that the odds are from the same moment, and at every run the last 150 minutes when a bet was made there
  last     half an hour before kickoff the closing watch reads the bookmakers where a bet was made once more, for the last odds of the bet. bet365's
           answer is stored as "track", which no decision reads. Added on 29 December 2026, when no bet in these leagues had been graded
  lines    the leagues followed for ev_model/corner_lines_model.py and adaptive_corners_model.py alone. bet365 is asked once for a match, and only when Pinnacle had corner odds on it less
           than APART ago, since the two are compared at the same moment. The first to begin goes first, whatever the league. At most LINES_RUN calls a run and
           LINES_CALLS a day, and only while more than LINES_KEEP are left, so every other league goes first. Stored as "lines", which no other model reads
  counts   once a match with a bet has been over for some hours, asked for again every sixth hour until it is there, COUNTS matches a run
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from hashlib import sha256
import json
from typing import Any, Callable
import zlib

from ullebets_v2.enrichment.live import EnrichmentSourceConfig, extract_scores_from_event, fetch_match_statistics
from ullebets_v2.ev_model.goals_model import APART
from ullebets_v2.fixtures.live import FixtureSourceConfig, FixtureSourceUnavailableError, fetch_live_fixture_batches
from ullebets_v2.odds.bet365_opening import left as left_over, subscribed
from ullebets_v2.odds.bet365_track import KEEP as KEEP_NEAR, MOMENT
from ullebets_v2.odds.discovery import extract_event_list
from ullebets_v2.odds.fetch import fetch_list_view_payload
from ullebets_v2.odds.other_books import BEFORE, BET365, LATE, NOT_PLAYED, NUMBERS_AGAIN, PINNACLE, Accounts, price_rows
from ullebets_v2.odds.other_books_format import from_bet365, from_pinnacle, team_words
from ullebets_v2.storage.bulk import upsert_rows
from ullebets_v2.storage.collections import (
    ADAPTIVE_CORNER_TIPS, ASIAN_CORNER_TIPS, CORNER_LINE_TIPS,
    CORNER_COUNTS, CORNER_HALF_TIPS, CORNER_MATCHES, CORNER_PRICES, CORNER_SNAPSHOTS, DAILY_TIPS, DISAGREEMENT_TIPS, FRESH_CORNER_TIPS, FRESH_GOAL_TIPS, GOAL_TIPS, PINNACLE_TIPS, RAW_OTHER_BOOKS, TEAM_CORNER_TIPS,
)
from ullebets_v2.support.corner_leagues import CORNER_LEAGUES, LINES_ONLY, support_documents

STAT = "cornerKicks"
AHEAD = BEFORE[1]
MATCHES_AGAIN, COUNTS_AGAIN = timedelta(hours=8), timedelta(hours=6)
LINES_MATCHES_AGAIN = timedelta(hours=24)  # eight countries, and the source is shared with the ordinary leagues
FRESH = timedelta(minutes=60)
PLAYED = timedelta(hours=3), timedelta(days=14)
MOVED = timedelta(hours=3)  # a match that ended up this far from its kickoff was postponed, and its bets are not graded
BET365_CALLS, KEEP = 60, 30
NEAR = timedelta(minutes=30)
COUNTS = 6  # matches a run. The answer takes over ten seconds a match
# Says nothing about which team it is
COMMON = {"city", "town", "united", "rovers", "county", "athletic", "albion", "wanderers", "sporting", "vale", "saint", "madeira", "real", "stade", "royal"}
# The same team by another word, seen on 30 December 2026
SAME = {"hearts": "heart", "lavallois": "laval", "kifisias": "kifisia"}
CALLS = ("corner_links", "corner_before", "corner_late")
LINES, LINES_LINKS, LINES_READ = "lines", "lines_links", "lines_before"
LINES_RUN, LINES_CALLS, LINES_KEEP = 20, 60, 80
PAGES = 8  # of bet365's list for a day


def utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def words(team: str) -> set[str]:
    return {SAME.get(word, word) for word in team_words(team.replace("\u0131", "i"))}


def pair(events: dict, matches: list[dict]) -> dict:
    """match_key -> event id, within one league. The names differ more here ("Sporting Braga", "S.C. Braga"), so this is what is asked:
    the same kickoff, a word of its own in common for one team and any word for the other. One event for one match, else none."""
    fits = {}
    for m in matches:
        fits[m["match_key"]] = []
        for number, e in events.items():
            shared = [words(e[side]) & words(m[f"{side}_team_name"]) for side in ("home", "away")]
            if abs(e["start"] - m["start_time"]) <= timedelta(minutes=15) and all(shared) and any(w not in COMMON and len(w) > 2 for both in shared for w in both):
                fits[m["match_key"]].append(number)
    taken = [number for found in fits.values() for number in found]
    return {key: found[0] for key, found in fits.items() if len(found) == 1 and taken.count(found[0]) == 1}


def _raw(source: str, kind: str, query: dict, at: datetime, payload: Any) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode()
    digest = sha256(body).hexdigest()
    return dict(raw_key=f"{source}|{kind}|{'|'.join(str(v) for v in query.values())}|{at.isoformat()}|{digest[:16]}", source=source, kind=kind, query=query, fetched_at=at, payload=zlib.compress(body, 9), bytes=len(body),
                sha256=digest, quota={})


def coming(db, now: datetime, ahead: timedelta = AHEAD) -> list[dict]:
    rows = [{**m, "start_time": utc(m["start_time"])} for m in db[CORNER_MATCHES].find({"start_time": {"$gt": now, "$lte": now + ahead}})]
    return sorted((m for m in rows if m.get("status_type") not in NOT_PLAYED), key=lambda m: (m["start_time"], m["match_key"]))


def pinnacle_leagues(db, now: datetime) -> tuple[int, ...]:
    """What the ordinary call to Pinnacle should hold besides its own leagues."""
    return tuple(sorted({n for m in coming(db, now) for n in CORNER_LEAGUES[m["league_key"]].pinnacle}))


def _day(category: int, day: str, now: datetime, config: FixtureSourceConfig, transport) -> list[dict]:
    plan = dict(leagues=[dict(category_id=category, league_id=x.sofascore) for x in CORNER_LEAGUES.values() if x.category == category])
    (batch,) = fetch_live_fixture_batches(date=day, support_docs=plan, source_config=config, transport=transport, fetched_at=now)
    return batch["events"]


def read_matches(db, now: datetime, config: FixtureSourceConfig, transport=None) -> dict:
    days = sorted({(now + timedelta(hours=h)).date().isoformat() for h in (0, 12, 24, 36)})
    again = {x.category: LINES_MATCHES_AGAIN if x.lines_only else MATCHES_AGAIN for x in CORNER_LEAGUES.values()}
    asked = {(r["query"]["category"], r["query"]["date"]) for r in db[RAW_OTHER_BOOKS].find({"source": "sofascore", "kind": "matches", "fetched_at": {"$gte": now - max(again.values())}}, {"query": 1, "fetched_at": 1})
             if utc(r["fetched_at"]) >= now - again[r["query"]["category"]]}
    keys, seen, failed = {x.sofascore: key for key, x in CORNER_LEAGUES.items()}, 0, 0
    for category in sorted({x.category for x in CORNER_LEAGUES.values()}):
        for day in days:
            if (category, day) in asked:
                continue
            try:
                events = _day(category, day, now, config, transport)
            except FixtureSourceUnavailableError:
                failed += 1
                continue
            rows = []
            for e in events:
                key = keys[e["tournament"]["uniqueTournament"]["id"]]
                rows.append(dict(match_key=f"sofascore:{e['id']}", source_match_id=str(e["id"]), league_key=key, league_name=CORNER_LEAGUES[key].name,
                                 home_team_name=e["homeTeam"]["name"], away_team_name=e["awayTeam"]["name"], teams=[e[side].get("id") for side in ("homeTeam", "awayTeam")], start_time=datetime.fromtimestamp(e["startTimestamp"], UTC),
                                 status_type=(e.get("status") or {}).get("type"), seen_at=now))
            if rows:
                upsert_rows(db[CORNER_MATCHES], rows, key_fields=("match_key",), insert_only=False)
            upsert_rows(db[RAW_OTHER_BOOKS], [_raw("sofascore", "matches", dict(category=category, date=day), now, events)], key_fields=("raw_key",), insert_only=True)
            seen += len(rows)
    return dict(seen=seen, failed=failed)


def _corners(rows: list[dict]) -> list[dict]:
    return [{**r, "ladders": {STAT: r["ladders"][STAT]}} for r in rows if r["ladders"].get(STAT)]


def read_pinnacle(db, now: datetime) -> int:
    """From the stored answer of the ordinary call, so nothing is spent."""
    recent = list(db[RAW_OTHER_BOOKS].find({"source": PINNACLE, "kind": "goals", "fetched_at": {"$gte": now - FRESH}}, {"raw_key": 1, "fetched_at": 1}))
    matches = coming(db, now)
    if not recent or not matches:
        return 0
    newest = max(recent, key=lambda r: r["fetched_at"])
    (raw,) = db[RAW_OTHER_BOOKS].find({"raw_key": newest["raw_key"]})
    data, at, rows = json.loads(zlib.decompress(raw["payload"])), utc(raw["fetched_at"]), []
    books, by_key = from_pinnacle(data), {m["match_key"]: m for m in matches}
    for key, league in CORNER_LEAGUES.items():
        events = {e["event_id"]: dict(home=e["home"], away=e["away"], start=datetime.fromisoformat(e["starts"].replace("Z", "")).replace(tzinfo=UTC))
                  for e in data.get("events") or [] if e.get("parent_id") is None and e["league_id"] == league.pinnacle[0]}
        for match, event in pair(events, [m for m in matches if m["league_key"] == key]).items():
            if event in books and by_key[match]["start_time"] > at:
                rows += price_rows(match, {PINNACLE: books[event]}, LINES if league.lines_only else "now", at, PINNACLE)
    rows = _corners(rows)
    if rows:
        upsert_rows(db[CORNER_PRICES], rows, key_fields=("price_key",), insert_only=True)
    return len(rows)


LAST_ODDS = (DISAGREEMENT_TIPS, PINNACLE_TIPS, GOAL_TIPS, ASIAN_CORNER_TIPS, CORNER_LINE_TIPS, ADAPTIVE_CORNER_TIPS, FRESH_CORNER_TIPS, TEAM_CORNER_TIPS, DAILY_TIPS)  # their last odds are read near kickoff


def _bets(db, matches: list[dict], tables: tuple[str, ...] = (*LAST_ODDS, FRESH_GOAL_TIPS, CORNER_HALF_TIPS)) -> list[dict]:
    where = {"match_key": {"$in": [m["match_key"] for m in matches]}, "bet": {"$ne": None}}
    return [t for name in tables for t in db[name].find(where, {"match_key": 1, "bet": 1, "match_start_time": 1})] if matches else []


def with_bets(db, matches: list[dict], book: str) -> set[str]:
    return {t["match_key"] for t in _bets(db, matches, LAST_ODDS) if t["bet"]["book"] == book}


def _ask(accounts: Accounts, match: dict, moment: str, kind: str) -> list[dict] | None:
    """bet365's corners for a match. None without an answer."""
    found = accounts.get("/v3/bet365/prematch", kind, FI=match["bet365_id"])
    if not found:
        return None
    book = from_bet365(found[0], found[1].timestamp())
    return _corners(price_rows(match["match_key"], {BET365: book}, moment, found[1], BET365, match["bet365_id"])) if book and found[1] < match["start_time"] else []


def _store_bet365(db, accounts: Accounts, rows: list[dict]) -> None:
    for name, part, key in ((RAW_OTHER_BOOKS, accounts.raw, "raw_key"), (CORNER_PRICES, rows, "price_key")):
        if part:
            upsert_rows(db[name], part, key_fields=(key,), insert_only=True)


def _listed(db, accounts: Accounts, key: str, matches: list[dict], kind: str, recent: list[dict], may: Callable[[], bool]) -> None:
    """bet365's numbers for the matches of a league, stored and written on them. Asked for once in NUMBERS_AGAIN."""
    league = CORNER_LEAGUES[key]
    number, asked = league.bet365, [r["query"] for r in recent if r["kind"] == kind]
    if isinstance(number, str):  # found once in the lists of a day, and kept with the matches
        number = next((m["bet365_league"] for m in db[CORNER_MATCHES].find({"league_key": key, "bet365_league": {"$ne": None}}, {"bet365_league": 1})), None)
    listed = []
    if number:
        if may() and number not in {q.get("league_id") for q in asked}:
            found = accounts.get("/v1/bet365/upcoming", kind, sport_id=1, league_id=number)
            listed = [e for e in (found[0].get("results") or [] if found else []) if e["league"]["id"] == str(number)]
    else:
        for day in sorted({f"{m['start_time']:%Y%m%d}" for m in matches} - {q.get("day") for q in asked}):
            for page in range(1, PAGES + 1):
                found = accounts.get("/v1/bet365/upcoming", kind, sport_id=1, day=day, page=page) if may() else None
                if not found:
                    break
                listed += [e for e in found[0].get("results") or [] if e["league"]["name"].startswith(league.bet365)]
                pager = found[0].get("pager") or {}
                if page * pager.get("per_page", 50) >= pager.get("total", 0):
                    break
    events = {e["id"]: dict(home=e["home"]["name"], away=e["away"]["name"], start=datetime.fromtimestamp(int(e["time"]), UTC)) for e in listed}
    leagues, numbers = {e["id"]: int(e["league"]["id"]) for e in listed}, pair(events, matches)
    for m in matches:
        m["bet365_id"] = numbers.get(m["match_key"])
    if numbers:
        upsert_rows(db[CORNER_MATCHES], [dict(match_key=k, bet365_id=n, **({} if isinstance(league.bet365, int) else {"bet365_league": leagues[n]})) for k, n in numbers.items()], key_fields=("match_key",), insert_only=False)


def read_lines(db, now: datetime, accounts: Accounts) -> dict:
    """bet365 for the leagues in LINES_ONLY, with the calls the others leave."""
    sharp = {r["match_key"] for r in db[CORNER_PRICES].find({"book": PINNACLE, "moment": LINES, "fetched_at": {"$gte": now - APART}}, {"match_key": 1})}
    read = {r["match_key"] for r in db[CORNER_PRICES].find({"match_key": {"$in": sorted(sharp)}, "book": BET365}, {"match_key": 1})} if sharp else set()
    due = [m for m in coming(db, now) if m["match_key"] in sharp - read and m["start_time"] - now > NEAR]
    if not due:
        return dict(due=0, calls=0, read=0)
    today = list(db[RAW_OTHER_BOOKS].find({"source": BET365, "kind": {"$in": [LINES_LINKS, LINES_READ]}, "fetched_at": {"$gte": now - timedelta(days=1)}}, {"kind": 1, "query": 1, "fetched_at": 1}))
    recent, known = [r for r in today if utc(r["fetched_at"]) >= now - NUMBERS_AGAIN], subscribed(db, now) if accounts.budget is None else set()
    may = lambda: accounts.calls < min(LINES_RUN, LINES_CALLS - len(today)) and (left_over(accounts, known) if accounts.budget is None else accounts.budget) > LINES_KEEP  # noqa: E731
    for key in dict.fromkeys(m["league_key"] for m in due if not m.get("bet365_id")):
        _listed(db, accounts, key, [m for m in due if m["league_key"] == key and not m.get("bet365_id")], LINES_LINKS, recent, may)
    asked, rows = {r["query"].get("FI") for r in recent}, []
    for m in due:
        if m.get("bet365_id") and m["bet365_id"] not in asked:  # asked, and there were no corners
            found = _ask(accounts, m, LINES, LINES_READ) if may() else None
            if found is None:
                break
            rows += found
    _store_bet365(db, accounts, rows)
    return dict(due=len(due), calls=accounts.calls, read=len(rows), problem=accounts.problem)


def read_bet365(db, now: datetime, accounts: Accounts) -> dict:
    matches = [m for m in coming(db, now) if m["league_key"] not in LINES_ONLY]
    if not matches:
        return dict(calls=0, read=0)
    today = list(db[RAW_OTHER_BOOKS].find({"source": BET365, "kind": {"$in": list(CALLS)}, "fetched_at": {"$gte": now - timedelta(days=1)}}, {"kind": 1, "query": 1, "fetched_at": 1}))
    left = lambda: accounts.calls + len(today) < BET365_CALLS and (accounts.budget is None or accounts.budget > KEEP)  # noqa: E731
    recent = [r for r in today if utc(r["fetched_at"]) >= now - NUMBERS_AGAIN]
    read = {(r["match_key"], r["moment"]) for r in db[CORNER_PRICES].find({"match_key": {"$in": [m["match_key"] for m in matches]}, "book": BET365}, {"match_key": 1, "moment": 1})}
    bets, rows = with_bets(db, matches, BET365), []

    def ask(match: dict, moment: str, kind: str) -> bool | None:
        new = _ask(accounts, match, moment, kind)
        rows.extend(new or [])
        return None if new is None else bool(new)

    for m in matches:  # the last odds first, since they cannot be read again
        if m["match_key"] in bets and m.get("bet365_id") and LATE[0] <= m["start_time"] - now <= LATE[1] and (m["match_key"], "late") not in read and left():
            ask(m, "late", "corner_late")
    for key in CORNER_LEAGUES:
        mine = [m for m in matches if m["league_key"] == key]
        missing = [m for m in mine if not m.get("bet365_id")]
        if missing:
            _listed(db, accounts, key, missing, "corner_links", recent, left)
        due = [m for m in mine if m.get("bet365_id") and (m["match_key"], "now") not in read and m["start_time"] - now > LATE[1]]
        asked = {r["query"].get("FI") for r in recent if r["kind"] == "corner_before"}
        if any(m["bet365_id"] in asked for m in due):  # asked, and there were no corners
            continue
        for m in due:
            if not left() or not ask(m, "now", "corner_before"):
                break
    _store_bet365(db, accounts, rows)
    return dict(calls=accounts.calls, read=len(rows), problem=accounts.problem)


def named_by_unibet(matches: list[dict], transport=None) -> list[dict]:
    """The matches with the names Unibet uses, so that the ordinary reading finds them."""
    out = []
    for key, league in CORNER_LEAGUES.items():
        mine = [m for m in matches if m["league_key"] == key]
        if not mine:
            continue
        events = {str(e["id"]): dict(home=e["homeName"], away=e["awayName"], start=datetime.fromisoformat(str(e["start"]).replace("Z", "+00:00")))
                  for e in extract_event_list(fetch_list_view_payload(league.url, transport=transport)[1])}
        found = pair(events, mine)
        out += [dict(m, home_team_name=events[found[m["match_key"]]]["home"], away_team_name=events[found[m["match_key"]]]["away"]) for m in mine if m["match_key"] in found]
    return out


def read_unibet(db, now: datetime, read: Callable, transport=None) -> int:
    """read: read_unibet of the job. Returns the number of matches it had corners for."""
    matches = [m for m in coming(db, now) if m["league_key"] not in LINES_ONLY]
    if not matches:
        return 0
    where = {"match_key": {"$in": [m["match_key"] for m in matches]}}
    def newest(table: str, field: str) -> dict:
        out: dict = {}
        for r in db[table].find({**where, field: {"$gte": now - FRESH}}, {"match_key": 1, field: 1}):
            out[r["match_key"]] = max(utc(r[field]), out.get(r["match_key"], utc(r[field])))
        return out

    others, last = newest(CORNER_PRICES, "fetched_at"), newest(CORNER_SNAPSHOTS, "snapshot_time")
    bets = with_bets(db, matches, "unibet")
    closing = lambda m: m["match_key"] in bets and m["start_time"] - now <= LATE[1]  # noqa: E731
    due = [m for m in matches if closing(m) or m["match_key"] in others and (m["match_key"] not in last or last[m["match_key"]] < others[m["match_key"]])]
    return len(_ask_unibet(db, now, due, read, transport)) if due else 0


def _ask_unibet(db, now: datetime, due: list[dict], read: Callable, transport=None) -> set[str]:
    due = named_by_unibet([{k: v for k, v in m.items() if k != "_id"} for m in due], transport)
    rows, _, raw = read(due, support_documents(), now) if due else ([], {}, [])
    if raw:
        upsert_rows(db[RAW_OTHER_BOOKS], raw, key_fields=("raw_key",), insert_only=True)
    rows = [{**r, "corner_key": f"{r['match_key']}|{r['scope']}|{r['line']}|{now.isoformat()}"} for r in rows if r["stat_key"] == STAT and r["period"] == "ALL"]
    if rows:
        upsert_rows(db[CORNER_SNAPSHOTS], rows, key_fields=("corner_key",), insert_only=True)
    return {r["match_key"] for r in rows}


def read_last(db, now: datetime, accounts: Callable[[], Accounts], read: Callable, *, transport=None, clock=lambda: datetime.now(UTC)) -> dict:
    """The last odds of the bets, for the closing watch. One answer from each bookmaker with a bet is enough. problem: something is still missing."""
    near = [m for m in coming(db, now, NEAR) if m["start_time"] - now >= LATE[0]]
    if not near:
        return dict(calls=0, read=0, problem=False)

    def missing(name: str, table: str, field: str, **where) -> list[dict]:
        bets = with_bets(db, near, name)
        mine = [m for m in near if m["match_key"] in bets]
        rows = db[table].find({"match_key": {"$in": [m["match_key"] for m in mine]}, field: {"$gte": now - NEAR}, **where}, {"match_key": 1, field: 1}) if mine else []
        start = {m["match_key"]: m["start_time"] for m in mine}
        done = {r["match_key"] for r in rows if utc(r[field]) >= start[r["match_key"]] - NEAR}
        return [m for m in mine if m["match_key"] not in done]

    at_bet365, at_unibet = missing(BET365, CORNER_PRICES, "fetched_at", book=BET365), missing("unibet", CORNER_SNAPSHOTS, "snapshot_time")
    calls, found = 0, set()
    if numbered := [m for m in at_bet365 if m.get("bet365_id")]:
        source, rows = accounts(), []
        for m in sorted(numbered, key=lambda m: m["league_key"] in LINES_ONLY):
            if source.budget is not None and source.budget <= KEEP_NEAR or (new := _ask(source, m, MOMENT, "corner_last")) is None:
                break
            rows += new
        _store_bet365(db, source, rows)
        calls, found = source.calls, {(BET365, r["match_key"]) for r in rows}
    if at_unibet:
        found |= {("unibet", key) for key in _ask_unibet(db, clock(), at_unibet, read, transport)}
    return dict(calls=calls, read=len(found), problem=len(found) < len(at_bet365) + len(at_unibet))


def corner_counts(statistics: Any, part: str = "ALL") -> tuple[int, int] | None:
    """part: "ALL" is the match and "1ST" the first half."""
    for period in statistics if isinstance(statistics, list) else ():
        if period.get("period") == part:
            for group in period.get("groups") or []:
                for item in group.get("statisticsItems") or []:
                    if item.get("key") == STAT and None not in (item.get("homeValue"), item.get("awayValue")):
                        return int(item["homeValue"]), int(item["awayValue"])
    return None


def read_counts(db, now: datetime, config: EnrichmentSourceConfig, fixtures: FixtureSourceConfig, transport=None) -> dict:
    """The day's list holds every final score of a country, so only the corners are asked for match by match."""
    where = {"start_time": {"$gte": now - PLAYED[1], "$lte": now - PLAYED[0]}}
    waiting = [m for m in db[CORNER_MATCHES].find(where) if m.get("home_score") is None and (m.get("counts_asked_at") is None or utc(m["counts_asked_at"]) <= now - COUNTS_AGAIN)]
    bets = {t["match_key"]: utc(t["match_start_time"]) for t in _bets(db, waiting)}
    days: dict = {}
    for m in sorted((m for m in waiting if m["match_key"] in bets), key=lambda m: utc(m["start_time"]))[:COUNTS]:
        days.setdefault((CORNER_LEAGUES[m["league_key"]].category, utc(m["start_time"]).date().isoformat()), []).append(m)
    done = 0
    for (category, day), matches in sorted(days.items()):
        try:
            events = {str(e["id"]): e for e in _day(category, day, now, fixtures, transport)}
        except FixtureSourceUnavailableError:
            events = {}
        for m in matches:
            number, change, event = m["source_match_id"], dict(match_key=m["match_key"], counts_asked_at=now), events.get(m["source_match_id"]) or {}
            home, away = extract_scores_from_event(event)
            on_time = event and abs(datetime.fromtimestamp(event["startTimestamp"], UTC) - bets[m["match_key"]]) <= MOVED
            if on_time and (event.get("status") or {}).get("type") == "finished" and None not in (home, away):
                stats = fetch_match_statistics(match_id=number, source_config=config, transport=transport).data
                if found := corner_counts(stats):
                    upsert_rows(db[RAW_OTHER_BOOKS], [_raw("sofascore", "counts", dict(match=number), now, dict(event=event, statistics=stats))], key_fields=("raw_key",), insert_only=True)
                    upsert_rows(db[CORNER_COUNTS], [dict(count_key=f"{m['match_key']}|{scope}", match_key=m["match_key"], stat_key=STAT, period="ALL", scope=scope, actual_value=value, seen_at=now)
                                                    for scope, value in (("home", found[0]), ("away", found[1]), ("all", sum(found)))]
                                + [dict(count_key=f"{m['match_key']}|{scope}|1ST", match_key=m["match_key"], stat_key=STAT, period="1ST", scope=scope, actual_value=value, seen_at=now)
                                   for half in [corner_counts(stats, "1ST")] if half for scope, value in (("home", half[0]), ("away", half[1]), ("all", sum(half)))], key_fields=("count_key",), insert_only=True)
                    change.update(home_score=home, away_score=away, status_type="finished")
                    done += 1
            upsert_rows(db[CORNER_MATCHES], [change], key_fields=("match_key",), insert_only=False)
    return dict(waiting=len({m["match_key"] for m in waiting} & set(bets)), asked=sum(map(len, days.values())), counted=done)
