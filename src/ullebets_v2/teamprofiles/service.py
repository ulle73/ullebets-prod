from __future__ import annotations

from collections import defaultdict
from datetime import UTC, date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from ullebets_v2.jobs.job_runs import build_job_run_finished_update, build_job_run_started_doc
from ullebets_v2.settlement.common import result_is_finished
from ullebets_v2.support.schemas import build_support_documents
from ullebets_v2.teamprofiles.habits import _active_teams, add_new_starters, build_team_habits
from ullebets_v2.teamprofiles.persistence import persist_teamprofile_records
from ullebets_v2.teamprofiles.places import places
from ullebets_v2.teamprofiles.players import load_player_stats, new_starters, player_counts
from ullebets_v2.teamprofiles.reports import (
    build_teamprofile_audit_rows,
    build_teamprofile_health_rows,
    build_teamprofile_parity_rows,
)
from ullebets_v2.teamprofiles.specials import (
    _arrify_incidents,
    _arrify_shotmap,
    assign_special_ranks,
    build_raw_payload_lookups,
    compute_profile_specials,
    compute_specials_league_average,
)


PERIODS = ("ALL", "1ST", "2ND")
MATCH_KEY_QUERY_BATCH_SIZE = 50
STOPPED = ("canceled", "cancelled", "abandoned")


def utc_now() -> datetime:
    return datetime.now(tz=UTC)


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    return datetime.strptime(value, "%Y-%m-%d").date()


def _safe_timestamp(result_row: dict[str, Any]) -> int | None:
    start_time = result_row.get("start_time")
    if isinstance(start_time, datetime):
        return int(start_time.timestamp())
    parsed = _parse_date(result_row.get("source_date"))
    if parsed is None:
        return None
    return int(datetime(parsed.year, parsed.month, parsed.day, tzinfo=UTC).timestamp())


def _include_result_row(result_row: dict[str, Any], profile_date: str | None) -> bool:
    if not result_is_finished(result_row):
        return False
    if profile_date is None:
        return True
    kickoff = result_row.get("start_time")
    if isinstance(kickoff, datetime):
        kickoff = kickoff if kickoff.tzinfo else kickoff.replace(tzinfo=UTC)
        if kickoff.astimezone(ZoneInfo("Europe/Stockholm")).date().isoformat() >= profile_date:
            return False
    row_date = result_row.get("source_date")
    return bool(row_date and row_date < profile_date)


def _ensure_period_node(container: dict[str, Any], section: str, stat_key: str, period: str) -> dict[str, Any]:
    section_node = container.setdefault(section, {})
    stat_node = section_node.setdefault(stat_key, {})
    return stat_node.setdefault(period, {})


def _team_identity(result_row: dict[str, Any], side: str) -> tuple[str, str | None, str | None]:
    return (
        str(result_row.get(f"{side}_team_key") or ""),
        result_row.get(f"{side}_team_name"),
        result_row.get(f"{side}_team_id"),
    )


def _add_comparison(profiles: list[dict[str, Any]], counts: dict[tuple[str, str], dict[tuple[str, str, str], int]], active: set[str]) -> None:
    """What to compare two teams on: the level at the venue in the league now, plus how far the team lies above it in all its matches.

    On later matches this was closer than the team's own average at the venue for all 19 numbers tried
    (scripts/offline_v2/test_comparison_matches.py). It lies beside `statistics`, which is input to the trained model.
    """
    values = {(str(p["team_key"]), p["match_type"], group, stat, period): float(node["value"])
              for p in profiles for group in ("for", "against") for stat, periods in p["statistics"][group].items()
              for period, node in periods.items() if isinstance(node.get("value"), (int, float))}
    levels: dict[tuple[str, ...], list[float]] = defaultdict(list)
    for (team, *place), value in values.items():
        if team in active:
            levels[tuple(place)].append(value)
    level = {place: sum(found) / len(found) for place, found in levels.items()}
    above: dict[tuple[str, ...], dict[str, float]] = defaultdict(dict)
    for team, group, stat, period in {(team, *what) for team, _, *what in values}:
        sides = [(values[team, side, group, stat, period] - level[side, group, stat, period], counts[team, side][group, stat, period])
                 for side in ("home", "away") if (team, side, group, stat, period) in values and (side, group, stat, period) in level]
        if sides:
            above[group, stat, period][team] = sum(gap * count for gap, count in sides) / sum(count for _, count in sides)
    rank = {place: places({team: gap for team, gap in gaps.items() if team in active}) for place, gaps in above.items()}
    for profile in profiles:
        team, side = str(profile["team_key"]), profile["match_type"]
        comparison: dict[str, Any] = {"for": {}, "against": {}}
        for (group, stat, period), gaps in above.items():
            if team in gaps and (side, group, stat, period) in level:
                base = level[side, group, stat, period]
                node = {"value": max(base + gaps[team], 0.0), "leagueAverage": base}
                if team in active:
                    node["rank"] = rank[group, stat, period][team]
                comparison[group].setdefault(stat, {})[period] = node
        profile["comparison"] = comparison


def build_teamprofile_docs(
    *,
    match_stats_canonical: list[dict[str, Any]],
    match_results_canonical: list[dict[str, Any]],
    raw_incidents: list[dict[str, Any]],
    raw_shotmaps: list[dict[str, Any]],
    support_docs: dict[str, Any],
    raw_player_stats: list[dict[str, Any]] | None = None,
    profile_date: str | None = None,
    generated_at: datetime | None = None,
) -> list[dict[str, Any]]:
    captured_at = generated_at or utc_now()
    support_teams = {str(team["team_key"]): team for team in support_docs.get("teams", [])}
    support_leagues = {str(league["league_key"]): league for league in support_docs.get("leagues", [])}
    incidents_by_match, shotmaps_by_match = build_raw_payload_lookups(
        raw_incidents=raw_incidents,
        raw_shotmaps=raw_shotmaps,
    )

    filtered_results = [row for row in match_results_canonical if _include_result_row(row, profile_date)]
    if not filtered_results:
        return []
    result_match_keys = {
        str(row["match_key"])
        for row in filtered_results
        if row.get("match_key") is not None
    }

    stats_lookup: dict[tuple[str, str, str, str], float] = {}
    stat_periods_by_match: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for row in match_stats_canonical:
        match_key = str(row.get("match_key") or "")
        stat_key = str(row.get("stat_key") or "")
        period = str(row.get("period") or "")
        scope = str(row.get("scope") or "")
        if not match_key or not stat_key or scope not in {"home", "away"}:
            continue
        if match_key not in result_match_keys:
            continue
        value = row.get("actual_value")
        if not isinstance(value, (int, float)):
            continue
        stats_lookup[(match_key, stat_key, period, scope)] = float(value)
        stat_periods_by_match[match_key].add((stat_key, period))

    profile_states: dict[tuple[str, str], dict[str, Any]] = {}
    for result_row in filtered_results:
        match_key = str(result_row.get("match_key") or "")
        source_match_id = result_row.get("source_match_id")
        league_key = str(result_row.get("league_key") or "unknown-league")
        league_doc = support_leagues.get(league_key, {})
        timestamp = _safe_timestamp(result_row)
        for side, opponent in (("home", "away"), ("away", "home")):
            team_key, result_team_name, result_team_id = _team_identity(result_row, side)
            if not team_key:
                continue
            state = profile_states.setdefault(
                (team_key, side),
                {
                    "team_key": team_key,
                    "match_type": side,
                    "league_key": league_key,
                    "team_name": support_teams.get(team_key, {}).get("team_name") or result_team_name,
                    "team_id": support_teams.get(team_key, {}).get("team_id") or result_team_id,
                    "league_name": league_doc.get("league_name") or result_row.get("league_name"),
                    "league_id": league_doc.get("league_id"),
                    "games": [],
                    "statistics": {"for": {}, "against": {}, "leagueAverage": {"for": {}, "against": {}}},
                    "accumulators": {
                        "for": defaultdict(lambda: defaultdict(list)),
                        "against": defaultdict(lambda: defaultdict(list)),
                    },
                    "history": defaultdict(lambda: defaultdict(list)),
                },
            )
            state["games"].append(
                {
                    "matchId": source_match_id,
                    "match_key": match_key,
                    "date": result_row.get("source_date"),
                    "timestamp": timestamp,
                    "opp": result_row.get(f"{opponent}_team_name"),
                    "opponent_team_key": result_row.get(f"{opponent}_team_key"),
                }
            )
            side_scope = side
            opponent_scope = opponent
            for stat_key, period in sorted(stat_periods_by_match.get(match_key, set())):
                for_value = stats_lookup.get((match_key, stat_key, period, side_scope))
                against_value = stats_lookup.get((match_key, stat_key, period, opponent_scope))
                if isinstance(for_value, (int, float)):
                    state["accumulators"]["for"][stat_key][period].append(float(for_value))
                if isinstance(against_value, (int, float)):
                    state["accumulators"]["against"][stat_key][period].append(float(against_value))
                if isinstance(for_value, (int, float)) and isinstance(against_value, (int, float)):
                    history_item = {
                        "matchId": source_match_id,
                        "date": result_row.get("source_date"),
                        "timestamp": timestamp,
                        "opp": result_row.get(f"{opponent}_team_name"),
                        "val": float(for_value),
                        "oppVal": float(against_value),
                    }
                    state["history"][stat_key][period].append(history_item)

    counts: dict[tuple[str, str], dict[tuple[str, str, str], int]] = defaultdict(dict)
    profile_docs: list[dict[str, Any]] = []
    for (team_key, match_type), state in sorted(profile_states.items()):
        statistics = state["statistics"]
        stat_keys = sorted(
            {
                *state["accumulators"]["for"].keys(),
                *state["accumulators"]["against"].keys(),
            }
        )
        for stat_key in stat_keys:
            for period in PERIODS:
                for_values = state["accumulators"]["for"][stat_key].get(period, [])
                against_values = state["accumulators"]["against"][stat_key].get(period, [])
                if for_values:
                    node = _ensure_period_node(statistics, "for", stat_key, period)
                    node["value"] = sum(for_values) / len(for_values)
                    counts[str(team_key), match_type]["for", stat_key, period] = len(for_values)
                if against_values:
                    node = _ensure_period_node(statistics, "against", stat_key, period)
                    node["value"] = sum(against_values) / len(against_values)
                    counts[str(team_key), match_type]["against", stat_key, period] = len(against_values)
                history_rows = sorted(
                    state["history"][stat_key].get(period, []),
                    key=lambda row: row.get("timestamp") or 0,
                    reverse=True,
                )
                if history_rows:
                    if "value" in _ensure_period_node(statistics, "for", stat_key, period):
                        _ensure_period_node(statistics, "for", stat_key, period)["history"] = history_rows
                    if "value" in _ensure_period_node(statistics, "against", stat_key, period):
                        _ensure_period_node(statistics, "against", stat_key, period)["history"] = history_rows

        games = sorted(state["games"], key=lambda row: row.get("timestamp") or 0, reverse=True)
        latest_saved_at = None
        if games and games[0].get("date"):
            latest_saved_at = games[0]["date"]
        profile_doc = {
            "profile_key": f"{profile_date or 'current'}|{team_key}|{match_type}",
            "team_key": team_key,
            "league_key": state["league_key"],
            "match_type": match_type,
            "profile_date": profile_date or "current",
            "generated_at": captured_at,
            "games": games,
            "statistics": statistics,
            "specials": compute_profile_specials(
                games=games,
                match_type=match_type,
                incidents_by_match=incidents_by_match,
                shotmaps_by_match=shotmaps_by_match,
            ),
            "behaviour": {},
            "meta": {
                "lagnamn": state["team_name"],
                "lagId": state["team_id"],
                "leagueName": state["league_name"],
                "leagueKey": state["league_key"],
                "ligaId": state["league_id"],
                "matchType": match_type,
                "leagueTeamCount": sum(1 for row in support_docs.get("teams", []) if row.get("league_key") == state["league_key"]),
                "savedAt": latest_saved_at,
            },
        }
        profile_docs.append(profile_doc)

    profiles_by_league_and_type: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in profile_docs:
        profiles_by_league_and_type[(str(row.get("league_key")), str(row.get("match_type")))].append(row)

    results_by_league: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in sorted(filtered_results, key=lambda row: _safe_timestamp(row) or 0):
        results_by_league[str(row.get("league_key") or "unknown-league")].append(row)

    for (league_key, _), league_profiles in profiles_by_league_and_type.items():
        # Relegated teams keep a profile, but have no place among the teams that play in the league now.
        active = _active_teams(results_by_league.get(league_key, []))
        current = [profile for profile in league_profiles if str(profile.get("team_key")) in active]
        stat_group_keys = {"for", "against"}
        stat_keys = sorted(
            {
                stat_key
                for profile in league_profiles
                for group in stat_group_keys
                for stat_key in profile.get("statistics", {}).get(group, {}).keys()
            }
        )
        for stat_group in stat_group_keys:
            for stat_key in stat_keys:
                for period in PERIODS:
                    values: list[tuple[int, float]] = []
                    for index, profile in enumerate(league_profiles):
                        value = (
                            profile.get("statistics", {})
                            .get(stat_group, {})
                            .get(stat_key, {})
                            .get(period, {})
                            .get("value")
                        )
                        if isinstance(value, (int, float)):
                            values.append((index, float(value)))
                    if values:
                        average_value = sum(value for _, value in values) / len(values)
                        for profile in league_profiles:
                            _ensure_period_node(profile["statistics"]["leagueAverage"], stat_group, stat_key, period)["value"] = average_value
                        for rank, (index, _) in enumerate(sorted(values, key=lambda row: row[1], reverse=True), start=1):
                            _ensure_period_node(league_profiles[index]["statistics"], stat_group, stat_key, period)["rank"] = rank
                        # `rank` is input to the trained model and stays as it is. `leagueRank` is the one to show.
                        now = {index: value for index, value in values if str(league_profiles[index].get("team_key")) in active}
                        for index, place in places(now).items():
                            _ensure_period_node(league_profiles[index]["statistics"], stat_group, stat_key, period)["leagueRank"] = place
        assign_special_ranks(current)
        specials_league_average = compute_specials_league_average(league_profiles)
        for profile in league_profiles:
            profile["specials"]["leagueAverage"] = specials_league_average

    for league_key, rows in results_by_league.items():
        in_league = [profile for profile in profile_docs if str(profile.get("league_key")) == league_key]
        _add_comparison(in_league, counts, set(_active_teams(rows)))

    shots_by_match = {key: _arrify_shotmap(payload) for key, payload in shotmaps_by_match.items()}
    goals_by_match = {key: _arrify_incidents(payload) for key, payload in incidents_by_match.items()}
    habits = {
        league_key: build_team_habits(
            results=rows, stats=stats_lookup, shots_by_match=shots_by_match, incidents_by_match=goals_by_match,
        )
        for league_key, rows in results_by_league.items()
    }
    if raw_player_stats:
        for league_key, rows in results_by_league.items():
            for team_key, players in player_counts(rows, raw_player_stats).items():
                if team_key in habits[league_key]:
                    habits[league_key][team_key]["players"] = players
            add_new_starters(habits[league_key], rows, new_starters(rows, raw_player_stats))
    for profile in profile_docs:
        # Habits cover home and away matches together, so both profiles of a team carry the same block.
        profile["specials"]["habits"] = habits.get(str(profile["league_key"]), {}).get(str(profile["team_key"]))

    return sorted(profile_docs, key=lambda row: (row["league_key"], row["team_key"], row["match_type"]))


def load_canonical_rows(
    database: Any,
    *,
    profile_date: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    result_query: dict[str, Any] = {}
    if profile_date is not None:
        result_query["source_date"] = {"$lt": profile_date}
    results = list(
        database["match_results_canonical"].find(
            result_query,
            projection={
                "_id": 0,
                "match_key": 1,
                "source_match_id": 1,
                "source_date": 1,
                "home_score": 1,
                "away_score": 1,
                "start_time": 1,
                "league_key": 1,
                "league_name": 1,
                "home_team_key": 1,
                "home_team_name": 1,
                "home_team_id": 1,
                "away_team_key": 1,
                "away_team_name": 1,
                "away_team_id": 1,
            },
        )
    )
    # Keep the local guard so a permissive database substitute cannot include future matches.
    results = [row for row in results if _include_result_row(row, profile_date)]
    # A match stopped after a few minutes can hold a score and counts, but they are not those of a whole match.
    stopped = {row["match_key"] for row in database["fixtures_canonical"].find(
        {"status_type": {"$in": list(STOPPED)}}, projection={"_id": 0, "match_key": 1, "status_type": 1}) if row.get("status_type") in STOPPED}
    results = [row for row in results if row.get("match_key") not in stopped]
    match_keys = sorted({str(row["match_key"]) for row in results if row.get("match_key") is not None})
    if not match_keys:
        return [], [], [], []

    def load_by_match_key_batches(
        collection_name: str,
        projection: dict[str, int],
    ) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for offset in range(0, len(match_keys), MATCH_KEY_QUERY_BATCH_SIZE):
            batch = match_keys[offset : offset + MATCH_KEY_QUERY_BATCH_SIZE]
            rows.extend(
                database[collection_name].find(
                    {"match_key": {"$in": batch}},
                    projection=projection,
                )
            )
        return rows

    stats = load_by_match_key_batches(
        "match_stats_canonical",
        {
            "_id": 0,
            "match_key": 1,
            "stat_key": 1,
            "period": 1,
            "scope": 1,
            "actual_value": 1,
        },
    )
    raw_incidents = load_by_match_key_batches(
        "raw_incidents",
        {"_id": 0, "match_key": 1, "payload": 1},
    )
    raw_shotmaps = load_by_match_key_batches(
        "raw_shotmaps",
        {"_id": 0, "match_key": 1, "payload": 1},
    )
    return stats, results, raw_incidents, raw_shotmaps


def run_teamprofile_build(
    *,
    source_workflow: str,
    support_docs: dict[str, Any],
    match_stats_canonical: list[dict[str, Any]] | None = None,
    match_results_canonical: list[dict[str, Any]] | None = None,
    raw_incidents: list[dict[str, Any]] | None = None,
    raw_shotmaps: list[dict[str, Any]] | None = None,
    profile_date: str | None = None,
    database: Any | None = None,
    dry_run: bool = False,
    generated_at: datetime | None = None,
) -> dict[str, Any]:
    captured_at = generated_at or utc_now()
    stats_rows = match_stats_canonical
    result_rows = match_results_canonical
    incident_rows = raw_incidents
    shotmap_rows = raw_shotmaps
    player_rows: list[dict[str, Any]] = []
    if stats_rows is None or result_rows is None or incident_rows is None or shotmap_rows is None:
        if database is None:
            stats_rows = stats_rows or []
            result_rows = result_rows or []
            incident_rows = incident_rows or []
            shotmap_rows = shotmap_rows or []
        else:
            loaded_stats, loaded_results, loaded_incidents, loaded_shotmaps = load_canonical_rows(
                database,
                profile_date=profile_date,
            )
            stats_rows = loaded_stats if stats_rows is None else stats_rows
            result_rows = loaded_results if result_rows is None else result_rows
            incident_rows = loaded_incidents if incident_rows is None else incident_rows
            shotmap_rows = loaded_shotmaps if shotmap_rows is None else shotmap_rows
            player_rows = load_player_stats(database, {str(row["match_key"]) for row in result_rows if row.get("match_key") is not None})

    profile_docs = build_teamprofile_docs(
        match_stats_canonical=stats_rows or [],
        match_results_canonical=result_rows or [],
        raw_incidents=incident_rows or [],
        raw_shotmaps=shotmap_rows or [],
        raw_player_stats=player_rows,
        support_docs=support_docs,
        profile_date=profile_date,
        generated_at=captured_at,
    )
    report_date = profile_date or captured_at.date().isoformat()
    parity_rows = build_teamprofile_parity_rows(
        source_workflow=source_workflow,
        match_results_canonical=result_rows or [],
        profile_docs=profile_docs,
        report_date=report_date,
    )
    audit_rows = build_teamprofile_audit_rows(
        source_workflow=source_workflow,
        match_results_canonical=result_rows or [],
        profile_docs=profile_docs,
        report_date=report_date,
    )
    health_rows = build_teamprofile_health_rows(
        profile_docs=profile_docs,
        report_date=report_date,
    )

    summary: dict[str, Any] = {
        "job": "build_teamprofiles",
        "generated_at": captured_at.isoformat(),
        "profile_date": profile_date,
        "match_results": len(result_rows or []),
        "match_stats": len(stats_rows or []),
        "raw_incidents": len(incident_rows or []),
        "raw_shotmaps": len(shotmap_rows or []),
        "raw_player_stats": len(player_rows),
        "teamprofiles": len(profile_docs),
        "parity_reports": len(parity_rows),
        "audit_reports": len(audit_rows),
        "health_reports": len(health_rows),
        "parity_status_counts": {
            status: sum(1 for row in parity_rows if row["parity_status"] == status)
            for status in sorted({row["parity_status"] for row in parity_rows})
        },
        "audit_status_counts": {
            status: sum(1 for row in audit_rows if row["status"] == status)
            for status in sorted({row["status"] for row in audit_rows})
        },
        "health_status_counts": {
            status: sum(1 for row in health_rows if row["status"] == status)
            for status in sorted({row["status"] for row in health_rows})
        },
        "profile_docs": profile_docs,
    }
    if dry_run:
        return summary
    if database is None:
        raise RuntimeError("database is required when dry_run is False.")

    run_doc = build_job_run_started_doc(
        job_name="build_teamprofiles",
        source_workflow=source_workflow,
        target_window={
            "profile_date": profile_date,
            "match_result_count": len(result_rows or []),
        },
        job_args={"dry_run": False},
    )
    database["job_runs"].insert_one(run_doc)
    job_metrics = {key: value for key, value in summary.items() if key != "profile_docs"}
    try:
        persistence_metrics = persist_teamprofile_records(
            database,
            profile_docs=profile_docs,
            parity_rows=parity_rows,
            audit_rows=audit_rows,
            health_rows=health_rows,
            replace_profile_date=profile_date or "current",
        )
        database["job_runs"].update_one(
            {"run_id": run_doc["run_id"]},
            build_job_run_finished_update(
                status="succeeded",
                metrics={**persistence_metrics, **job_metrics},
            ),
        )
    except Exception as exc:
        database["job_runs"].update_one(
            {"run_id": run_doc["run_id"]},
            build_job_run_finished_update(
                status="failed",
                metrics=job_metrics,
                error={"type": type(exc).__name__, "message": str(exc)},
            ),
        )
        raise
    return summary
