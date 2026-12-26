"""Starting lineups and referee of one match, as captured before kickoff."""
from __future__ import annotations

from collections import Counter
from statistics import mean
from typing import Any

from ullebets_v2.read_api import service
from ullebets_v2.storage.collections import RAW_LINEUPS, RAW_MATCH_DETAILS

# Fewer matches than this says little about a referee, and fewer referees than this little about a country.
GAMES, PEERS = 50, 10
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
    own = _career(referee)
    peers = [row["yellowPerGame"] for row in read_referees(database)["referees"] if row["country"] == own["country"]]
    # Referees in Spain give far more cards than those in England, so only the same country is compared, and only when there are enough of them.
    usual = round(mean(peers), 2) if own["yellowPerGame"] is not None and len(peers) >= PEERS else None
    return {**own, "peers": {"referees": len(peers), "yellowPerGame": usual} if usual else None}


def _career(referee: dict[str, Any]) -> dict[str, Any]:
    games = referee.get("games") or None
    rate = lambda *names: round(sum(referee[n] for n in names) / games, 2) if games and all(referee.get(n) is not None for n in names) else None  # noqa: E731
    # A second yellow and a straight red both send a player off.
    return {"name": referee["name"], "country": (referee.get("country") or {}).get("name"), "games": games,
            "yellowPerGame": rate("yellowCards"), "redPerGame": rate("redCards", "yellowRedCards")}


def read_referees(database: Any) -> dict[str, Any]:
    """Every referee named before one of our matches, with career counts from the newest of them. Most cards first."""
    newest: dict[Any, dict[str, Any]] = {}
    matches: Counter[Any] = Counter()
    for row in service._find_rows(database, RAW_MATCH_DETAILS, {}, projection={
            "_id": 0, "fetched_at": 1, **{f"referee.{k}": 1 for k in ("id", "name", "country.name", "games", "yellowCards", "redCards", "yellowRedCards")}}, sort=[("fetched_at", 1)]):
        referee = row.get("referee") or {}
        if referee.get("name"):
            key = referee.get("id") or referee["name"]
            newest[key] = referee
            matches[key] += 1
    found = [{**_career(referee), "matches": matches[key]} for key, referee in newest.items()]
    return {"referees": sorted((row for row in found if row["yellowPerGame"] is not None and row["games"] >= GAMES), key=lambda row: -row["yellowPerGame"])}
