from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any
import json

from ullebets_v1.registry.stats import get_stat_definition
from ullebets_v2.fixtures.replay import build_support_lookup, canonical_json_hash, parse_iso_datetime
from ullebets_v2.settlement.cards import add_zero_stats, attach_booked_cards


STAT_KEY_ALIASES = {
    "totalShotsOnGoal": "totalShots",
}


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _extract_matches(payload: dict[str, Any]) -> list[dict[str, Any]] | None:
    full = payload.get("full") if isinstance(payload.get("full"), list) else payload.get("matches")
    return full if isinstance(full, list) else None


def infer_source_role(filename: str) -> str | None:
    lowered = filename.lower()
    if lowered.endswith("_home_match_stats.json"):
        return "home"
    if lowered.endswith("_away_match_stats.json"):
        return "away"
    return None


def build_teamstats_source_rows(
    source_dir: Path,
    *,
    source_files: set[str] | None = None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    paths = (
        [source_dir / name for name in sorted(source_files)]
        if source_files
        else sorted(source_dir.glob("*.json"))
    )
    for path in paths:
        if not path.exists() or path.suffix.lower() != ".json":
            continue
        payload = load_json(path)
        matches = _extract_matches(payload)
        if matches is None:
            continue
        rows.append(
            {
                "source_file": path.name,
                "source_path": str(path),
                "source_role": infer_source_role(path.name),
                "matches": matches,
            }
        )
    return rows


def build_teamstats_source_rows_from_database(
    database: Any,
    *,
    collection_name: str = "teamstats",
    dates: list[str] | None = None,
    source_files: set[str] | None = None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    projection = {"_id": 0, "full": 1, "matches": 1, "_importMeta": 1}
    query_clauses: list[dict[str, Any]] = []
    if dates:
        allowed_dates = [str(value) for value in dates if str(value).strip()]
        if allowed_dates:
            query_clauses.append(
                {
                    "$or": [
                        {"full.date": {"$in": allowed_dates}},
                        {"matches.date": {"$in": allowed_dates}},
                        {"date": {"$in": allowed_dates}},
                    ]
                }
            )
    if source_files:
        query_clauses.append({"_importMeta.sourceFile": {"$in": sorted(source_files)}})
    if not query_clauses:
        query: dict[str, Any] = {}
    elif len(query_clauses) == 1:
        query = query_clauses[0]
    else:
        query = {"$and": query_clauses}

    allowed_dates_set = {str(value) for value in dates or [] if str(value).strip()}
    for index, payload in enumerate(database[collection_name].find(query, projection=projection)):
        matches = _extract_matches(payload)
        if matches is None:
            continue
        if allowed_dates_set:
            matches = [match for match in matches if str(match.get("date") or "").strip() in allowed_dates_set]
            if not matches:
                continue
        import_meta = payload.get("_importMeta") if isinstance(payload.get("_importMeta"), dict) else {}
        source_file = str(import_meta.get("sourceFile") or f"teamstats_doc_{index}.json")
        source_role = str(import_meta.get("teamRole") or "").lower()
        if source_role not in {"home", "away"}:
            source_role = infer_source_role(source_file)
        rows.append(
            {
                "source_file": source_file,
                "source_path": f"mongodb:{collection_name}:{source_file}",
                "source_role": source_role,
                "matches": matches,
            }
        )
    rows.sort(key=lambda row: (str(row["source_file"]), str(row["source_path"])))
    return rows


def normalize_stat_key(stat_key: str | None) -> str | None:
    if not stat_key:
        return None
    return STAT_KEY_ALIASES.get(stat_key, stat_key)


def supports_total_scope(stat_key: str) -> bool:
    definition = get_stat_definition(stat_key)
    return bool(definition and definition.settlement_supported)


def _build_match_key(match: dict[str, Any]) -> tuple[str, str | None]:
    source_match_id = match.get("matchId") or match.get("id") or match.get("eventId")
    if source_match_id is not None:
        return f"sofascore:{source_match_id}", str(source_match_id)
    fallback = "|".join(
        [
            str(match.get("date") or ""),
            str(match.get("homeTeamId") or match.get("homeTeamName") or ""),
            str(match.get("awayTeamId") or match.get("awayTeamName") or ""),
            str(match.get("timestamp") or ""),
        ]
    )
    return f"match:{fallback}", None


def _resolve_match_context(match: dict[str, Any], support_lookup) -> dict[str, Any]:
    explicit_home_team_key = match.get("homeTeamKey") or match.get("home_team_key")
    explicit_away_team_key = match.get("awayTeamKey") or match.get("away_team_key")
    explicit_league_key = match.get("leagueKey") or match.get("league_key")
    explicit_mapping_confidence = match.get("mappingConfidence") or match.get("mapping_confidence")

    home_team = support_lookup.teams_by_id.get(str(match.get("homeTeamId"))) if match.get("homeTeamId") is not None else None
    away_team = support_lookup.teams_by_id.get(str(match.get("awayTeamId"))) if match.get("awayTeamId") is not None else None

    home_team_key = str(explicit_home_team_key or (home_team["team_key"] if home_team else f"unknown:{match.get('homeTeamId')}"))
    away_team_key = str(explicit_away_team_key or (away_team["team_key"] if away_team else f"unknown:{match.get('awayTeamId')}"))

    if explicit_league_key:
        league_key = str(explicit_league_key)
        mapping_confidence = str(explicit_mapping_confidence or "fixture_context")
    elif home_team and away_team and home_team.get("league_key") == away_team.get("league_key"):
        league_key = home_team["league_key"]
        mapping_confidence = "exact_support_ids"
    elif home_team or away_team:
        league_key = (home_team or away_team)["league_key"]
        mapping_confidence = "partial_support_ids"
    else:
        league_key = "unknown-league"
        mapping_confidence = "unmatched"
    return {
        "league_key": league_key,
        "home_team_key": home_team_key,
        "away_team_key": away_team_key,
        "mapping_confidence": mapping_confidence,
    }


def _raw_doc_key(source_file: str, match_key: str, artifact_type: str) -> str:
    return canonical_json_hash(
        {
            "source_file": source_file,
            "match_key": match_key,
            "artifact_type": artifact_type,
        }
    )


def _get_raw_source_meta(match: dict[str, Any], artifact_field: str) -> dict[str, Any]:
    raw_sources = match.get("_rawSources")
    if not isinstance(raw_sources, dict):
        return {}
    artifact_meta = raw_sources.get(artifact_field)
    return artifact_meta if isinstance(artifact_meta, dict) else {}


def _build_raw_artifact_doc(
    *,
    match: dict[str, Any],
    source_file: str,
    source_role: str | None,
    match_key: str,
    source_match_id: str | None,
    source_date: str,
    fetched_at: datetime,
    artifact_field: str,
    artifact_type: str,
    payload: Any,
) -> dict[str, Any]:
    meta = _get_raw_source_meta(match, artifact_field)
    payload_hash = canonical_json_hash(payload)
    if meta.get("payload_hash") and meta["payload_hash"] != payload_hash:
        raise ValueError(f"Raw {artifact_type} payload changed after capture for {match_key}")
    doc = {
        "raw_key": str(meta.get("raw_key") or _raw_doc_key(source_file, match_key, artifact_type)),
        "match_key": match_key,
        "source_match_id": source_match_id,
        "source_date": source_date,
        "source_file": source_file,
        "source_role": source_role,
        "fetched_at": meta.get("fetched_at") or fetched_at,
        "payload_hash": payload_hash,
        "payload": payload,
    }
    optional_fields = (
        "source_name",
        "source_provider",
        "source_url",
        "source_endpoint",
        "api_key_slot",
        "http_status",
        "source_status",
    )
    for field in optional_fields:
        if field in meta:
            doc[field] = meta[field]
    return doc


def _iter_stat_rows(match: dict[str, Any], match_key: str, context: dict[str, Any]) -> list[dict[str, Any]]:
    return iter_stat_rows_from_statistics_payload(
        statistics_payload=match.get("matchDetails"),
        match_key=match_key,
        context=context,
    )


def iter_stat_rows_from_statistics_payload(
    *,
    statistics_payload: Any,
    match_key: str,
    context: dict[str, Any],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not isinstance(statistics_payload, dict):
        return rows
    statistics = statistics_payload.get("statistics", [])
    if not isinstance(statistics, list):
        return rows

    for period_entry in statistics:
        period = period_entry.get("period")
        groups = period_entry.get("groups", [])
        if not isinstance(groups, list):
            continue
        for group in groups:
            items = group.get("statisticsItems", [])
            if not isinstance(items, list):
                continue
            for item in items:
                canonical_stat_key = normalize_stat_key(item.get("key"))
                if canonical_stat_key is None:
                    continue
                home_value = item.get("homeValue")
                away_value = item.get("awayValue")
                if isinstance(home_value, (int, float)):
                    rows.append(
                        {
                            "match_key": match_key,
                            "source_match_id": context["source_match_id"],
                            "source_date": context["source_date"],
                            "league_key": context["league_key"],
                            "home_team_key": context["home_team_key"],
                            "away_team_key": context["away_team_key"],
                            "stat_key": canonical_stat_key,
                            "period": period,
                            "scope": "home",
                            "actual_value": home_value,
                            "mapping_confidence": context["mapping_confidence"],
                        }
                    )
                if isinstance(away_value, (int, float)):
                    rows.append(
                        {
                            "match_key": match_key,
                            "source_match_id": context["source_match_id"],
                            "source_date": context["source_date"],
                            "league_key": context["league_key"],
                            "home_team_key": context["home_team_key"],
                            "away_team_key": context["away_team_key"],
                            "stat_key": canonical_stat_key,
                            "period": period,
                            "scope": "away",
                            "actual_value": away_value,
                            "mapping_confidence": context["mapping_confidence"],
                        }
                    )
                if (
                    supports_total_scope(canonical_stat_key)
                    and isinstance(home_value, (int, float))
                    and isinstance(away_value, (int, float))
                ):
                    rows.append(
                        {
                            "match_key": match_key,
                            "source_match_id": context["source_match_id"],
                            "source_date": context["source_date"],
                            "league_key": context["league_key"],
                            "home_team_key": context["home_team_key"],
                            "away_team_key": context["away_team_key"],
                            "stat_key": canonical_stat_key,
                            "period": period,
                            "scope": "all",
                            "actual_value": home_value + away_value,
                            "mapping_confidence": context["mapping_confidence"],
                        }
                    )
    return rows


def build_match_enrichment_documents(
    *,
    source_rows: list[dict[str, Any]],
    support_docs: dict[str, Any],
) -> dict[str, list[dict[str, Any]]]:
    support_lookup = build_support_lookup(support_docs)
    support_leagues = {str(league["league_key"]): league for league in support_docs.get("leagues", [])}
    raw_match_statistics: list[dict[str, Any]] = []
    raw_incidents: list[dict[str, Any]] = []
    raw_shotmaps: list[dict[str, Any]] = []
    raw_results: list[dict[str, Any]] = []
    match_results_by_key: dict[str, dict[str, Any]] = {}
    fixtures_by_key: dict[str, dict[str, Any]] = {}
    match_stats_by_key: dict[tuple[str, str, str, str], dict[str, Any]] = {}

    for source_row in source_rows:
        source_file = source_row["source_file"]
        for match in source_row["matches"]:
            match_key, source_match_id = _build_match_key(match)
            source_date = str(match.get("date") or "")
            fetched_at = parse_iso_datetime(match.get("savedAt"))
            context = _resolve_match_context(match, support_lookup)
            league_doc = support_leagues.get(str(context["league_key"]), {})
            start_timestamp = match.get("timestamp")
            start_time = datetime.fromtimestamp(int(start_timestamp), tz=UTC) if start_timestamp else None
            fixture_doc = {
                "match_key": match_key,
                "source_match_id": source_match_id,
                "source_date": source_date,
                "start_time": start_time,
                "league_key": context["league_key"],
                "league_id": league_doc.get("league_id"),
                "league_name": league_doc.get("league_name"),
                "home_team_key": context["home_team_key"],
                "away_team_key": context["away_team_key"],
                "home_team_name": match.get("homeTeamName"),
                "away_team_name": match.get("awayTeamName"),
                "mapping_confidence": context["mapping_confidence"],
                "fetched_at": fetched_at,
            }
            existing_fixture = fixtures_by_key.get(match_key)
            if existing_fixture is None or fetched_at >= existing_fixture["fetched_at"]:
                fixtures_by_key[match_key] = fixture_doc
            result_doc = {
                "match_key": match_key,
                "source_match_id": source_match_id,
                "source_date": source_date,
                "fetched_at": fetched_at,
                "start_time": start_time,
                "league_key": context["league_key"],
                "home_team_key": context["home_team_key"],
                "away_team_key": context["away_team_key"],
                "home_team_name": match.get("homeTeamName"),
                "away_team_name": match.get("awayTeamName"),
                "home_score": match.get("homeScore"),
                "away_score": match.get("awayScore"),
                "mapping_confidence": context["mapping_confidence"],
                "has_match_details": isinstance(match.get("matchDetails"), dict),
                "has_incidents": match.get("incidents") is not None,
                "has_shotmap": match.get("shotmap") is not None,
            }
            existing_result = match_results_by_key.get(match_key)
            if existing_result is None or fetched_at >= existing_result["fetched_at"]:
                match_results_by_key[match_key] = result_doc

            if isinstance(match.get("matchDetails"), dict):
                raw_match_statistics.append(
                    _build_raw_artifact_doc(
                        match=match,
                        source_file=source_file,
                        source_role=source_row["source_role"],
                        match_key=match_key,
                        source_match_id=source_match_id,
                        source_date=source_date,
                        fetched_at=fetched_at,
                        artifact_field="matchDetails",
                        artifact_type="match_statistics",
                        payload=match["matchDetails"],
                    )
                )
                for stat_row in _iter_stat_rows(
                    match,
                    match_key,
                    {
                        **context,
                        "source_match_id": source_match_id,
                        "source_date": source_date,
                    },
                ):
                    stat_key = (
                        stat_row["match_key"],
                        stat_row["stat_key"],
                        stat_row["period"],
                        stat_row["scope"],
                    )
                    match_stats_by_key[stat_key] = stat_row

            if match.get("incidents") is not None:
                raw_incidents.append(
                    _build_raw_artifact_doc(
                        match=match,
                        source_file=source_file,
                        source_role=source_row["source_role"],
                        match_key=match_key,
                        source_match_id=source_match_id,
                        source_date=source_date,
                        fetched_at=fetched_at,
                        artifact_field="incidents",
                        artifact_type="incidents",
                        payload=match["incidents"],
                    )
                )

            if match.get("shotmap") is not None:
                raw_shotmaps.append(
                    _build_raw_artifact_doc(
                        match=match,
                        source_file=source_file,
                        source_role=source_row["source_role"],
                        match_key=match_key,
                        source_match_id=source_match_id,
                        source_date=source_date,
                        fetched_at=fetched_at,
                        artifact_field="shotmap",
                        artifact_type="shotmap",
                        payload=match["shotmap"],
                    )
                )

            score = {"homeScore": match.get("homeScore"), "awayScore": match.get("awayScore")}
            result = _build_raw_artifact_doc(
                match=match,
                source_file=source_file,
                source_role=source_row["source_role"],
                match_key=match_key,
                source_match_id=source_match_id,
                source_date=source_date,
                fetched_at=fetched_at,
                artifact_field="result",
                artifact_type="result",
                payload=match.get("_resultPayload", score),
            )
            if "_resultPayload" in match:
                # Resolved scores may also use incident or fixture fallbacks.
                result["resolved_score"] = score
            raw_results.append(result)

    match_results = list(match_results_by_key.values())
    match_results.sort(key=lambda row: (row["source_date"], row["match_key"]))
    fixtures_canonical = list(fixtures_by_key.values())
    fixtures_canonical.sort(key=lambda row: (row["source_date"], row["match_key"]))
    match_stats_canonical = list(match_stats_by_key.values())
    add_zero_stats(match_stats_canonical, raw_incidents)
    attach_booked_cards(match_stats_canonical, raw_incidents)
    match_stats_canonical.sort(
        key=lambda row: (row["match_key"], row["stat_key"], row["period"], row["scope"])
    )

    return {
        "raw_match_statistics": raw_match_statistics,
        "raw_incidents": raw_incidents,
        "raw_shotmaps": raw_shotmaps,
        "raw_results": raw_results,
        "match_results": match_results,
        "fixtures_canonical": fixtures_canonical,
        "match_stats_canonical": match_stats_canonical,
    }
