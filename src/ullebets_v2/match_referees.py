"""Who refereed each finished match. One document per match, written once and never replaced.

Kept apart from `raw_match_details`, which holds the career counts as they stood before kickoff. An answer about
an old match carries today's counts, which include matches played since, so only the identity is stored here.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

from ullebets_v2.lineups import LineupSource
from ullebets_v2.player_stats import MAX_ERRORS, missing_matches
from ullebets_v2.storage.bulk import upsert_rows
from ullebets_v2.storage.collections import MATCH_REFEREES, RAW_MATCH_DETAILS


def referee_document(match: dict[str, Any], payload: dict[str, Any], source: str, now: datetime) -> dict[str, Any] | None:
    """None when the answer is about another match or gives no id, since names alone can be shared."""
    event = payload.get("event", payload)
    referee = event.get("referee") or {}
    if str(event.get("id")) != match["match_key"].split(":", 1)[1] or not referee.get("id") or not referee.get("name"):
        return None
    return {"match_key": match["match_key"], "league_key": match.get("league_key"), "start_time": match["start_time"],
            "referee_id": referee["id"], "name": referee["name"], "country": (referee.get("country") or {}).get("name"),
            "source": source, "fetched_at": now}


def capture_match_referees(database: Any, *, source: LineupSource, now: datetime, limit: int, write: bool,
                           days: int | None = None, pause: Callable[[], None] = lambda: None) -> dict[str, Any]:
    summary: dict[str, Any] = {"known": 0, "asked": 0, "named": 0, "stored": 0, "unnamed": [], "errors": 0, "stopped": False}
    matches = missing_matches(database, now, limit, days, collection=MATCH_REFEREES)
    # The closing watch saves the referee before kickoff. What we already have is not asked for again, since the quota is short.
    saved = {row["match_key"]: row.get("referee") or {} for row in database[RAW_MATCH_DETAILS].find(
        {"match_key": {"$in": [match["match_key"] for match in matches]}}, {"_id": 0, "match_key": 1, "referee": 1})}
    failed = 0
    for match in matches:
        number = match["match_key"].split(":", 1)[1]
        known = saved.get(match["match_key"], {})
        if known.get("id") and known.get("name"):
            state, payload, name = "named", {"id": number, "referee": known}, RAW_MATCH_DETAILS
            summary["known"] += 1
        else:
            state, payload, name = source.fetch_details(number)
            summary["asked"] += 1
        if state == "error":
            summary["errors"] += 1
            failed += 1
            if failed >= MAX_ERRORS:  # out of quota, or the source is down
                summary["stopped"] = True
                break
            continue
        failed = 0
        document = referee_document(match, payload or {}, str(name), now)
        if document is None:
            summary["unnamed"].append(match["match_key"])
        else:
            summary["named"] += 1
            if write:
                summary["stored"] += upsert_rows(database[MATCH_REFEREES], [document], key_fields=("match_key",), insert_only=True)
        if name != RAW_MATCH_DETAILS:
            pause()
    return summary
