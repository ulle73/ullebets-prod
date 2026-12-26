"""Every shot of a finished match: where it came from, when, and how big the chance was."""
from __future__ import annotations

from collections import Counter
from typing import Any

from ullebets_v2.read_api import service
from ullebets_v2.storage.collections import RAW_INCIDENTS, RAW_SHOTMAPS

SHOT = ("isHome", "shotType", "goalType", "situation", "bodyPart", "time", "addedTime", "xg", "playerCoordinates.x", "playerCoordinates.y",
        "player.shortName", "player.name")
CARD = ("incidentType", "incidentClass", "isHome", "time", "addedTime", "rescinded", "player.shortName", "player.name")


def _payload(database: Any, collection: str, match_key: str, kind: str, fields: tuple[str, ...]) -> list[dict[str, Any]]:
    """The longest stored answer. An older one can have been fetched before everything was in."""
    rows = service._find_rows(database, collection, {"match_key": match_key},
                              projection={"_id": 0, **{f"payload.{field}": 1 for field in fields}, **{f"payload.{kind}.{field}": 1 for field in fields}})
    found = [p.get(kind) if isinstance(p, dict) else p for p in (row.get("payload") for row in rows)]
    return max((p for p in found if isinstance(p, list)), key=len, default=[])


def _event(row: dict[str, Any]) -> dict[str, Any]:
    player = row.get("player") or {}
    return {"home": row["isHome"], "minute": row["time"], "added": row.get("addedTime"), "player": player.get("shortName") or player.get("name")}


def read_match_shots(database: Any, match_key: str) -> dict[str, Any]:
    shots = []
    for row in _payload(database, RAW_SHOTMAPS, match_key, "shotmap", SHOT):
        place = row.get("playerCoordinates") or {}
        if not isinstance(row.get("isHome"), bool) or None in (row.get("time"), place.get("x"), place.get("y")):
            continue
        shots.append({**_event(row), "kind": "own" if row.get("goalType") == "own" else row.get("shotType"), "situation": row.get("situation"),
                      "head": row.get("bodyPart") == "head", "x": place["x"], "y": place["y"],
                      "xg": None if row.get("xg") is None else round(row["xg"], 3)})
    shots.sort(key=lambda s: (s["minute"], s["added"] or 0))
    reds = [_event(row) for row in _payload(database, RAW_INCIDENTS, match_key, "incidents", CARD)
            if row.get("incidentType") == "card" and row.get("incidentClass") in ("red", "yellowRed") and not row.get("rescinded")
            and isinstance(row.get("isHome"), bool) and (row.get("time") or 0) > 0]  # The source gives a card outside playing time a minute below zero.
    return {"shots": shots, "redCards": reds}


def complete(found: dict[str, Any], result: dict[str, Any] | None) -> dict[str, Any] | None:
    """Only a map with every goal of the final score is shown. One fetched during the match lacks some."""
    goals = Counter(s["home"] for s in found["shots"] if s["kind"] in ("goal", "own"))
    if not found["shots"] or result is None or (goals[True], goals[False]) != (result.get("home_score"), result.get("away_score")):
        return None
    return found
