"""The last results of both teams with what the chances were worth, their earlier meetings and their places in the table."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from ullebets_v2.read_api import service
from ullebets_v2.storage.collections import FIXTURES_CANONICAL, MATCH_RESULTS_CANONICAL, MATCH_STATS_CANONICAL
from ullebets_v2.support.tables import read_league_table

LAST = 5
STOPPED = ["canceled", "cancelled", "abandoned"]


def _row(result: dict[str, Any], team_key: str, chances: dict[tuple[str, str], float]) -> dict[str, Any]:
    side, other = ("home", "away") if result["home_team_key"] == team_key else ("away", "home")
    key = result["match_key"]
    worth = chances.get((key, side)), chances.get((key, other))
    return {
        "matchKey": key, "startTime": result["start_time"], "atHome": side == "home",
        "opponentKey": result[f"{other}_team_key"], "opponentName": result[f"{other}_team_name"],
        "scored": result[f"{side}_score"], "conceded": result[f"{other}_score"],
        "expectedScored": worth[0] if None not in worth else None, "expectedConceded": worth[1] if None not in worth else None,
    }


def read_recent(database: Any, home_key: str, away_key: str, before: datetime) -> dict[str, Any]:
    keys = [home_key, away_key]
    found = list(database[MATCH_RESULTS_CANONICAL].find(
        {"$or": [{"home_team_key": {"$in": keys}}, {"away_team_key": {"$in": keys}}], "start_time": {"$lt": before}},
        {"_id": 0, "match_key": 1, "start_time": 1, "home_team_key": 1, "away_team_key": 1, "home_team_name": 1, "away_team_name": 1,
         "home_score": 1, "away_score": 1}))
    found = sorted((r for r in found if r.get("home_score") is not None and r.get("away_score") is not None),
                   key=lambda r: r["start_time"], reverse=True)
    stopped = set(database[FIXTURES_CANONICAL].distinct(
        "match_key", {"match_key": {"$in": [r["match_key"] for r in found]}, "status_type": {"$in": STOPPED}})) if found else set()
    found = [r for r in found if r["match_key"] not in stopped]
    played = {key: [r for r in found if key in (r["home_team_key"], r["away_team_key"])][:LAST] for key in keys}
    meetings = [r for r in found if {r["home_team_key"], r["away_team_key"]} == set(keys)][:LAST]
    shown = {r["match_key"] for rows in (*played.values(), meetings) for r in rows}
    chances = {(r["match_key"], r["scope"]): float(r["actual_value"]) for r in database[MATCH_STATS_CANONICAL].find(
        {"match_key": {"$in": sorted(shown)}, "stat_key": "expectedGoals", "period": "ALL", "scope": {"$in": ["home", "away"]}},
        {"_id": 0, "match_key": 1, "scope": 1, "actual_value": 1}) if r.get("actual_value") is not None} if shown else {}
    return {"home": [_row(r, home_key, chances) for r in played[home_key]], "away": [_row(r, away_key, chances) for r in played[away_key]],
            "meetings": [_row(r, home_key, chances) for r in meetings]}


def read_context(database: Any, match: dict[str, Any], start: datetime | None, upcoming: bool) -> dict[str, Any] | None:
    home, away = match.get("homeTeamKey"), match.get("awayTeamKey")
    if not home or not away or start is None:
        return None
    read = service._together(
        recent=lambda: read_recent(database, home, away, start),
        # The table is the one of today, so an older match gets none.
        table=lambda: read_league_table(database, match["leagueKey"]) if upcoming and match.get("leagueKey") else None,
    )
    rows = {row["teamKey"]: row for row in (read["table"] or {"rows": []})["rows"]}
    places = {side: {"position": rows[key]["position"], "points": rows[key]["points"]} if key in rows else None for side, key in (("home", home), ("away", away))}
    return service._iso({**read["recent"], "places": places})
