"""Every shot of a finished match, and where the shots of a team came from in its last matches."""
from __future__ import annotations

from collections import Counter
from typing import Any

from ullebets_v2.read_api import service
from ullebets_v2.storage.collections import RAW_INCIDENTS, RAW_SHOTMAPS

SHOT = ("isHome", "shotType", "goalType", "situation", "bodyPart", "time", "addedTime", "xg", "playerCoordinates.x", "playerCoordinates.y",
        "player.shortName", "player.name")
TEAM_SHOT = ("isHome", "shotType", "goalType", "situation", "time", "xg", "playerCoordinates.x", "playerCoordinates.y")
CARD = ("incidentType", "incidentClass", "isHome", "time", "addedTime", "rescinded", "player.shortName", "player.name")

# A single match says little about where a team shoots from.
LEAST_MAPS = 5


def _payloads(database: Any, collection: str, match_keys: list[str], kind: str, fields: tuple[str, ...]) -> dict[str, list[dict[str, Any]]]:
    """The longest stored answer of each match. An older one can have been fetched before everything was in."""
    longest: dict[str, list[dict[str, Any]]] = {}
    for row in service._find_rows(database, collection, {"match_key": {"$in": match_keys}}, projection={
            "_id": 0, "match_key": 1, **{f"payload.{field}": 1 for field in fields}, **{f"payload.{kind}.{field}": 1 for field in fields}}):
        payload = row.get("payload")
        found = payload.get(kind) if isinstance(payload, dict) else payload
        if isinstance(found, list) and len(found) > len(longest.get(row["match_key"], [])):
            longest[row["match_key"]] = found
    return longest


def _place(row: dict[str, Any]) -> tuple[float, float] | None:
    spot = row.get("playerCoordinates") or {}
    known = isinstance(row.get("isHome"), bool) and None not in (row.get("time"), spot.get("x"), spot.get("y"))
    return (spot["x"], spot["y"]) if known else None


def _kind(row: dict[str, Any]) -> Any:
    return "own" if row.get("goalType") == "own" else row.get("shotType")


def _event(row: dict[str, Any]) -> dict[str, Any]:
    player = row.get("player") or {}
    return {"home": row["isHome"], "minute": row["time"], "added": row.get("addedTime"), "player": player.get("shortName") or player.get("name")}


def read_match_shots(database: Any, match_key: str) -> dict[str, Any]:
    shots = []
    for row in _payloads(database, RAW_SHOTMAPS, [match_key], "shotmap", SHOT).get(match_key, []):
        place = _place(row)
        if place is None:
            continue
        shots.append({**_event(row), "kind": _kind(row), "situation": row.get("situation"),
                      "head": row.get("bodyPart") == "head", "x": place[0], "y": place[1],
                      "xg": None if row.get("xg") is None else round(row["xg"], 3)})
    shots.sort(key=lambda s: (s["minute"], s["added"] or 0))
    reds = [_event(row) for row in _payloads(database, RAW_INCIDENTS, [match_key], "incidents", CARD).get(match_key, [])
            if row.get("incidentType") == "card" and row.get("incidentClass") in ("red", "yellowRed") and not row.get("rescinded")
            and isinstance(row.get("isHome"), bool) and (row.get("time") or 0) > 0]  # The source gives a card outside playing time a minute below zero.
    return {"shots": shots, "redCards": reds}


def complete(found: dict[str, Any], result: dict[str, Any] | None) -> dict[str, Any] | None:
    """Only a map with every goal of the final score is shown. One fetched during the match lacks some."""
    goals = Counter(s["home"] for s in found["shots"] if s["kind"] in ("goal", "own"))
    if not found["shots"] or result is None or (goals[True], goals[False]) != (result.get("home_score"), result.get("away_score")):
        return None
    return found


def read_team_shots(database: Any, results: list[dict[str, Any]], team_key: str) -> dict[str, Any] | None:
    """Own and given away shots of the newest matches with a whole map. Penalties and own goals say nothing about where a team shoots from."""
    maps = _payloads(database, RAW_SHOTMAPS, [str(r["match_key"]) for r in results], "shotmap", TEAM_SHOT)
    out: dict[str, Any] = {"matches": 0, "own": [], "against": []}
    for result in results:
        placed = [(row, place) for row in maps.get(str(result["match_key"]), []) if (place := _place(row))]
        if complete({"shots": [{"home": row["isHome"], "kind": _kind(row)} for row, _ in placed]}, result) is None:
            continue
        out["matches"] += 1
        home = result.get("home_team_key") == team_key
        for row, place in placed:
            if _kind(row) != "own" and row.get("situation") != "penalty":
                out["own" if row["isHome"] is home else "against"].append(
                    {"x": place[0], "y": place[1], "kind": _kind(row), "xg": None if row.get("xg") is None else round(row["xg"], 2)})
    return out if out["matches"] >= LEAST_MAPS else None
