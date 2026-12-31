"""Finds and stores the bets of ev_model/tipster_copy_model.py on odds that are already stored. Makes no calls of its own."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
import json
import zlib

from pymongo.errors import BulkWriteError

from ullebets_v2.ev_model import tipster_copy_model as tm
from ullebets_v2.ev_model.count_bet_rules import window
from ullebets_v2.odds.book_comparison import utc
from ullebets_v2.odds.other_books import BET365, NOT_PLAYED
from ullebets_v2.odds.other_books_format import from_bet365
from ullebets_v2.storage.collections import (
    FIXTURES_CANONICAL, MARKET_SNAPSHOTS, MATCH_RESULTS_CANONICAL, MATCH_STATS_CANONICAL, OTHER_BOOK_LINKS, RAW_OTHER_BOOKS, TIPSTER_RESULTS, TIPSTER_TIPS,
)
from ullebets_v2.storage.indexes import bootstrap_indexes, build_core_index_plan

BACK = timedelta(days=3)  # a run that was missed is made up for this long. The rule is the same on stored odds
AFTER = timedelta(hours=6)
LEARNED = datetime(2026, 12, 1, tzinfo=UTC)  # the results in tipster_counts.json end in this month
UNIBET_STAT = "shotsOnGoal"


def team(key: str) -> str:
    return key.partition(":")[2]


def new_matches(db) -> list[dict]:
    """This season's matches that are not in the file, with their counts."""
    found = {r["match_key"]: r for r in db[MATCH_RESULTS_CANONICAL].find({"league_key": {"$in": list(tm.LEAGUES)}, "start_time": {"$gte": LEARNED}}, dict.fromkeys(("match_key", "league_key", "start_time", "home_team_key", "away_team_key"), 1))}
    found = {key: r for key, r in found.items() if (r["league_key"], team(r["home_team_key"]), team(r["away_team_key"])) not in tm.known()}
    got: dict = {}
    if found:
        for r in db[MATCH_STATS_CANONICAL].find({"match_key": {"$in": sorted(found)}, "period": "ALL", "stat_key": {"$in": list(tm.STATS)}, "scope": {"$in": ["home", "away"]}}, dict.fromkeys(("match_key", "stat_key", "scope", "actual_value"), 1)):
            if r["actual_value"] is not None:
                got.setdefault(r["match_key"], {}).setdefault(r["stat_key"], {})[r["scope"]] = float(r["actual_value"])
    return [dict(start=utc(r["start_time"]).timestamp(), league=r["league_key"], home=team(r["home_team_key"]), away=team(r["away_team_key"]),
                 counts={stat: (c["home"], c["away"]) for stat, c in got[key].items() if len(c) == 2}) for key, r in found.items() if key in got]


def offered(db, fixtures: dict) -> dict:
    """match -> the first odds on each market within the last day before kickoff: (book, stat, scope) -> (time, lines)."""
    if not fixtures:
        return {}
    start = {key: utc(f["start_time"]) for key, f in fixtures.items()}
    low, readings = min(start.values()) - tm.BEFORE, []
    links = {r["bet365_id"]: r["match_key"] for r in db[OTHER_BOOK_LINKS].find({"match_key": {"$in": sorted(fixtures)}}, {"match_key": 1, "bet365_id": 1}) if r.get("bet365_id")}
    if links:
        for r in db[RAW_OTHER_BOOKS].find({"source": BET365, "query.FI": {"$in": sorted(links)}, "fetched_at": {"$gte": low}}, {"query": 1, "payload": 1, "fetched_at": 1}):
            key, at = links[r["query"]["FI"]], utc(r["fetched_at"])
            if start[key] - tm.BEFORE <= at < start[key]:
                ladders = (from_bet365(json.loads(zlib.decompress(r["payload"])), 0) or {}).get("ladders") or {}
                readings += [(at, key, "bet365", stat, q["scope"], (q["line"], q["over"], q["under"])) for stat in tm.STATS for q in ladders.get(stat, []) if q["under"]]
    for r in db[MARKET_SNAPSHOTS].find({"match_key": {"$in": sorted(fixtures)}, "stat_key": UNIBET_STAT, "period": "ALL", "source_provider": "kambi", "snapshot_time": {"$gte": low}},
                                       dict.fromkeys(("match_key", "snapshot_time", "scope", "line", "over_odds"), 1)):
        key, at = r["match_key"], utc(r["snapshot_time"])
        if start[key] - tm.BEFORE <= at < start[key] and r.get("over_odds") and float(r["line"]) % 1 == .5:
            # The captures call the whole match "total".
            readings.append((at, key, "unibet", UNIBET_STAT, "all" if r["scope"] in ("total", "match") else r["scope"], (float(r["line"]), float(r["over_odds"]), None)))
    first: dict = {}
    for at, key, *market, line in sorted(readings, key=lambda x: x[0]):
        when, lines = first.setdefault(key, {}).setdefault(tuple(market), (at, []))
        if when == at:
            lines.append(line)
    return first


def place(db, now: datetime, *, write: bool, since: datetime = tm.FROM, back: timedelta = BACK, clock=lambda: datetime.now(UTC)) -> list[dict]:
    """One row for each market of each match, on the first odds within a day of kickoff. What is stored is never changed."""
    fixtures = {f["match_key"]: f for f in db[FIXTURES_CANONICAL].find({"league_key": {"$in": list(tm.LEAGUES)}, "start_time": {"$gte": max(since, now - back), "$lt": min(tm.UNTIL, now + tm.BEFORE)}})
                if f.get("status_type") not in NOT_PLAYED}
    done: dict = {}
    if fixtures:
        for r in db[TIPSTER_TIPS].find({"match_key": {"$in": sorted(fixtures)}}, {"match_key": 1, "market": 1}):
            done.setdefault(r["match_key"], set()).add(r["market"])
    name = lambda book, stat, scope: f"{book}:{stat}:{scope}"  # noqa: E731
    # A match gets no new odds once it has begun. It is looked at for a while after that, for odds stored just before kickoff.
    left = {key: f for key, f in fixtures.items() if key not in done or (len(done[key]) < len(tm.MARKETS) and utc(f["start_time"]) > now - AFTER)}
    prices = offered(db, left)
    if not prices:
        return []
    counts, placed, rows = tm.Counts(new_matches(db)), clock(), []
    for key, markets in sorted(prices.items()):
        f, start = left[key], utc(left[key]["start_time"])
        for book, stat, scope in tm.MARKETS:
            if (book, stat, scope) not in markets or name(book, stat, scope) in done.get(key, ()):
                continue
            at, lines = markets[book, stat, scope]
            found = tm.look(book, stat, scope, lines, counts.expected(f["league_key"], team(f["home_team_key"]), team(f["away_team_key"]), stat, scope, at))
            if found:
                tests = tm.tests_of(stat, found)
                rows.append(dict(_id=f"{tm.VERSION}:{key}:{name(book, stat, scope)}", version=tm.VERSION, match_key=key, stat_key=stat, market=name(book, stat, scope), stage=window((start - at).total_seconds() / 60),
                                 observed_at=at, created_at=placed, placed_late=placed >= start, match_start_time=start,
                                 **{field: f.get(field) for field in ("league_key", "league_name", "home_team_key", "away_team_key", "home_team_name", "away_team_name")}, tests=tests, look=found, bet=found if tests else None))
    if write and rows:
        try:
            db[TIPSTER_TIPS].insert_many(rows, ordered=False)
        except BulkWriteError as error:  # another run may have stored the same market first. That one stands.
            if any(e["code"] != 11000 for e in error.details["writeErrors"]):
                raise
    return rows


def bootstrap(db) -> None:
    bootstrap_indexes(db, plan=[row for row in build_core_index_plan() if row["collection"] in (TIPSTER_TIPS, TIPSTER_RESULTS)])
