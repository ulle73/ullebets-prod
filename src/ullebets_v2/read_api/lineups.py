"""Starting lineups and referee of one match, as captured before kickoff."""
from __future__ import annotations

from typing import Any

from ullebets_v2.read_api import service
from ullebets_v2.storage.collections import RAW_LINEUPS, RAW_MATCH_DETAILS

PLAYER = ("player.id", "player.name", "player.shortName", "position", "substitute")
FIELDS = {"_id": 0, "state": 1, "first_seen_at": 1, "last_seen_at": 1, **{
    f"payload.{side}.{field}": 1 for side in ("home", "away")
    for field in ("formation", *(f"players.{name}" for name in PLAYER),
                  *(f"missingPlayers.{name}" for name in ("player.id", "player.name", "player.shortName", "type")))}}


def _person(row: dict[str, Any]) -> dict[str, Any]:
    player = row.get("player") or {}
    return {"playerId": player.get("id"), "name": player.get("shortName") or player.get("name")}


def _team(team: dict[str, Any]) -> dict[str, Any]:
    players = team.get("players") or []
    return {
        "formation": team.get("formation"),
        "starters": [{**_person(row), "position": row.get("position")} for row in players if not row.get("substitute")],
        "bench": [_person(row) for row in players if row.get("substitute")],
        "missing": [{**_person(row), "doubtful": row.get("type") == "doubtful"} for row in team.get("missingPlayers") or []],
    }


def read_lineup(database: Any, match_key: str) -> dict[str, Any] | None:
    """The confirmed lineup, otherwise the newest preliminary one."""
    rows = [row for row in service._find_rows(database, RAW_LINEUPS, {"match_key": match_key}, projection=FIELDS)
            if row.get("state") in ("confirmed", "predicted") and row.get("payload")]
    if not rows:
        return None
    row = max(rows, key=lambda r: (r["state"] == "confirmed", service._as_utc(r["last_seen_at"])))
    confirmed = row["state"] == "confirmed"
    return {"confirmed": confirmed, "seenAt": service._iso(row["first_seen_at" if confirmed else "last_seen_at"]),
            **{side: _team(row["payload"].get(side) or {}) for side in ("home", "away")}}


def read_referee(database: Any, match_key: str) -> dict[str, Any] | None:
    """Career counts as they stood before this match."""
    rows = service._find_rows(database, RAW_MATCH_DETAILS, {"match_key": match_key},
                              projection={"_id": 0, "referee": 1, "fetched_at": 1}, sort=[("fetched_at", -1)], limit=1)
    referee = (rows[0].get("referee") if rows else None) or {}
    if not referee.get("name"):
        return None
    games, yellow = referee.get("games"), referee.get("yellowCards")
    return {"name": referee["name"], "games": games, "yellowPerGame": round(yellow / games, 2) if games and yellow is not None else None}
