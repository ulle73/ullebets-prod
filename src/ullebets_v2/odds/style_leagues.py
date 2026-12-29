"""Matches, results, odds and counts for the model in ev_model/style_model.py. No bets are decided here.

  matches  SofaScore's list for a country and a day, for the days up to 36 hours ahead, at most every twelfth hour
  results  the season's file for a league at football-data.co.uk, asked for only when a match waits for its decision and at most every sixth hour. Kept raw
  unibet   when a match waits for its decision, and at every run the last 150 minutes when there is a bet on it
  last     half an hour before kickoff the closing watch reads the matches with a bet once more
  counts   once a match with a bet has been over for some hours, asked for again every sixth hour until it is there, COUNTS matches a run
With store=False everything is read and nothing is written.
"""
from __future__ import annotations

import csv
from datetime import UTC, datetime, timedelta
import io
import json
from typing import Any, Callable
from urllib.request import Request, urlopen
import zlib

from ullebets_v2.enrichment.live import EnrichmentSourceConfig, extract_scores_from_event, fetch_match_statistics
from ullebets_v2.ev_model.average_model import goals_from_odds
from ullebets_v2.ev_model.style_model import AHEAD, CLOSE, SEASON, STAT
from ullebets_v2.fixtures.live import FixtureSourceConfig, FixtureSourceUnavailableError, fetch_live_fixture_batches
from ullebets_v2.odds.corner_leagues import COUNTS_AGAIN, MOVED, NEAR, PLAYED, _raw, utc
from ullebets_v2.odds.discovery import extract_event_list
from ullebets_v2.odds.fetch import fetch_list_view_payload
from ullebets_v2.odds.other_books import NOT_PLAYED
from ullebets_v2.storage.bulk import upsert_rows
from ullebets_v2.storage.collections import RAW_OTHER_BOOKS, STYLE_COUNTS, STYLE_MATCHES, STYLE_SNAPSHOTS, STYLE_TIPS
from ullebets_v2.support.style_leagues import STYLE_LEAGUES, support_documents

MATCHES_AGAIN, FILE_AGAIN = timedelta(hours=12), timedelta(hours=6)
COUNTS = 6
MATCHES, FILE, COUNTED = "style_matches", "style_results", "style_counts"  # what the raw answers are stored as, so that no other job takes them for its own
URL = "https://www.football-data.co.uk/mmz4281/{season}/{file}.csv"
COLUMNS = {"totalShots": ("HS", "AS"), "shotsOnGoal": ("HST", "AST"), "cornerKicks": ("HC", "AC")}
# The last odds before kickoff where they exist, else those of the days before. Market averages before a single bookmaker, as when the model was learned
WIN = (("AvgCH", "AvgCD", "AvgCA"), ("AvgH", "AvgD", "AvgA"), ("B365CH", "B365CD", "B365CA"), ("B365H", "B365D", "B365A"))
GOALS = (("AvgC>2.5", "AvgC<2.5"), ("Avg>2.5", "Avg<2.5"), ("B365C>2.5", "B365C<2.5"), ("B365>2.5", "B365<2.5"))


def _day(category: int, day: str, now: datetime, config: FixtureSourceConfig, transport) -> list[dict]:
    plan = dict(leagues=[dict(category_id=category, league_id=x.sofascore) for x in STYLE_LEAGUES.values() if x.category == category])
    (batch,) = fetch_live_fixture_batches(date=day, support_docs=plan, source_config=config, transport=transport, fetched_at=now)
    return batch["events"]


def read_matches(db, now: datetime, config: FixtureSourceConfig, *, store: bool = True, transport=None) -> tuple[list[dict], dict]:
    """The new rows, and what happened."""
    days = sorted({(now + timedelta(hours=h)).date().isoformat() for h in (0, 12, 24, 36)})
    asked = {(r["query"]["category"], r["query"]["date"]) for r in db[RAW_OTHER_BOOKS].find({"source": "sofascore", "kind": MATCHES, "fetched_at": {"$gte": now - MATCHES_AGAIN}}, {"query": 1})}
    keys, seen, failed = {x.sofascore: key for key, x in STYLE_LEAGUES.items()}, {}, 0
    for category in sorted({x.category for x in STYLE_LEAGUES.values()}):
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
                rows.append(dict(match_key=f"sofascore:{e['id']}", source_match_id=str(e["id"]), league_key=key, league_name=STYLE_LEAGUES[key].name,
                                 home_team_name=e["homeTeam"]["name"], away_team_name=e["awayTeam"]["name"], start_time=datetime.fromtimestamp(e["startTimestamp"], UTC),
                                 status_type=(e.get("status") or {}).get("type"), seen_at=now))
            if store:
                if rows:
                    upsert_rows(db[STYLE_MATCHES], rows, key_fields=("match_key",), insert_only=False)
                upsert_rows(db[RAW_OTHER_BOOKS], [_raw("sofascore", MATCHES, dict(category=category, date=day), now, events)], key_fields=("raw_key",), insert_only=True)
            seen.update({r["match_key"]: r for r in rows})
    return list(seen.values()), dict(seen=len(seen), failed=failed)


def coming(db, now: datetime, ahead: timedelta = AHEAD[0], extra: list[dict] = ()) -> list[dict]:
    """extra: what a dry run has read but not stored."""
    rows = {m["match_key"]: {k: v for k, v in m.items() if k != "_id"} for m in [*db[STYLE_MATCHES].find({"start_time": {"$gt": now, "$lte": now + ahead}}), *extra]}
    rows = [{**m, "start_time": utc(m["start_time"])} for m in rows.values()]
    return sorted((m for m in rows if now < m["start_time"] <= now + ahead and m.get("status_type") not in NOT_PLAYED), key=lambda m: (m["start_time"], m["match_key"]))


def waiting(db, matches: list[dict]) -> list[dict]:
    """Those without a decision."""
    done = {t["match_key"] for t in db[STYLE_TIPS].find({"match_key": {"$in": [m["match_key"] for m in matches]}}, {"match_key": 1})} if matches else set()
    return [m for m in matches if m["match_key"] not in done]


def with_bets(db, matches: list[dict]) -> list[dict]:
    where = {"match_key": {"$in": [m["match_key"] for m in matches]}, "bet": {"$ne": None}}
    bets = {t["match_key"] for t in db[STYLE_TIPS].find(where, {"match_key": 1})} if matches else set()
    return [m for m in matches if m["match_key"] in bets]


# --- The season's results ------------------------------------------------------------------------------------------------

def download(url: str) -> bytes:
    with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as answer:
        return answer.read()


def _numbers(row: dict, names: tuple[str, ...], least: float) -> tuple[float, ...] | None:
    try:
        values = tuple(float(row[n]) for n in names)
    except (KeyError, TypeError, ValueError):
        return None
    return values if all(v >= least for v in values) else None


def matches_of(text: str) -> list[dict]:
    """The played matches of a file that have counts and goal odds, as style_model wants them."""
    out = []
    for row in csv.DictReader(io.StringIO(text)):
        counts = {stat: _numbers(row, names, 0) for stat, names in COLUMNS.items()}
        three, two = (next((v for names in groups if (v := _numbers(row, names, 1.001))), None) for groups in (WIN, GOALS))
        goals = goals_from_odds(dict(zip("1X2", three)), [(2.5, *two)]) if three and two else None
        if None in counts.values() or goals is None:
            continue
        day = next((d for form in ("%d/%m/%Y", "%d/%m/%y") if (d := _date(row["Date"], form))), None)
        if day:
            out.append(dict(season=SEASON, day=day, home=row["HomeTeam"].strip(), away=row["AwayTeam"].strip(), goals=goals, counts=counts))
    return out


def _date(text: str, form: str):
    try:
        return datetime.strptime(text.strip(), form).date()
    except ValueError:
        return None


def read_results(db, league: str, now: datetime, *, store: bool = True, get: Callable[[str], bytes] = download) -> dict:
    """matches, and the sha256 of the file they came from."""
    kind = f"{FILE}:{league}"
    where = {"source": "football_data", "kind": kind, "fetched_at": {"$gte": now - FILE_AGAIN}}
    kept = list(db[RAW_OTHER_BOOKS].find(where, {"payload": 1, "fetched_at": 1, "sha256": 1}))
    if kept:
        raw = max(kept, key=lambda r: utc(r["fetched_at"]))
    else:
        text = get(URL.format(season=f"{SEASON % 100}{SEASON % 100 + 1}", file=STYLE_LEAGUES[league].file)).decode("utf-8-sig", errors="replace")
        raw = _raw("football_data", kind, dict(season=SEASON), now, text)
        if store:
            upsert_rows(db[RAW_OTHER_BOOKS], [raw], key_fields=("raw_key",), insert_only=True)
    return dict(matches=matches_of(json.loads(zlib.decompress(raw["payload"]))), sha256=raw["sha256"])


# --- Unibet --------------------------------------------------------------------------------------------------------------

def pair(league: str, events: dict, matches: list[dict]) -> dict:
    """match_key -> event id. The same two teams within a quarter of an hour, by the names in support/style_leagues.py. One event for one match, else none."""
    team, out = STYLE_LEAGUES[league].team, {}
    for m in matches:
        names = team(m["home_team_name"]), team(m["away_team_name"])
        found = [n for n, e in events.items() if None not in names and (team(e["home"]), team(e["away"])) == names and abs(e["start"] - m["start_time"]) <= timedelta(minutes=15)]
        if len(found) == 1:
            out[m["match_key"]] = found[0]
    return out


def named_by_unibet(matches: list[dict], transport=None) -> list[dict]:
    """The matches with the names Unibet uses, so that the ordinary reading finds them."""
    out = []
    for key, league in STYLE_LEAGUES.items():
        mine = [m for m in matches if m["league_key"] == key]
        if not mine:
            continue
        events = {str(e["id"]): dict(home=e["homeName"], away=e["awayName"], start=datetime.fromisoformat(str(e["start"]).replace("Z", "+00:00")))
                  for e in extract_event_list(fetch_list_view_payload(league.url, transport=transport)[1])}
        found = pair(key, events, mine)
        out += [dict(m, home_team_name=events[found[m["match_key"]]]["home"], away_team_name=events[found[m["match_key"]]]["away"]) for m in mine if m["match_key"] in found]
    return out


def read_unibet(db, now: datetime, matches: list[dict], read: Callable, *, store: bool = True, transport=None) -> dict:
    """read: read_unibet of the job. Returns the lines on shots on target, the expected goals of every match, and how many matches Unibet had."""
    due = named_by_unibet(matches, transport)
    rows, goals, raw = read(due, support_documents(), now) if due else ([], {}, [])
    rows = [{**r, "style_key": f"{r['match_key']}|{r['scope']}|{r['line']}|{now.isoformat()}"} for r in rows if r["stat_key"] == STAT and r["period"] == "ALL"]
    if store:
        for name, part, key in ((RAW_OTHER_BOOKS, raw, "raw_key"), (STYLE_SNAPSHOTS, rows, "style_key")):
            if part:
                upsert_rows(db[name], part, key_fields=(key,), insert_only=True)
    return dict(rows=rows, goals=goals, paired=len(due))


def read_closing(db, now: datetime, read: Callable, *, transport=None) -> int:
    """At every run, the matches with a bet that start within 150 minutes."""
    due = with_bets(db, coming(db, now, CLOSE))
    return len({r["match_key"] for r in read_unibet(db, now, due, read, transport=transport)["rows"]}) if due else 0


def read_last(db, now: datetime, read: Callable, *, transport=None) -> dict:
    """The last odds of the bets, for the closing watch. problem: something is still missing."""
    near = [m for m in with_bets(db, coming(db, now, NEAR)) if m["start_time"] - now >= AHEAD[1]]
    if near:
        start = {m["match_key"]: m["start_time"] for m in near}
        rows = db[STYLE_SNAPSHOTS].find({"match_key": {"$in": sorted(start)}, "snapshot_time": {"$gte": now - NEAR}}, {"match_key": 1, "snapshot_time": 1})
        done = {r["match_key"] for r in rows if utc(r["snapshot_time"]) >= start[r["match_key"]] - NEAR}
        near = [m for m in near if m["match_key"] not in done]
    found = {r["match_key"] for r in read_unibet(db, now, near, read, transport=transport)["rows"]} if near else set()
    return dict(calls=0, read=len(found), problem=len(found) < len(near))


# --- What happened -------------------------------------------------------------------------------------------------------

def counts_of(statistics: Any) -> tuple[int, int] | None:
    for period in statistics if isinstance(statistics, list) else ():
        if period.get("period") == "ALL":
            for group in period.get("groups") or []:
                for item in group.get("statisticsItems") or []:
                    if item.get("key") == STAT and None not in (item.get("homeValue"), item.get("awayValue")):
                        return int(item["homeValue"]), int(item["awayValue"])
    return None


def read_counts(db, now: datetime, config: EnrichmentSourceConfig, fixtures: FixtureSourceConfig, transport=None) -> dict:
    """The day's list holds every final score of a country, so only the counts are asked for match by match."""
    where = {"start_time": {"$gte": now - PLAYED[1], "$lte": now - PLAYED[0]}}
    left = [m for m in db[STYLE_MATCHES].find(where) if m.get("home_score") is None and (m.get("counts_asked_at") is None or utc(m["counts_asked_at"]) <= now - COUNTS_AGAIN)]
    tips = db[STYLE_TIPS].find({"match_key": {"$in": [m["match_key"] for m in left]}, "bet": {"$ne": None}}, {"match_key": 1, "match_start_time": 1}) if left else []
    bets, days, done = {t["match_key"]: utc(t["match_start_time"]) for t in tips}, {}, 0
    for m in sorted((m for m in left if m["match_key"] in bets), key=lambda m: utc(m["start_time"]))[:COUNTS]:
        days.setdefault((STYLE_LEAGUES[m["league_key"]].category, utc(m["start_time"]).date().isoformat()), []).append(m)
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
                if found := counts_of(stats):
                    upsert_rows(db[RAW_OTHER_BOOKS], [_raw("sofascore", COUNTED, dict(match=number), now, dict(event=event, statistics=stats))], key_fields=("raw_key",), insert_only=True)
                    upsert_rows(db[STYLE_COUNTS], [dict(count_key=f"{m['match_key']}|{scope}", match_key=m["match_key"], stat_key=STAT, period="ALL", scope=scope, actual_value=value, seen_at=now)
                                                   for scope, value in (("home", found[0]), ("away", found[1]), ("all", sum(found)))], key_fields=("count_key",), insert_only=True)
                    change.update(home_score=home, away_score=away, status_type="finished")
                    done += 1
            upsert_rows(db[STYLE_MATCHES], [change], key_fields=("match_key",), insert_only=False)
    return dict(waiting=len({m["match_key"] for m in left} & set(bets)), asked=sum(map(len, days.values())), counted=done)
