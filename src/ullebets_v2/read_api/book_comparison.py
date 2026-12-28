"""The best odds of Unibet and bet365 on every line of the matches to come, and the table of who is best at what."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ullebets_v2.odds.book_comparison import BOOKS, NEAR, SIDES, best, pairs, table, unibet_readings, utc
from ullebets_v2.odds.market_evidence import excluded_market
from ullebets_v2.read_api.count_bets import _iso
from ullebets_v2.storage.collections import (
    BOOK_COMPARISONS, FIXTURES_CANONICAL, MARKET_SNAPSHOTS, OTHER_BOOK_LINKS, OTHER_BOOK_PRICES, OTHER_BOOK_TIPS,
)


def load_pairs(database: Any, keys: list[str], extra: list[dict] = (), extra_tips: list[dict] = ()) -> list[dict]:
    """Every pair of readings of these matches. extra: readings and decisions of a run that has not stored them."""
    if not keys:
        return []
    where = {"match_key": {"$in": keys}}
    readings = list(database[OTHER_BOOK_PRICES].find({**where, "book": "bet365", "moment": {"$in": ["now", "late"]}}, {"_id": 0}))
    readings += [r for r in extra if r["match_key"] in keys and r["book"] == "bet365" and r["moment"] in ("now", "late")]
    read = sorted({r["match_key"] for r in readings})
    if not read:
        return []
    tips = list(database[OTHER_BOOK_TIPS].find({"match_key": {"$in": read}}, {"match_key": 1, "stat_key": 1, "observed_at": 1, "markets": 1, "base.quotes": 1}))
    tips += [t for t in extra_tips if t["match_key"] in read]
    times = [utc(r["fetched_at"]) for r in readings]
    snapshots = database[MARKET_SNAPSHOTS].find({"match_key": {"$in": read}, "period": "ALL", "snapshot_time": {"$gte": min(times) - NEAR, "$lte": max(times) + NEAR}},
                                                {"_id": 0, "raw_payload_hash": 0})
    return pairs(readings, unibet_readings(tips, list(snapshots), excluded_market))


def read_book_comparison(database: Any, *, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    # Matches whose bet365 page we know. Kickoff itself is taken from the fixture, which may have moved.
    keys = sorted({r["match_key"] for r in database[OTHER_BOOK_LINKS].find({"start_time": {"$gt": now}}, {"match_key": 1})})
    found = load_pairs(database, keys)
    fixtures = {f["match_key"]: f for f in database[FIXTURES_CANONICAL].find({"match_key": {"$in": sorted({r["match_key"] for r in found})}})} if found else {}
    newest: dict = {}
    for row in sorted(found, key=lambda r: r["at"]):
        newest[row["match_key"], row["stat_key"]] = row
    matches: dict = {}
    for (key, stat), row in newest.items():
        f = fixtures.get(key)
        if f is None or utc(f["start_time"]) <= now:
            continue
        match = matches.setdefault(key, dict(matchKey=key, homeTeamName=f.get("home_team_name"), awayTeamName=f.get("away_team_name"), homeTeamKey=f.get("home_team_key"),
                                             awayTeamKey=f.get("away_team_key"), leagueName=f.get("league_name"), startTime=_iso(f["start_time"]), readAt=_iso(row["at"]), lines=[]))
        match["readAt"] = max(match["readAt"], _iso(row["at"]))
        match["lines"] += [dict(stat=stat, scope=line["scope"], line=line["line"], **{side: dict(**{b: line[side][b] for b in BOOKS}, best=best(line[side])) for side in SIDES})
                           for line in row["lines"]]
    graded = list(database[BOOK_COMPARISONS].find({}))
    return {"generatedAt": _iso(now), "graded": len(graded), "needed": 300, "table": table([r for m in graded for r in m["rows"]]),
            "matches": sorted(matches.values(), key=lambda m: (m["startTime"], m["matchKey"]))}
