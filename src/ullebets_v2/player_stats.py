"""Statistics per player from finished matches: minutes, fouls, tackles, offsides and shots.

The lineup source carries them once a match is played. One document per match, written once and never replaced.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Callable

from ullebets_v2.lineups import LineupSource
from ullebets_v2.settlement.common import result_is_finished
from ullebets_v2.storage.bulk import upsert_rows
from ullebets_v2.storage.collections import MATCH_RESULTS_CANONICAL, MATCH_STATS_CANONICAL, RAW_PLAYER_STATS

# The source corrects its numbers for a while after the final whistle.
SETTLED_AFTER = timedelta(hours=12)
MAX_ERRORS = 3


def keep_quota(transport: Callable[..., Any], reserve: int, refuse: Callable[[], Any]) -> Callable[..., Any]:
    """Stop using a key once it has `reserve` requests left; the daily jobs share the same keys."""
    left: dict[tuple[str, str], int] = {}

    def fetch(url: str, headers: dict[str, str], timeout_seconds: int) -> Any:
        key = headers["x-rapidapi-host"], headers["x-rapidapi-key"]
        if left.get(key, reserve + 1) <= reserve:
            return refuse()
        response = transport(url, headers, timeout_seconds)
        value = {name.lower(): value for name, value in response.headers.items()}.get("x-ratelimit-requests-remaining")
        # An answer that does not say what is left cannot be rationed, so that key is not used again.
        left[key] = int(value) if str(value).isdigit() else 0
        return response

    return fetch


def player_document(match: dict[str, Any], payload: dict[str, Any], fouls: dict[str, float], source: str,
                    now: datetime) -> dict[str, Any] | None:
    """None when minutes are missing or the players' fouls do not add up to the team's."""
    sides = {}
    for side in ("home", "away"):
        players = [{
            "player_id": row["player"]["id"], "name": row["player"].get("shortName") or row["player"].get("name"), "position": row.get("position"),
            "substitute": bool(row.get("substitute")), "statistics": row["statistics"],
        } for row in (payload.get(side) or {}).get("players") or []
            if (row.get("player") or {}).get("id") and (row.get("statistics") or {}).get("minutesPlayed")]
        total = sum(player["statistics"].get("fouls", 0) for player in players)
        if len(players) < 11 or (side in fouls and total != fouls[side]):
            return None
        sides[side] = players
    return {"match_key": match["match_key"], "league_key": match.get("league_key"), "start_time": match["start_time"],
            "home_team_key": match.get("home_team_key"), "away_team_key": match.get("away_team_key"),
            "source": source, "fetched_at": now, **sides}


def missing_matches(database: Any, now: datetime, limit: int, days: int | None = None, *, collection: str = RAW_PLAYER_STATS) -> list[dict[str, Any]]:
    """Finished matches that `collection` lacks, newest first. `days` keeps the nightly job from asking for rejected matches forever."""
    stored = {row["match_key"] for row in database[collection].find({}, {"_id": 0, "match_key": 1})}
    rows = [row for row in database[MATCH_RESULTS_CANONICAL].find({}, {"_id": 0})
            if str(row.get("match_key", "")).startswith("sofascore:") and row["match_key"] not in stored
            and row.get("start_time") and result_is_finished(row)]
    for row in rows:
        row["start_time"] = row["start_time"] if row["start_time"].tzinfo else row["start_time"].replace(tzinfo=UTC)
    first = now - timedelta(days=days) if days else None
    rows = [row for row in rows if row["start_time"] <= now - SETTLED_AFTER and (first is None or row["start_time"] >= first)]
    return sorted(rows, key=lambda row: row["start_time"], reverse=True)[:limit]


def capture_player_stats(database: Any, *, source: LineupSource, now: datetime, limit: int, write: bool,
                         days: int | None = None, pause: Callable[[], None] = lambda: None) -> dict[str, Any]:
    matches = missing_matches(database, now, limit, days)
    fouls: dict[str, dict[str, float]] = {}
    for row in database[MATCH_STATS_CANONICAL].find(
            {"match_key": {"$in": [match["match_key"] for match in matches]}, "stat_key": "fouls", "period": "ALL",
             "scope": {"$in": ["home", "away"]}}, {"_id": 0, "match_key": 1, "scope": 1, "actual_value": 1}):
        if row["actual_value"] is not None:
            fouls.setdefault(row["match_key"], {})[row["scope"]] = float(row["actual_value"])
    summary: dict[str, Any] = {"asked": 0, "usable": 0, "stored": 0, "rejected": [], "errors": 0, "stopped": False}
    failed = 0
    for match in matches:
        state, payload, name = source.fetch(match["match_key"].split(":", 1)[1])
        summary["asked"] += 1
        if state == "error":
            summary["errors"] += 1
            failed += 1
            if failed >= MAX_ERRORS:  # out of quota, or the source is down
                summary["stopped"] = True
                break
            continue
        failed = 0
        document = player_document(match, payload or {}, fouls.get(match["match_key"], {}), str(name), now)
        if document is None:
            summary["rejected"].append(match["match_key"])
        else:
            summary["usable"] += 1
            if write:
                summary["stored"] += upsert_rows(database[RAW_PLAYER_STATS], [document], key_fields=("match_key",), insert_only=True)
        pause()
    return summary
