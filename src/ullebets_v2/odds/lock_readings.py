"""Every stored reading of Unibet and bet365 on some matches, in one shape. For lock_model.py. Standard library only."""
from __future__ import annotations

from datetime import datetime

from ullebets_v2.ev_model.lock_model import STATS
from ullebets_v2.odds.book_comparison import _price, unibet_readings, utc
from ullebets_v2.odds.market_evidence import excluded_market
from ullebets_v2.storage.collections import LINEUP_PRICES, MARKET_SNAPSHOTS, OTHER_BOOK_PRICES

MOMENTS = ("now", "track", "late")  # read before kickoff, at the time they say. Opening and closing odds are looked up afterwards
FIELDS = {"_id": 0, **dict.fromkeys(("match_key", "stat_key", "scope", "period", "line", "over_odds", "under_odds", "snapshot_key", "snapshot_time", "invalid_for_model"), 1)}


def load_readings(db, keys: list[str], since: datetime) -> dict:
    """(match, stat) -> at, book and rows, (scope, line) -> over and under."""
    out: dict = {}
    for i in range(0, len(keys), 25):
        where = {"match_key": {"$in": keys[i:i + 25]}}
        captures = [r for table in (MARKET_SNAPSHOTS, LINEUP_PRICES)
                    for r in db[table].find({**where, "period": "ALL", "stat_key": {"$in": list(STATS)}, "snapshot_time": {"$gte": since}}, FIELDS)]
        for key, found in unibet_readings([], captures, excluded_market).items():
            out.setdefault(key, []).extend(dict(at=r["at"], book="unibet", rows=r["rows"]) for r in found)
        for r in db[OTHER_BOOK_PRICES].find({**where, "book": "bet365", "moment": {"$in": list(MOMENTS)}, "fetched_at": {"$gte": since}}, {"_id": 0}):
            for stat in STATS:
                rows = {(q["scope"], float(q["line"])): dict(over=_price(q.get("over")), under=_price(q.get("under"))) for q in r["ladders"].get(stat) or []}
                if rows:
                    out.setdefault((r["match_key"], stat), []).append(dict(at=utc(r["fetched_at"]), book="bet365", rows=rows))
    return out
