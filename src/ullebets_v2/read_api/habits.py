"""Team habits and shooters for every team, for the statistics page."""
from __future__ import annotations

from typing import Any

from ullebets_v2.read_api import service
from ullebets_v2.storage.collections import SUPPORT_LEAGUES, SUPPORT_TEAMS, TEAMPROFILES
from ullebets_v2.teamprofiles.leagues import compare


def _league_habits(database: Any, league_key: str, cutoff: str) -> list[dict[str, Any]]:
    # "current" profiles sort after every date, so the upper limit leaves them out. Profiles are rebuilt daily: look at
    # the last weeks first, because reading every saved day of a league takes seconds.
    query = {"league_key": league_key, "profile_date": {"$lte": cutoff}}
    newest: list[dict[str, Any]] = []
    recent = {**service._since({}, cutoff)["profile_date"], **query["profile_date"]}
    for wanted in ({**query, "profile_date": recent}, query):
        newest = service._find_rows(database, TEAMPROFILES, wanted, projection={"_id": 0, "profile_date": 1},
                                    sort=[("league_key", -1), ("profile_date", -1)], limit=1)
        if newest:
            break
    if not newest:
        return []
    return service._find_rows(
        database, TEAMPROFILES,
        {"league_key": league_key, "profile_date": newest[0]["profile_date"], "match_type": "home"},
        projection={"_id": 0, "team_key": 1, "league_key": 1, "profile_date": 1, "meta.lagnamn": 1, "specials.habits": 1})


def read_habits(database: Any) -> dict[str, Any]:
    leagues = service._find_rows(database, SUPPORT_LEAGUES, {}, projection={"_id": 0, "league_key": 1, "league_name": 1})
    keys = sorted(str(row["league_key"]) for row in leagues)
    cutoff = service._product_date()
    read = service._together(
        teams=lambda: service._find_rows(database, SUPPORT_TEAMS, {}, projection={"_id": 0, "team_key": 1, "team_name": 1}),
        **{f"league:{key}": (lambda key=key: _league_habits(database, key, cutoff)) for key in keys},
    )
    names = {str(row.get("team_key")): row.get("team_name") for row in read["teams"]}
    rows = []
    numbers: dict[str, dict[str, Any]] = {}
    for key in keys:
        for row in read[f"league:{key}"]:
            habits = (row.get("specials") or {}).get("habits")
            # A team without a rank has left the league; its old habits help nobody.
            if not habits or not any("rank" in trait for trait in habits["traits"].values()):
                continue
            # The same league block sits with every team; it is sent once.
            habits = dict(habits)
            if league := habits.pop("league", None):
                numbers.setdefault(key, league)
            team = str(row["team_key"])
            rows.append({"teamKey": team, "teamName": names.get(team) or (row.get("meta") or {}).get("lagnamn"),
                         "leagueKey": key, "profileDate": row["profile_date"], "habits": habits})
    compared = compare(numbers)
    return {"leagues": [{"leagueKey": row["league_key"], "leagueName": row.get("league_name"), "numbers": compared.get(str(row["league_key"]))}
                        for row in sorted(leagues, key=lambda row: str(row.get("league_name")))], "teams": rows}
