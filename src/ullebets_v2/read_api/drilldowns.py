from __future__ import annotations

from typing import Any

from ullebets_v2.read_api import service
from ullebets_v2.read_api.recent import read_context, read_team_context
from ullebets_v2.support.tables import read_league_table
from ullebets_v2.storage.collections import (
    FIXTURES_CANONICAL,
    FORWARD_BETS,
    FORWARD_RESULTS,
    MATCH_RESULTS_CANONICAL,
)


# What the league page can rank by. The profiles hold four times as many, which made the answer 3 MB.
LEAGUE_STATS = frozenset({
    "totalShots", "shotsOnGoal", "cornerKicks", "yellowCards", "freeKicks", "fouls", "totalTackle", "offsides", "goalKicks", "throwIns",
})


def _latest_current_profiles(database: Any, league_key: str) -> list[dict[str, Any]]:
    return service._latest_profiles(database, {"league_key": league_key}, cutoff=service._product_date())


def _league_stat_rows(profiles: list[dict[str, Any]], team_names: dict[str, str]) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    for profile in profiles:
        team_key = str(profile.get("team_key") or "")
        if team_key not in team_names:
            continue  # relegated
        context = str(profile.get("match_type") or "")
        statistics = profile.get("statistics") if isinstance(profile.get("statistics"), dict) else {}
        league_average = statistics.get("leagueAverage") if isinstance(statistics.get("leagueAverage"), dict) else {}
        for orientation in ("for", "against"):
            stat_map = statistics.get(orientation) if isinstance(statistics.get(orientation), dict) else {}
            average_map = league_average.get(orientation) if isinstance(league_average.get(orientation), dict) else {}
            for stat_key, periods in stat_map.items():
                if stat_key not in LEAGUE_STATS or not isinstance(periods, dict):
                    continue
                for period, node in periods.items():
                    if not isinstance(node, dict) or node.get("value") is None:
                        continue
                    average_node = average_map.get(stat_key, {}).get(period, {}) if isinstance(average_map.get(stat_key), dict) else {}
                    output.append({
                        "teamKey": team_key,
                        "teamName": team_names.get(team_key) or profile.get("meta", {}).get("lagnamn") or team_key,
                        "context": context,
                        "orientation": orientation,
                        "statKey": stat_key,
                        "period": period,
                        "value": node.get("value"),
                        "rank": node.get("rank"),
                        "leagueAverage": average_node.get("value") if isinstance(average_node, dict) else None,
                    })
    return output


def read_league(database: Any, league_key: str) -> dict[str, Any] | None:
    read = service._together(
        payload=lambda: service.read_league(database, league_key),
        profiles=lambda: _latest_current_profiles(database, league_key),
        table=lambda: read_league_table(database, league_key),
    )
    payload = read["payload"]
    if payload is None:
        return None
    team_names = {str(row.get("teamKey")): str(row.get("teamName") or row.get("teamKey")) for row in payload["teams"]}
    return {**payload, "statRows": _league_stat_rows(read["profiles"], team_names), "table": service._iso(read["table"])}


def _fixture_by_source_match_id(database: Any, match_ids: list[Any]) -> dict[str, dict[str, Any]]:
    values = [value for value in match_ids if value is not None]
    if not values:
        return {}
    rows = service._find_rows(database, FIXTURES_CANONICAL, {"source_match_id": {"$in": values}})
    return {str(row.get("source_match_id")): row for row in rows if row.get("source_match_id") is not None}


def _results_by_match_key(database: Any, match_keys: list[str]) -> dict[str, dict[str, Any]]:
    return service._latest_results(database, match_keys)


def _enrich_profile_games(database: Any, team_key: str, context: dict[str, Any] | None) -> dict[str, Any] | None:
    if context is None:
        return None
    games = list(context.get("games") or [])
    fixtures = _fixture_by_source_match_id(database, [game.get("matchId") for game in games if not game.get("matchKey")])
    known = [str(game["matchKey"]) for game in games if game.get("matchKey")]
    result_map = _results_by_match_key(database, known + [str(row.get("match_key")) for row in fixtures.values() if row.get("match_key")])
    enriched: list[dict[str, Any]] = []
    for game in games:
        fixture = fixtures.get(str(game.get("matchId")))
        if fixture is None:
            result = result_map.get(str(game.get("matchKey"))) or {}
            enriched.append({**game, "homeScore": result.get("home_score"), "awayScore": result.get("away_score")})
            continue
        is_home = str(fixture.get("home_team_key") or "") == team_key
        opponent_key = fixture.get("away_team_key") if is_home else fixture.get("home_team_key")
        opponent_name = fixture.get("away_team_name") if is_home else fixture.get("home_team_name")
        match_key = str(fixture.get("match_key") or "")
        result = result_map.get(match_key)
        enriched.append({
            **game,
            "matchKey": match_key or game.get("matchKey"),
            "opponentTeamKey": opponent_key,
            "opponentName": opponent_name or game.get("opponentName"),
            "homeScore": result.get("home_score") if result else None,
            "awayScore": result.get("away_score") if result else None,
        })
    return {**context, "games": enriched}


def read_team(database: Any, team_key: str) -> dict[str, Any] | None:
    payload = service.read_team(database, team_key)
    if payload is None:
        return None
    league_key = (payload["league"] or {}).get("leagueKey")
    read = service._together(context=lambda: read_team_context(database, team_key, league_key), **{
        side: (lambda side=side: _enrich_profile_games(database, team_key, payload["contexts"].get(side))) for side in ("home", "away")})
    return {**payload, "contexts": {side: read[side] for side in ("home", "away")}, "context": read["context"]}


def _selection_row(row: dict[str, Any], fixture: dict[str, Any]) -> dict[str, Any]:
    selected_odds = row.get("selected_odds") if row.get("selected_odds") is not None else row.get("saved_odds")
    return {
        "selectionKey": row.get("selection_key") or row.get("prediction_key"),
        "predictionKey": row.get("prediction_key"),
        "matchKey": row.get("match_key"),
        "leagueKey": fixture.get("league_key"),
        "leagueName": fixture.get("league_name") or row.get("league_name"),
        "homeTeamKey": fixture.get("home_team_key"),
        "awayTeamKey": fixture.get("away_team_key"),
        "homeTeamName": fixture.get("home_team_name") or row.get("home_team_name"),
        "awayTeamName": fixture.get("away_team_name") or row.get("away_team_name"),
        "statKey": row.get("stat_key"), "period": row.get("period"), "scope": row.get("scope"), "direction": row.get("direction"),
        "lineValue": row.get("line_value"), "selectedOdds": selected_odds,
        "predictedWinProbability": row.get("predicted_win_probability"), "expectedRoiUnits": row.get("expected_roi_units"),
        "modelId": row.get("model_id"), "modelStatus": row.get("model_status"), "policyId": row.get("selection_policy_id"),
        "policyStatus": row.get("selection_policy_status"), "snapshotKey": row.get("snapshot_key"), "offerKey": row.get("offer_key"),
        "oddsSnapshotTime": service._iso(row.get("odds_snapshot_time")), "predictionCreatedAt": service._iso(row.get("prediction_created_at")),
        "matchStartTime": service._iso(row.get("match_start_time")), "validForForwardEvaluation": row.get("valid_for_forward_evaluation"),
        "invalidForModel": bool(row.get("invalid_for_model")),
    }


def read_match_detail(database: Any, match_key: str) -> dict[str, Any] | None:
    payload = service.read_match_detail(database, match_key)
    if payload is None:
        return None
    fixture = database[FIXTURES_CANONICAL].find_one({"match_key": match_key}, projection={"_id": 0}) or {}
    read = service._together(
        selections=lambda: service._find_rows(database, FORWARD_BETS, {"match_key": match_key}, sort=[("prediction_created_at", 1)]),
        results=lambda: service._find_rows(database, FORWARD_RESULTS, {"match_key": match_key}, sort=[("refreshed_at", 1)]),
        context=lambda: read_context(database, payload["match"], fixture.get("start_time"), service._is_upcoming_fixture(fixture, service.utc_now())),
    )
    return {
        **payload,
        "forwardSelections": [_selection_row(row, fixture) for row in read["selections"]],
        "forwardResults": [service._result_read_model(row, fixture) for row in read["results"]],
        "context": read["context"],
    }
