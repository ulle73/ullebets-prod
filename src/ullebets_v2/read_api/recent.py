"""The last results of both teams with what the chances were worth, their earlier meetings, their places in the table and the goals of the season."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from ullebets_v2.read_api import service
from ullebets_v2.read_api.match_shots import read_team_shots
from ullebets_v2.storage.collections import FIXTURES_CANONICAL, MATCH_RESULTS_CANONICAL, MATCH_STATS_CANONICAL
from ullebets_v2.support.tables import read_league_table

LAST = 5
SHOT_MATCHES = 10
STOPPED = ["canceled", "cancelled", "abandoned"]
FEWEST = 5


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


def _results(database: Any, keys: list[str], before: datetime) -> list[dict[str, Any]]:
    """Played matches of the teams, newest first."""
    found = list(database[MATCH_RESULTS_CANONICAL].find(
        {"$or": [{"home_team_key": {"$in": keys}}, {"away_team_key": {"$in": keys}}], "start_time": {"$lt": before}},
        {"_id": 0, "match_key": 1, "start_time": 1, "home_team_key": 1, "away_team_key": 1, "home_team_name": 1, "away_team_name": 1,
         "home_score": 1, "away_score": 1}))
    found = sorted((r for r in found if r.get("home_score") is not None and r.get("away_score") is not None),
                   key=lambda r: r["start_time"], reverse=True)
    stopped = set(database[FIXTURES_CANONICAL].distinct(
        "match_key", {"match_key": {"$in": [r["match_key"] for r in found]}, "status_type": {"$in": STOPPED}})) if found else set()
    return [r for r in found if r["match_key"] not in stopped]


def _chances(database: Any, results: list[dict[str, Any]]) -> dict[tuple[str, str], float]:
    shown = {r["match_key"] for r in results}
    return {(r["match_key"], r["scope"]): float(r["actual_value"]) for r in database[MATCH_STATS_CANONICAL].find(
        {"match_key": {"$in": sorted(shown)}, "stat_key": "expectedGoals", "period": "ALL", "scope": {"$in": ["home", "away"]}},
        {"_id": 0, "match_key": 1, "scope": 1, "actual_value": 1}) if r.get("actual_value") is not None} if shown else {}


def read_recent(database: Any, home_key: str, away_key: str, before: datetime) -> dict[str, Any]:
    keys = [home_key, away_key]
    found = _results(database, keys, before)
    played = {key: [r for r in found if key in (r["home_team_key"], r["away_team_key"])][:LAST] for key in keys}
    meetings = [r for r in found if {r["home_team_key"], r["away_team_key"]} == set(keys)][:LAST]
    chances = _chances(database, [r for rows in (*played.values(), meetings) for r in rows])
    return {"home": [_row(r, home_key, chances) for r in played[home_key]], "away": [_row(r, away_key, chances) for r in played[away_key]],
            "meetings": [_row(r, home_key, chances) for r in meetings]}


def _goal_counts(scores: list[tuple[int, int]]) -> dict[str, int]:
    """How many matches had this. The team's own goals stand first."""
    totals = [mine + other for mine, other in scores]
    return {"matches": len(scores), **{f"over{line}5": sum(total > line for total in totals) for line in (1, 2, 3)},
            "both": sum(mine > 0 and other > 0 for mine, other in scores),
            "clean": sum(other == 0 for _, other in scores), "blank": sum(mine == 0 for mine, _ in scores)}


def read_season_goals(database: Any, league_key: str | None, teams: dict[str, str], before: datetime, season: Any = None) -> dict[str, Any] | None:
    """How often the teams' matches this season had many goals, goals at both ends and a clean sheet, beside the league.

    What has happened, not a forecast: scripts/offline_v2/test_goal_shares.py found no share that foretells the next match."""
    if league_key and season is None:
        latest = database[FIXTURES_CANONICAL].find_one({"league_key": league_key, "season_id": {"$ne": None}, "start_time": {"$lt": before}},
                                                       {"_id": 0, "season_id": 1}, sort=[("start_time", -1)])
        season = (latest or {}).get("season_id")
    if not league_key or season is None:
        return None
    keys = [f["match_key"] for f in database[FIXTURES_CANONICAL].find({"league_key": league_key, "season_id": season}, {"_id": 0, "match_key": 1, "status_type": 1})
            if f.get("status_type") not in STOPPED]
    played = [r for r in database[MATCH_RESULTS_CANONICAL].find(
        {"match_key": {"$in": keys}}, {"_id": 0, "start_time": 1, "home_team_key": 1, "away_team_key": 1, "home_score": 1, "away_score": 1})
        if r.get("home_score") is not None and r.get("away_score") is not None and r["start_time"] < before]
    out: dict[str, Any] = {}
    for name, team in teams.items():
        home = [(r["home_score"], r["away_score"]) for r in played if r["home_team_key"] == team]
        away = [(r["away_score"], r["home_score"]) for r in played if r["away_team_key"] == team]
        out[name] = {"all": _goal_counts(home + away), "home": _goal_counts(home), "away": _goal_counts(away)} if len(home + away) >= FEWEST else None
    # Each match counts once from either side, so that a clean sheet is per team here too.
    league = _goal_counts([pair for r in played for pair in ((r["home_score"], r["away_score"]), (r["away_score"], r["home_score"]))])
    return {**out, "league": league} if any(out.values()) else None


def read_context(database: Any, fixture: dict[str, Any], upcoming: bool) -> dict[str, Any] | None:
    home, away, start = fixture.get("home_team_key"), fixture.get("away_team_key"), fixture.get("start_time")
    if not home or not away or start is None:
        return None
    read = service._together(
        recent=lambda: read_recent(database, home, away, start),
        goals=lambda: read_season_goals(database, fixture.get("league_key"), {"home": home, "away": away}, start, fixture.get("season_id")),
        # The table is the one of today, so an older match gets none.
        table=lambda: read_league_table(database, fixture["league_key"]) if upcoming and fixture.get("league_key") else None,
    )
    rows = {row["teamKey"]: row for row in (read["table"] or {"rows": []})["rows"]}
    places = {side: {"position": rows[key]["position"], "points": rows[key]["points"]} if key in rows else None for side, key in (("home", home), ("away", away))}
    return service._iso({**read["recent"], "places": places, "goals": read["goals"]})


def read_team_context(database: Any, team_key: str, league_key: str | None) -> dict[str, Any]:
    read = service._together(
        results=lambda: _results(database, [team_key], service.utc_now()),
        table=lambda: read_league_table(database, league_key) if league_key else None,
        goals=lambda: read_season_goals(database, league_key, {"team": team_key}, service.utc_now()),
    )
    latest = read["results"][:LAST]
    more = service._together(chances=lambda: _chances(database, latest), shots=lambda: read_team_shots(database, read["results"][:SHOT_MATCHES], team_key))
    rows = (read["table"] or {"rows": []})["rows"]
    place = next(({"position": row["position"], "points": row["points"], "teams": len(rows)} for row in rows if row["teamKey"] == team_key), None)
    return service._iso({"recent": [_row(r, team_key, more["chances"]) for r in latest], "place": place, "goals": read["goals"], "shots": more["shots"]})
