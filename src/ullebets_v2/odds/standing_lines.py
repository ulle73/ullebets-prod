"""Finds and stores the bets of ev_model/standing_line_model.py on bet365's stored answers. Makes no calls of its own."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
import json
import zlib

from pymongo.errors import BulkWriteError

from ullebets_v2.ev_model import average_model, standing_line_model as sl
from ullebets_v2.ev_model.count_bet_rules import window
from ullebets_v2.odds.book_comparison import STATS, utc
from ullebets_v2.odds.other_books import BET365, NOT_PLAYED
from ullebets_v2.storage.collections import COUNT_MODELS, FIXTURES_CANONICAL, OTHER_BOOK_LINKS, RAW_OTHER_BOOKS, STANDING_RESULTS, STANDING_TIPS
from ullebets_v2.storage.indexes import bootstrap_indexes, build_core_index_plan

BACK = timedelta(days=9)  # the first answers are from eight days before


def _insert_new(table, rows: list[dict]) -> None:
    try:
        table.insert_many(rows, ordered=False)
    except BulkWriteError as error:  # another run may have stored the same bet first. That one stands.
        if any(e["code"] != 11000 for e in error.details["writeErrors"]):
            raise


def place(db, now: datetime, *, write: bool, clock=lambda: datetime.now(UTC)) -> list[dict]:
    """The first bet on each coming match and statistic, on answers at most FRESH old. Only bets are stored, so a match is looked at again on every answer."""
    recent = {r["query"]["FI"] for r in db[RAW_OTHER_BOOKS].find({"source": BET365, "query.FI": {"$exists": True}, "fetched_at": {"$gte": now - sl.FRESH}}, {"query": 1})}
    links = {r["bet365_id"]: r["match_key"] for r in db[OTHER_BOOK_LINKS].find({"bet365_id": {"$in": sorted(recent)}})} if recent else {}
    where = {"match_key": {"$in": sorted(set(links.values()))}}
    fixtures = {f["match_key"]: f for f in db[FIXTURES_CANONICAL].find(where) if f.get("status_type") not in NOT_PLAYED and utc(f["start_time"]) > now} if links else {}
    done = {(r["match_key"], r["stat_key"]) for r in db[STANDING_TIPS].find(where, {"match_key": 1, "stat_key": 1})} if fixtures else set()
    wanted = {fi: key for fi, key in links.items() if key in fixtures and any((key, stat) not in done for stat in STATS)}
    if not wanted:
        return []
    model = db[COUNT_MODELS].find_one({"_id": {"$gte": f"{average_model.VERSION}:", "$lt": f"{average_model.VERSION};"}}, {"stats": 1, "version": 1, "cutoff": 1}, sort=[("_id", -1)])
    if not average_model.current(model, now):
        raise RuntimeError("The average model is missing or too old")
    readings: dict = {}
    for r in db[RAW_OTHER_BOOKS].find({"source": BET365, "query.FI": {"$in": sorted(wanted)}, "fetched_at": {"$gte": now - BACK}}, {"query": 1, "payload": 1, "fetched_at": 1}):
        key, at = wanted[r["query"]["FI"]], utc(r["fetched_at"])
        found = sl.read(json.loads(zlib.decompress(r["payload"]))) if at < utc(fixtures[key]["start_time"]) else None
        if found:
            readings.setdefault(key, []).append(dict(found, at=at))
    rows, placed = [], clock()
    for key, seen in sorted(readings.items()):
        seen.sort(key=lambda r: r["at"])
        f, at = fixtures[key], seen[-1]["at"]
        start = utc(f["start_time"])
        if placed - at > sl.FRESH or start <= placed:
            continue
        for stat in STATS:
            said = sl.decide(stat, seen, model["stats"][stat]) if (key, stat) not in done else dict(bet=None)
            if said["bet"]:
                rows.append(dict(_id=f"{sl.VERSION}:{key}:{stat}", version=sl.VERSION, model_key=model["_id"], match_key=key, stat_key=stat, stage=window((start - at).total_seconds() / 60),
                                 observed_at=at, created_at=placed, match_start_time=start,
                                 **{name: f.get(name) for name in ("league_key", "league_name", "home_team_key", "away_team_key", "home_team_name", "away_team_name")}, **said))
    if write and rows:
        _insert_new(db[STANDING_TIPS], rows)
    return rows


def bootstrap(db) -> None:
    bootstrap_indexes(db, plan=[row for row in build_core_index_plan() if row["collection"] in (STANDING_TIPS, STANDING_RESULTS)])
