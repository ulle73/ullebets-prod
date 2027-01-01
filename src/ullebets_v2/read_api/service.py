from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from typing import Any, Callable
from zoneinfo import ZoneInfo

from ullebets_v2.forward_exposures import (
    accepted_clv_checkpoint,
    canonicalize_forward_bet_docs,
    forward_selection_family,
    group_forward_observation_docs,
    is_accepted_clv,
)
from ullebets_v2.ev_model.count_bet_rules import MODELS, final_decisions, repeated
from ullebets_v2.ev_model.support import classify_v6_market_support
from ullebets_v2.matchups.service import build_matchups_score_docs, select_latest_profiles
from ullebets_v2.matchup_evaluation.metrics import build_matchup_evaluation_summary
from ullebets_v2.settlement.common import result_is_finished
from ullebets_v2.odds.market_evidence import excluded_market
from ullebets_v2.read_api.backtest import read_backtest
from ullebets_v2.read_api.bet_builder import line_values
from ullebets_v2.storage.collections import (
    AUDIT_REPORTS,
    COUNT_TIPS,
    EV_MODEL_SCORES,
    FORMULA_OBSERVATIONS,
    FORMULA_RESULTS,
    FIXTURES_CANONICAL,
    FORWARD_BETS,
    FORWARD_RESULTS,
    HEALTH_REPORTS,
    JOB_RUNS,
    MARKET_OFFERS,
    MARKET_SNAPSHOTS,
    MATCH_RESULTS_CANONICAL,
    MATCH_STATS_CANONICAL,
    MATCHUPS_LEAGUE_AVG,
    MATCHUPS_SCORE,
    MATCHUP_OBSERVATIONS,
    MATCHUP_RESULTS,
    SUPPORT_LEAGUES,
    SUPPORT_TEAMS,
    TEAMPROFILES,
)

PRODUCT_TIMEZONE = "Europe/Stockholm"
PRODUCT_TZ = ZoneInfo(PRODUCT_TIMEZONE)
DEFAULT_PAGE_LIMIT = 50
MAX_PAGE_LIMIT = 100
PROFILE_LOOKBACK_DAYS = 14

SENSITIVE_KEY_PARTS = (
    "authorization",
    "credential",
    "password",
    "secret",
    "token",
    "api_key",
    "apikey",
    "connection_string",
    "mongodb_uri",
)


def utc_now() -> datetime:
    return datetime.now(tz=UTC)


def _is_sensitive_key(key: str) -> bool:
    normalized = key.lower()
    return any(part in normalized for part in SENSITIVE_KEY_PARTS)


def _iso(value: Any) -> Any:
    if isinstance(value, datetime):
        normalized = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
        return normalized.astimezone(UTC).isoformat().replace("+00:00", "Z")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {
            str(key): _iso(item)
            for key, item in value.items()
            if key != "_id" and not _is_sensitive_key(str(key))
        }
    if isinstance(value, (list, tuple)):
        return [_iso(item) for item in value]
    return value


def _find_rows(
    database: Any,
    collection_name: str,
    query: dict[str, Any],
    *,
    projection: dict[str, int] | None = None,
    sort: list[tuple[str, int]] | None = None,
    offset: int = 0,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    cursor = database[collection_name].find(query, projection=projection or {"_id": 0})
    if sort:
        cursor = cursor.sort(sort)
    if offset:
        cursor = cursor.skip(offset)
    if limit is not None:
        cursor = cursor.limit(limit)
    if collection_name in (FORWARD_BETS, FORWARD_RESULTS, FORMULA_OBSERVATIONS):
        return [row for row in cursor if not excluded_market(row)]
    return list(cursor)


def _find_optional_rows(database: Any, collection_name: str, query: dict[str, Any]) -> list[dict[str, Any]]:
    try:
        return _find_rows(database, collection_name, query)
    except (KeyError, TypeError):
        return []


def _page_values(limit: int, offset: int) -> tuple[int, int]:
    return max(1, min(int(limit), MAX_PAGE_LIMIT)), max(0, int(offset))


def _product_date(now: datetime | None = None) -> str:
    current = now or utc_now()
    if current.tzinfo is None:
        current = current.replace(tzinfo=UTC)
    return current.astimezone(PRODUCT_TZ).date().isoformat()


def _as_utc(value: Any) -> datetime | None:
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _is_upcoming_fixture(row: dict[str, Any], now: datetime) -> bool:
    start_time = _as_utc(row.get("start_time"))
    return start_time is not None and start_time > now


def _normalize_match_state(status: Any, result: dict[str, Any] | None) -> str:
    normalized = str(status or "").strip().lower().replace("_", "").replace("-", "")
    if normalized in {"postponed", "delayed"}:
        return "postponed"
    if normalized in {"cancelled", "canceled", "abandoned"}:
        return "cancelled"
    # Fixture imports can predate the final result by several hours.
    if result_is_finished(result) or normalized in {"finished", "ended", "closed", "fulltime"}:
        return "finished"
    if normalized in {"notstarted", "scheduled", "prematch"}:
        return "upcoming"
    if normalized in {"live", "inprogress", "started", "firsthalf", "secondhalf", "halftime"}:
        return "live"
    return "unknown"


def _latest_results(database: Any, match_keys: list[str]) -> dict[str, dict[str, Any]]:
    if not match_keys or (isinstance(database, dict) and MATCH_RESULTS_CANONICAL not in database):
        return {}
    rows = _find_rows(
        database,
        MATCH_RESULTS_CANONICAL,
        {"match_key": {"$in": sorted(set(match_keys))}},
        sort=[("fetched_at", 1)],
    )
    return {str(row.get("match_key")): row for row in rows if row.get("match_key")}


def _match_summary(row: dict[str, Any], result: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "matchKey": str(row.get("match_key") or ""),
        "sourceMatchId": row.get("source_match_id"),
        "sourceDate": row.get("source_date"),
        "startTime": _iso(row.get("start_time")),
        "leagueKey": row.get("league_key"),
        "leagueName": row.get("league_name"),
        "homeTeamKey": row.get("home_team_key"),
        "awayTeamKey": row.get("away_team_key"),
        "homeTeamName": row.get("home_team_name"),
        "awayTeamName": row.get("away_team_name"),
        "statusType": row.get("status_type"),
        "state": _normalize_match_state(row.get("status_type"), result),
        "homeScore": result.get("home_score") if result else None,
        "awayScore": result.get("away_score") if result else None,
        "resultFetchedAt": _iso(result.get("fetched_at")) if result else None,
    }


def _fixture_lookup(database: Any, match_keys: list[str]) -> dict[str, dict[str, Any]]:
    if not match_keys:
        return {}
    rows = _find_rows(
        database,
        FIXTURES_CANONICAL,
        {"match_key": {"$in": sorted(set(match_keys))}},
    )
    return {str(row.get("match_key")): row for row in rows if row.get("match_key")}


def read_matches(database: Any, *, match_keys: list[str]) -> dict[str, Any]:
    requested = list(dict.fromkeys(str(value) for value in match_keys if str(value).strip()))
    fixtures = _fixture_lookup(database, requested)
    results = _latest_results(database, requested)
    matches = [
        _match_summary(fixtures[key], results.get(key))
        for key in requested
        if key in fixtures
    ]
    return {"matches": matches}


def read_schedule(database: Any, *, now: datetime | None = None) -> dict[str, Any]:
    """Matches from three days back to a week ahead, with the number of paper bets on each.

    The same bet is often placed several times before a match and by both models. It is one bet here, as on the match page."""
    now = now or utc_now()
    fixtures = _find_rows(database, FIXTURES_CANONICAL,
                          {"start_time": {"$gte": now - timedelta(days=3), "$lte": now + timedelta(days=8)}}, sort=[("start_time", 1)])
    keys = [str(row["match_key"]) for row in fixtures if row.get("match_key")]
    results = _latest_results(database, keys)
    fields = {"_id": 0, "version": 1, "match_key": 1, "stat_key": 1, "stage": 1, "observed_at": 1, "match_start_time": 1, "bet": 1}
    tips = _find_rows(database, COUNT_TIPS, {"version": {"$in": list(MODELS)}, "match_key": {"$in": keys}}, projection=fields) if keys else []
    placed = {(tip["match_key"], tip["stat_key"]) for tip in final_decisions(tips) if tip.get("bet") and not repeated(tip)}
    bets = Counter(match for match, _ in placed)
    return {"matches": [{**_match_summary(row, results.get(str(row.get("match_key")))), "bets": bets.get(row.get("match_key"), 0)}
                        for row in fixtures]}


def _market_bias_profile_summary(value: dict[str, Any]) -> dict[str, Any]:
    return {
        "teamKey": value.get("team_key"),
        "teamName": value.get("team_name"),
        "venueContext": value.get("venue_context"),
        "direction": value.get("direction"),
        "strength": value.get("strength"),
        "sampleSize": value.get("sample_size"),
        "nonPushSampleSize": value.get("non_push_sample_size"),
        "overCount": value.get("over_count"),
        "underCount": value.get("under_count"),
        "pushCount": value.get("push_count"),
        "posteriorOverRate": value.get("posterior_over_rate"),
        "shrunkMeanResidual": value.get("shrunk_mean_residual"),
        "directionConfidence": value.get("direction_confidence"),
        "methodVersion": value.get("method_version"),
    }


def _market_bias_summary(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    profiles = [row for row in value.get("profiles", []) if isinstance(row, dict)]
    if not profiles:
        return None
    profiles.sort(key=lambda row: (0 if row.get("venue_context") == "home" else 1, str(row.get("team_key") or "")))
    return {"scope": value.get("scope"), "profiles": [_market_bias_profile_summary(row) for row in profiles]}


def _legacy_matchup_evaluation(row: dict[str, Any]) -> dict[str, Any] | None:
    status = str(row.get("outcome_status") or "")
    if status not in {"resolved", "pending_result", "missing_actual"}:
        return None
    forecast = row.get("forecast") if isinstance(row.get("forecast"), dict) else {}
    baseline = forecast.get("leagueBaseline")
    actual = row.get("actual_value")
    direction = str(row.get("condition") or "").lower()
    residual = None
    verdict = None
    if status == "resolved" and isinstance(actual, (int, float)) and isinstance(baseline, (int, float)) and direction in {"over", "under"}:
        residual = actual - baseline if direction == "over" else baseline - actual
        verdict = "hit" if residual > 0 else "miss" if residual < 0 else "push"
    return {
        "predictor": {"status": status, "actualValue": actual, "leagueBaseline": baseline, "signedResidual": residual, "verdict": verdict},
        "market": {"eligibility": "legacy_unknown", "line": None, "selectedOdds": None, "verdict": None, "stakeUnits": 0.0, "pnlUnits": 0.0},
        "closing": {"quality": None, "checkpoint": None, "closingOdds": None, "clvPct": None, "beatClosing": None, "oddsHistory": [], "differentLineClose": None},
        "provenance": {"policyVersion": None, "evidenceClass": "legacy_descriptive", "checkpoint": None, "rankingMethod": row.get("ranking_method"), "validForPredictor": False, "selectedDirection": True},
    }


def _matchup_evaluation_summary(observation: dict[str, Any] | None, result: dict[str, Any] | None, *, selected_direction: bool = True) -> dict[str, Any] | None:
    if observation is None:
        return None
    row = result or {}
    if not selected_direction:
        return {
            "predictor": {"status": "not_selected", "actualValue": None, "leagueBaseline": observation.get("league_baseline"), "signedResidual": None, "verdict": None},
            "market": {"eligibility": "not_selected", "line": None, "selectedOdds": None, "verdict": None, "stakeUnits": 0.0, "pnlUnits": 0.0},
            "closing": {"quality": None, "checkpoint": None, "closingOdds": None, "clvPct": None, "beatClosing": None, "oddsHistory": [], "differentLineClose": None},
            "provenance": {"policyVersion": observation.get("policy_version"), "evidenceClass": observation.get("evidence_class") or "forward", "checkpoint": observation.get("checkpoint_label"), "rankingMethod": observation.get("ranking_method"), "validForPredictor": False, "selectedDirection": False},
        }
    return {
        "predictor": {"status": row.get("lifecycle_status") or "open", "actualValue": row.get("actual_value"), "leagueBaseline": observation.get("league_baseline"), "signedResidual": row.get("signed_residual"), "verdict": row.get("predictor_verdict")},
        "market": {"eligibility": observation.get("market_eligibility"), "line": observation.get("line_value"), "selectedOdds": observation.get("selected_odds"), "verdict": row.get("market_verdict"), "stakeUnits": row.get("stake_units"), "pnlUnits": row.get("pnl_units")},
        "closing": {"quality": row.get("closing_quality"), "checkpoint": row.get("closing_snapshot_label"), "closingOdds": row.get("closing_odds"), "clvPct": row.get("clv_pct"), "beatClosing": row.get("beat_closing_line"), "oddsHistory": _iso(row.get("odds_history") or []), "differentLineClose": row.get("different_line_close")},
        "provenance": {"policyVersion": observation.get("policy_version"), "evidenceClass": observation.get("evidence_class") or "forward", "checkpoint": observation.get("checkpoint_label"), "rankingMethod": observation.get("ranking_method"), "validForPredictor": bool(observation.get("valid_for_predictor")), "selectedDirection": True},
    }


def _matchup_summary(row: dict[str, Any], fixture: dict[str, Any] | None = None, evaluation: dict[str, Any] | None = None) -> dict[str, Any]:
    forecast = row.get("forecast") if isinstance(row.get("forecast"), dict) else {}
    return {
        "entryKey": str(row.get("entry_key") or ""),
        "snapshotDate": row.get("snapshot_date"),
        "matchKey": str(row.get("match_key") or ""),
        "leagueKey": row.get("league_key") or (fixture or {}).get("league_key"),
        "leagueName": row.get("league_name") or (fixture or {}).get("league_name"),
        "homeTeamKey": (fixture or {}).get("home_team_key"),
        "awayTeamKey": (fixture or {}).get("away_team_key"),
        "homeTeamName": row.get("home_team_name") or (fixture or {}).get("home_team_name"),
        "awayTeamName": row.get("away_team_name") or (fixture or {}).get("away_team_name"),
        "statKey": row.get("stat_key"),
        "statLabel": row.get("stat_label"),
        "period": row.get("period"),
        "periodLabel": row.get("period_label"),
        "scope": row.get("scope"),
        "condition": str(row.get("condition") or "").upper(),
        "score": row.get("score"),
        "rankPosition": row.get("rank_position"),
        "isTop50": bool(row.get("is_top_50")),
        "rankingMethod": row.get("ranking_method"),
        "rankingWindowMatches": row.get("ranking_window_matches"),
        "rankingRecencyHalfLifeDays": row.get("ranking_recency_half_life_days"),
        "marketBias": _market_bias_summary(row.get("market_bias")),
        "leagueBaseline": forecast.get("leagueBaseline"),
        "evaluation": evaluation if evaluation is not None else _legacy_matchup_evaluation(row),
    }


def read_matchup_evaluation(
    database: Any,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
    league_key: str | None = None,
    stat_key: str | None = None,
    period: str | None = None,
    scope: str | None = None,
    ranking_method: str | None = None,
    evidence_class: str | None = None,
) -> dict[str, Any]:
    if date_from and date_to and date_to < date_from:
        raise ValueError("dateTo must be on or after dateFrom")
    query: dict[str, Any] = {}
    if date_from or date_to:
        date_query: dict[str, str] = {}
        if date_from:
            date_query["$gte"] = date_from
        if date_to:
            date_query["$lte"] = date_to
        query["fixture_date_stockholm"] = date_query
    for field, value in (("league_key", league_key), ("stat_key", stat_key), ("period", period), ("scope", scope), ("ranking_method", ranking_method), ("evidence_class", evidence_class)):
        if value:
            query[field] = value
    rows = _find_rows(database, MATCHUP_RESULTS, query)
    summary = build_matchup_evaluation_summary(rows)
    return {"filters": {"dateFrom": date_from, "dateTo": date_to, "league": league_key, "stat": stat_key, "period": period, "scope": scope, "method": ranking_method, "evidence": evidence_class}, **summary}


def _since(query: dict[str, Any], cutoff: str) -> dict[str, Any]:
    recent = {"profile_date": {"$gte": (date.fromisoformat(cutoff) - timedelta(days=PROFILE_LOOKBACK_DAYS)).isoformat()}}
    if "$or" in query:
        return {**query, "$or": [{**option, **recent} for option in query["$or"]]}
    return {**query, **recent}


def _together(**jobs: Callable[[], Any]) -> dict[str, Any]:
    """Run independent reads side by side: a page waits for its slowest query, not for the sum of them."""
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        waiting = {name: pool.submit(job) for name, job in jobs.items()}
        return {name: job.result() for name, job in waiting.items()}


def _latest_profiles(
    database: Any,
    query: dict[str, Any],
    *,
    cutoff: str,
    include_current: bool = True,
) -> list[dict[str, Any]]:
    """Rank lightweight identities first. Load large statistics only for the chosen rows."""
    def choose(wanted: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
        metadata = _find_rows(database, TEAMPROFILES, wanted, projection={
            "_id": 0, "team_key": 1, "match_type": 1, "profile_date": 1,
            "generated_at": 1, "meta.savedAt": 1,
        })
        if not include_current:
            metadata = [row for row in metadata if row.get("profile_date") != "current"]
        return select_latest_profiles(metadata, cutoff)

    # Profiles are rebuilt daily, so the last weeks nearly always hold the answer ("current" sorts after dates).
    selected = choose(_since(query, cutoff)) if len(cutoff) == 10 else {}
    if len(selected) < len(query.get("$or", [None])):
        selected = choose(query)
    identities = [
        {"team_key": team, "match_type": side, "profile_date": row["profile_date"]}
        for (team, side), row in sorted(selected.items())
    ]
    if not identities:
        return []
    profiles = _find_rows(database, TEAMPROFILES, {"$or": identities})
    return list(select_latest_profiles(profiles, cutoff).values())


def _profiles_for_upcoming_matchups(
    database: Any,
    fixtures: list[dict[str, Any]],
    *,
    now: datetime,
) -> list[dict[str, Any]]:
    contexts = {
        (fixture[f"{side}_team_key"], side)
        for fixture in fixtures for side in ("home", "away")
        if fixture.get(f"{side}_team_key")
    }
    if not contexts:
        return []
    query = {"$or": [{"team_key": team, "match_type": side} for team, side in sorted(contexts)]}
    return _latest_profiles(database, query, cutoff=_product_date(now))


def _load_matchups(
    database: Any,
    fixtures: list[dict[str, Any]],
    source_date: str,
    *,
    now: datetime | None = None,
    rank_limit: int | None = None,
    profiles: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], str]:
    match_keys = [str(row.get("match_key")) for row in fixtures if row.get("match_key")]
    if not match_keys:
        return [], "missing"
    persisted_query = {"snapshot_date": source_date, "match_key": {"$in": match_keys}}
    persisted: list[dict[str, Any]] = []
    if rank_limit is not None:
        persisted = _find_rows(
            database,
            MATCHUPS_SCORE,
            {
                **persisted_query,
                "condition": {"$in": ["over", "under"]},
            },
            sort=[("condition", 1), ("score", -1), ("entry_key", 1)],
        )
        present_conditions = {str(row.get("condition") or "").lower() for row in persisted}
        if present_conditions != {"over", "under"}:
            persisted = []
    if not persisted:
        persisted = _find_rows(database, MATCHUPS_SCORE, persisted_query)
    if persisted:
        return persisted, "persisted"
    captured_at = now or utc_now()
    upcoming_fixtures = [row for row in fixtures if _is_upcoming_fixture(row, captured_at)]
    if not upcoming_fixtures:
        return [], "missing"
    if profiles is None:
        profiles = _profiles_for_upcoming_matchups(database, upcoming_fixtures, now=captured_at)
    if not profiles:
        return [], "missing"
    computed, _ = build_matchups_score_docs(
        target_matches=upcoming_fixtures,
        teamprofile_docs=profiles,
        snapshot_date=source_date,
    )
    return computed, "computed_read_only" if computed else "missing"


def _ranked_matchups(matchup_rows: list[dict[str, Any]], *, limit_per_condition: int) -> list[dict[str, Any]]:
    selected: list[dict[str, Any]] = []
    for condition in ("over", "under"):
        condition_rows = sorted(
            (row for row in matchup_rows if str(row.get("condition") or "").lower() == condition),
            key=lambda row: (-float(row.get("score") or 0), str(row.get("entry_key") or "")),
        )
        for position, row in enumerate(condition_rows[:limit_per_condition], start=1):
            selected.append({**row, "rank_position": position, "is_top_50": position <= 50})
    return selected


def _source_generated_at(rows: list[dict[str, Any]]) -> str | None:
    timestamps = [
        timestamp
        for row in rows
        for timestamp in (
            _as_utc(row.get("captured_at")),
            _as_utc(row.get("updated_at")),
            _as_utc(row.get("fetched_at")),
        )
        if timestamp is not None
    ]
    return _iso(max(timestamps)) if timestamps else _iso(utc_now())


def read_dashboard(
    database: Any,
    *,
    source_date: str | None = None,
    limit_per_condition: int = 20,
    now: datetime | None = None,
) -> dict[str, Any]:
    captured_at = now or utc_now()
    selected_date = source_date or _product_date(captured_at)
    fixtures = _find_rows(
        database,
        FIXTURES_CANONICAL,
        {"fixture_date_stockholm": selected_date},
        sort=[("start_time", 1)],
    )
    match_keys = [str(row.get("match_key")) for row in fixtures if row.get("match_key")]
    results = _latest_results(database, match_keys)
    matchup_rows, matchup_source = _load_matchups(
        database,
        fixtures,
        selected_date,
        now=captured_at,
        rank_limit=limit_per_condition,
    )
    selected_matchups = _ranked_matchups(matchup_rows, limit_per_condition=limit_per_condition)
    fixture_by_key = {str(row.get("match_key")): row for row in fixtures if row.get("match_key")}
    observations = _find_optional_rows(database, MATCHUP_OBSERVATIONS, {"match_key": {"$in": match_keys}}) if match_keys else []
    observation_by_context = {
        tuple(str(row.get(field) or "") for field in ("match_key", "stat_key", "period", "scope")): row
        for row in observations
    }
    observation_keys = [str(row.get("observation_key")) for row in observations if row.get("observation_key")]
    result_by_key = {
        str(row.get("observation_key")): row
        for row in (_find_optional_rows(database, MATCHUP_RESULTS, {"observation_key": {"$in": observation_keys}}) if observation_keys else [])
    }

    def evaluation_for(row: dict[str, Any]) -> dict[str, Any] | None:
        context = tuple(str(row.get(field) or "") for field in ("match_key", "stat_key", "period", "scope"))
        observation = observation_by_context.get(context)
        if observation is None:
            return _legacy_matchup_evaluation(row)
        selected = str(row.get("condition") or "").lower() == str(observation.get("selected_direction") or "").lower()
        return _matchup_evaluation_summary(observation, result_by_key.get(str(observation.get("observation_key"))), selected_direction=selected)
    return {
        "selectedDate": selected_date,
        "timezone": PRODUCT_TIMEZONE,
        "generatedAt": _source_generated_at(fixtures),
        "matches": [_match_summary(row, results.get(str(row.get("match_key")))) for row in fixtures],
        "matchups": [
            _matchup_summary(row, fixture_by_key.get(str(row.get("match_key"))), evaluation_for(row))
            for row in selected_matchups
        ],
        "matchupSource": matchup_source,
    }


def _shown_rank(node: dict[str, Any]) -> Any:
    """The place among the teams in the league now. Older profiles only have the place that counts relegated teams too."""
    return node.get("leagueRank", node.get("rank"))


def _all_matches(home_profile: dict[str, Any], away_profile: dict[str, Any], stat_key: str, period: str) -> dict[str, Any] | None:
    """The same numbers from all matches of the teams. None if any is missing, so that a row never mixes two ways to count."""
    found = {}
    for side, profile in (("home", home_profile), ("away", away_profile)):
        for group in ("for", "against"):
            node = ((profile.get("comparison") or {}).get(group) or {}).get(stat_key, {}).get(period)
            if not node:
                return None
            name = f"{side}{group.capitalize()}"
            found |= {f"{name}Value": node.get("value"), f"{name}Rank": node.get("rank"), f"{name}LeagueAverage": node.get("leagueAverage")}
    return found


def _stat_rows(home_profile: dict[str, Any] | None, away_profile: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not home_profile or not away_profile:
        return []
    home_statistics = home_profile.get("statistics", {})
    away_statistics = away_profile.get("statistics", {})
    home_for = home_statistics.get("for", {})
    home_against = home_statistics.get("against", {})
    away_for = away_statistics.get("for", {})
    away_against = away_statistics.get("against", {})
    stat_keys = sorted(set(home_for) | set(home_against) | set(away_for) | set(away_against))
    rows: list[dict[str, Any]] = []
    for stat_key in stat_keys:
        for period in ("ALL", "1ST", "2ND"):
            home_for_node = home_for.get(stat_key, {}).get(period, {})
            home_against_node = home_against.get(stat_key, {}).get(period, {})
            away_for_node = away_for.get(stat_key, {}).get(period, {})
            away_against_node = away_against.get(stat_key, {}).get(period, {})
            home_league_for = home_statistics.get("leagueAverage", {}).get("for", {}).get(stat_key, {}).get(period, {})
            home_league_against = home_statistics.get("leagueAverage", {}).get("against", {}).get(stat_key, {}).get(period, {})
            away_league_for = away_statistics.get("leagueAverage", {}).get("for", {}).get(stat_key, {}).get(period, {})
            away_league_against = away_statistics.get("leagueAverage", {}).get("against", {}).get(stat_key, {}).get(period, {})
            if not any(
                node.get("value") is not None
                for node in (
                    home_for_node,
                    home_against_node,
                    away_for_node,
                    away_against_node,
                    home_league_for,
                    home_league_against,
                    away_league_for,
                    away_league_against,
                )
            ):
                continue
            rows.append(
                {
                    "statKey": stat_key,
                    "period": period,
                    "homeValue": home_for_node.get("value"),
                    "awayValue": away_for_node.get("value"),
                    "homeRank": _shown_rank(home_for_node),
                    "awayRank": _shown_rank(away_for_node),
                    "homeLeagueAverage": home_league_for.get("value"),
                    "awayLeagueAverage": away_league_for.get("value"),
                    "homeForValue": home_for_node.get("value"),
                    "homeAgainstValue": home_against_node.get("value"),
                    "awayForValue": away_for_node.get("value"),
                    "awayAgainstValue": away_against_node.get("value"),
                    "homeForRank": _shown_rank(home_for_node),
                    "homeAgainstRank": _shown_rank(home_against_node),
                    "awayForRank": _shown_rank(away_for_node),
                    "awayAgainstRank": _shown_rank(away_against_node),
                    "homeForLeagueAverage": home_league_for.get("value"),
                    "homeAgainstLeagueAverage": home_league_against.get("value"),
                    "awayForLeagueAverage": away_league_for.get("value"),
                    "awayAgainstLeagueAverage": away_league_against.get("value"),
                    "allMatches": _all_matches(home_profile, away_profile, stat_key, period),
                }
            )
    return rows


def _result_summary(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {
        "homeScore": row.get("home_score"),
        "awayScore": row.get("away_score"),
        "fetchedAt": _iso(row.get("fetched_at")),
        "mappingConfidence": row.get("mapping_confidence"),
        "hasMatchDetails": row.get("has_match_details"),
        "hasIncidents": row.get("has_incidents"),
        "hasShotmap": row.get("has_shotmap"),
    }


def _actual_stat_summary(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "statKey": row.get("stat_key"),
        "period": row.get("period"),
        "scope": row.get("scope"),
        "actualValue": row.get("actual_value"),
        "mappingConfidence": row.get("mapping_confidence"),
    }


def _current_offers(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Lines from the newest capture. A line Unibet has withdrawn keeps its old price in the collection."""
    seen = [value for row in rows if (value := _as_utc(row.get("updated_at")))]
    if not seen:
        return rows
    newest = max(seen) - timedelta(minutes=10)
    return [row for row in rows if (_as_utc(row.get("updated_at")) or newest) >= newest]


def _market_offer_summary(row: dict[str, Any]) -> dict[str, Any]:
    model_support = classify_v6_market_support(
        row.get("stat_key"),
        row.get("scope"),
        row.get("period"),
    )
    return {
        "offerKey": row.get("offer_key"),
        "eventId": row.get("event_id"),
        "statKey": row.get("stat_key"),
        "scope": row.get("scope"),
        "period": row.get("period"),
        "line": row.get("line"),
        "overOdds": row.get("over_odds"),
        "underOdds": row.get("under_odds"),
        "sourceProvider": row.get("source_provider"),
        "payloadKind": row.get("payload_kind"),
        "updatedAt": _iso(row.get("updated_at")),
        "modelSupport": model_support["status"],
        "modelSupportReason": model_support["reason"],
        "supportedDirections": model_support["directions"],
    }


def _fixture_for_match_reference(database: Any, match_reference: str) -> dict[str, Any] | None:
    if not match_reference.startswith("match-"):
        return database[FIXTURES_CANONICAL].find_one({"match_key": match_reference}, projection={"_id": 0})

    source_match_id = match_reference.removeprefix("match-")
    if not source_match_id:
        return None
    source_ids: list[Any] = [source_match_id]
    if source_match_id.isdecimal():
        source_ids.append(int(source_match_id))
    matches = _find_rows(database, FIXTURES_CANONICAL, {"source_match_id": {"$in": source_ids}}, limit=2)
    return matches[0] if len(matches) == 1 else None


def _forecast_history(database: Any, match_key: str, kickoff: datetime | None) -> list[dict[str, Any]]:
    """Expose prematch ML quotes immediately, even before the first settlement pass."""
    if not kickoff:
        return []
    # Results and closing odds come from the last ten minutes at the earliest. Before that there are hundreds of empty rows, slow to read.
    graded = utc_now() >= kickoff - timedelta(minutes=15)
    query = {
        "match_key": match_key,
        "source_type": {"$in": ["adaptive_model", "frozen_ml_model"]},
        "valid_for_comparison": True,
        "domain_status": "in_domain",
        "match_start_time": kickoff,
    }
    identity = {"_id": 0, "observation_key": 1, "observation_fingerprint_sha256": 1}
    observations = _find_rows(database, FORMULA_OBSERVATIONS, query, projection={
        **identity, "snapshot_key": 1, "formula_id": 1, "formula_label": 1, "stat_key": 1, "scope": 1,
        "period": 1, "direction": 1, "line_value": 1, "snapshot_label": 1,
        "odds_snapshot_time": 1, "prediction_created_at": 1, "offered_odds": 1,
        "predicted_win_probability": 1, "expected_roi_units": 1,
    })
    # By key: asking for the match made the database read some 7,000 rows of every formula for these 400, up to 7 seconds the first time.
    grades = _find_rows(database, FORMULA_RESULTS, {"observation_key": {"$in": [row["observation_key"] for row in observations]}}, projection={
        **identity, **dict.fromkeys(query, 1), "settlement_status": 1, "settlement_result": 1, "actual_value": 1,
        "official_clv": 1, "closing_snapshot_time": 1, "closing_snapshot_label": 1,
        "closing_quality": 1, "clv_pct": 1, "closing_odds": 1,
    }) if graded and observations else []
    by_key = {grade["observation_key"]: grade for grade in grades if grade.get("match_key") == match_key
              and grade.get("valid_for_comparison") is True and grade.get("domain_status") == "in_domain"
              and _as_utc(grade.get("match_start_time")) == kickoff}
    history = []
    for row in observations:
        captured = _as_utc(row.get("odds_snapshot_time"))
        predicted = _as_utc(row.get("prediction_created_at"))
        if not captured or not predicted or not captured <= predicted < kickoff:
            continue
        grade = by_key.get(row.get("observation_key"), {})
        fingerprint = row.get("observation_fingerprint_sha256")
        if not fingerprint or grade.get("observation_fingerprint_sha256") != fingerprint:
            grade = {}
        closed = _as_utc(grade.get("closing_snapshot_time"))
        official = (
            grade.get("official_clv") is True
            and grade.get("closing_snapshot_label") == "T_MINUS_10M"
            and grade.get("closing_quality") == "t10"
            and row.get("snapshot_label") != "T_MINUS_10M"
            and closed is not None and predicted < closed < kickoff
        )
        settled = grade.get("settlement_status") == "settled"
        history.append({
            "modelId": row["formula_id"], "modelLabel": row["formula_label"],
            "statKey": row["stat_key"], "scope": row["scope"], "period": row["period"],
            "direction": row["direction"], "line": row["line_value"],
            "capturedAt": captured, "predictedAt": predicted,
            "checkpoint": row["snapshot_label"], "odds": row["offered_odds"],
            "probability": row["predicted_win_probability"], "ev": row["expected_roi_units"],
            "clvPct": grade.get("clv_pct") if official else None,
            "closingOdds": grade.get("closing_odds") if official else None,
            "result": grade.get("settlement_result") if settled else None,
            "actual": grade.get("actual_value") if settled else None,
        })
    return _iso(sorted(history, key=lambda point: point["capturedAt"]))


def read_forecasts(database: Any, match_key: str) -> dict[str, Any] | None:
    """The older models' forecasts for one match. Up to 1,500 rows and slow the first time, so only the odds tab asks for them."""
    fixture = _fixture_for_match_reference(database, match_key)
    if fixture is None or not fixture.get("match_key"):
        return None
    key = str(fixture["match_key"])
    return {"matchKey": key, "points": _forecast_history(database, key, _as_utc(fixture.get("start_time")))}


def read_match_detail(database: Any, match_key: str) -> dict[str, Any] | None:
    # These use this module's readers.
    from ullebets_v2.read_api.lineups import read_lineup, read_referee
    from ullebets_v2.read_api.match_shots import complete, read_match_shots
    from ullebets_v2.read_api.other_books import read_other_books
    from ullebets_v2.read_api.recent import read_context

    fixture = _fixture_for_match_reference(database, match_key)
    if fixture is None:
        return None
    match_key = str(fixture.get("match_key") or "")
    if not match_key:
        return None
    fixture_date = str(fixture.get("fixture_date_stockholm") or "")
    now = utc_now()
    upcoming = _is_upcoming_fixture(fixture, now)
    contexts = [
        {"team_key": fixture[f"{side}_team_key"], "match_type": side}
        for side in ("home", "away") if fixture.get(f"{side}_team_key")
    ]
    home_key = str(fixture.get("home_team_key") or "")
    away_key = str(fixture.get("away_team_key") or "")

    def profiles_and_matchups() -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
        found = _latest_profiles(
            database, {"$or": contexts},
            cutoff=_product_date(now) if upcoming else fixture_date,
            include_current=upcoming,
        ) if contexts and (upcoming or fixture_date) else []
        rows, source = _load_matchups(
            database, [fixture], fixture_date, now=now, profiles=found,
        ) if fixture_date else ([], "missing")
        return found, rows, source

    def offers() -> list[dict[str, Any]]:
        return _find_rows(
            database,
            MARKET_OFFERS,
            {"match_key": match_key},
            sort=[("updated_at", -1), ("stat_key", 1), ("period", 1), ("scope", 1), ("line", 1)],
        )

    read = _together(
        profiles=profiles_and_matchups,
        league_average=lambda: _find_rows(
            database, MATCHUPS_LEAGUE_AVG, {"match_key": match_key, "snapshot_date": fixture_date}) if fixture_date else [],
        snapshots=lambda: _find_rows(database, MARKET_SNAPSHOTS, {"match_key": match_key}, sort=[("snapshot_time", 1)], projection={
            "_id": 0, **dict.fromkeys(("snapshot_key", "offer_key", "raw_payload_hash", "snapshot_label", "snapshot_type", "snapshot_time",
                                       "captured_at", "minutes_to_kickoff", "invalid_for_model"), 1)}),
        result=lambda: _find_rows(database, MATCH_RESULTS_CANONICAL, {"match_key": match_key}, sort=[("fetched_at", -1)], limit=1),
        actual=lambda: _find_rows(
            database, MATCH_STATS_CANONICAL, {"match_key": match_key}, sort=[("stat_key", 1), ("period", 1), ("scope", 1)]),
        offers=offers,
        teams=lambda: _find_rows(
            database, SUPPORT_TEAMS, {"team_key": {"$in": [key for key in (home_key, away_key) if key]}},
            projection={"_id": 0, "team_key": 1, "team_image_url": 1}),
        bets=lambda: _find_rows(database, FORWARD_BETS, {"match_key": match_key}),
        bet_results=lambda: _find_rows(database, FORWARD_RESULTS, {"match_key": match_key}),
        books=lambda: read_other_books(database, match_key, _as_utc(fixture.get("start_time"))),
        lineup=lambda: read_lineup(database, match_key),
        referee=lambda: read_referee(database, match_key),
        context=lambda: read_context(database, fixture, upcoming),
        shots=lambda: None if upcoming else read_match_shots(database, match_key),
    )
    profiles, date_matchups, matchup_source = read["profiles"]
    matchup_rows = [row for row in date_matchups if str(row.get("match_key") or "") == match_key]
    league_avg_rows = read["league_average"]
    snapshot_rows = read["snapshots"]
    excluded_offers = {(s["offer_key"], s["raw_payload_hash"]) for s in snapshot_rows
                       if excluded_market(s) and s.get("raw_payload_hash")}
    checkpoints: dict[str, dict[str, Any]] = {}
    for row in snapshot_rows:
        if excluded_market(row):
            continue
        label = str(row.get("snapshot_label") or "")
        if not label:
            continue
        checkpoints[label] = {
            "label": label,
            "snapshotType": row.get("snapshot_type"),
            "capturedAt": _iso(row.get("snapshot_time") or row.get("captured_at")),
            "minutesToKickoff": row.get("minutes_to_kickoff"),
            "invalidForModel": bool(row.get("invalid_for_model")),
        }

    result = read["result"][0] if read["result"] else None
    actual_rows = read["actual"]
    market_rows = [row for row in read["offers"]
                   if (row.get("offer_key"), row.get("raw_payload_hash")) not in excluded_offers]
    market_rows = _current_offers(market_rows)
    kickoff = _as_utc(fixture.get("start_time"))
    priced = _together(
        values=lambda: line_values(database, fixture, market_rows, now, kickoff),
        backtest=lambda: read_backtest(database, match_key, market_rows, now, kickoff),
    )
    values = priced["values"]

    by_side = {row["match_type"]: row for row in profiles}
    home_profile = by_side.get("home")
    away_profile = by_side.get("away")

    team_images = {
        str(row.get("team_key")): row.get("team_image_url")
        for row in read["teams"]
        if row.get("team_key")
    }
    match = _match_summary(fixture, result)
    # The match page reads teamStats. Every match behind the numbers is on the team page, and was most of this answer.
    profile_summaries = {side: _profile_summary(row) for side, row in (("home", home_profile), ("away", away_profile))}
    for summary in profile_summaries.values():
        if summary is not None:
            del summary["statistics"]
    match["homeTeamImageUrl"] = team_images.get(home_key)
    match["awayTeamImageUrl"] = team_images.get(away_key)

    canonical_forward_bets, _ = canonicalize_forward_bet_docs(read["bets"])
    forward_result_by_selection = _forward_result_lookup(database, canonical_forward_bets)
    grouped_forward_bets = group_forward_observation_docs(
        _with_forward_results(
            canonical_forward_bets,
            forward_result_by_selection,
        )
    )
    forward_selections = [
        _forward_selection_read_model(
            row,
            fixture,
            row,
        )
        for row in grouped_forward_bets
    ]
    canonical_forward_results, _ = canonicalize_forward_bet_docs(read["bet_results"])
    grouped_forward_results = group_forward_observation_docs(
        canonical_forward_results
    )

    return {
        "match": match,
        "matchups": [
            _matchup_summary(row, fixture)
            for row in sorted(matchup_rows, key=lambda item: int(item.get("rank_position") or 10**9))
        ],
        "matchupSource": matchup_source,
        "leagueAverageMatchups": [_iso(row) for row in league_avg_rows],
        "checkpoints": list(checkpoints.values()),
        "otherBooks": read["books"],
        "lineup": read["lineup"],
        "referee": read["referee"],
        "context": read["context"],
        "shots": complete(read["shots"], result) if read["shots"] and match["state"] == "finished" else None,
        "teamStats": _stat_rows(home_profile, away_profile),
        "result": _result_summary(result),
        "actualStats": [_actual_stat_summary(row) for row in actual_rows],
        "marketOffers": [{**_market_offer_summary(row), **values.get(row.get("offer_key"), {})} for row in market_rows],
        "backtest": priced["backtest"],
        "teamProfiles": profile_summaries,
        "forwardSelections": forward_selections,
        "forwardResults": [
            _result_read_model(row, fixture)
            for row in grouped_forward_results
        ],
    }


def _league_summary(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "leagueKey": row.get("league_key"),
        "leagueName": row.get("league_name"),
        "leagueId": row.get("league_id"),
        "country": row.get("country"),
        "seasonId": row.get("season_id"),
        "categoryId": row.get("category_id"),
        "groupId": row.get("group_id"),
        "capturedAt": _iso(row.get("captured_at")),
    }


def _team_summary(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "teamKey": row.get("team_key"),
        "leagueKey": row.get("league_key"),
        "teamId": row.get("team_id"),
        "teamName": row.get("team_name"),
        "teamImageUrl": row.get("team_image_url"),
        "optaId": row.get("opta_id"),
        "optaRank": row.get("opta_rank"),
        "optaRating": row.get("opta_rating"),
        "capturedAt": _iso(row.get("captured_at")),
    }


def _league_teams(teams: list[dict[str, Any]], fixtures: list[dict[str, Any]], league_key: str) -> list[dict[str, Any]]:
    """The teams that play in the league now. The stored team list is from last season and lacks the promoted ones."""
    known = {str(row.get("team_key")): row for row in teams}
    playing = {str(row[f"{side}_team_key"]): row.get(f"{side}_team_name") for row in fixtures for side in ("home", "away") if row.get(f"{side}_team_key")}
    rows = [known.get(key) or {"team_key": key, "league_key": league_key, "team_name": name} for key, name in playing.items()]
    return sorted(rows, key=lambda row: str(row.get("team_name"))) or teams


def read_league(database: Any, league_key: str, *, match_limit: int = 100) -> dict[str, Any] | None:
    league = database[SUPPORT_LEAGUES].find_one({"league_key": league_key}, projection={"_id": 0})
    if league is None:
        return None
    read = _together(
        teams=lambda: _find_rows(database, SUPPORT_TEAMS, {"league_key": league_key}, sort=[("team_name", 1)]),
        fixtures=lambda: _find_rows(database, FIXTURES_CANONICAL, {"league_key": league_key}, sort=[("start_time", -1)], limit=match_limit),
    )
    teams, fixtures = read["teams"], read["fixtures"]
    match_keys = [str(row.get("match_key")) for row in fixtures if row.get("match_key")]
    results = _latest_results(database, match_keys)
    return {
        "league": _league_summary(league),
        "teams": [_team_summary(row) for row in _league_teams(teams, fixtures, league_key)],
        "matches": [_match_summary(row, results.get(str(row.get("match_key")))) for row in fixtures],
    }


def _profile_game_summary(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "matchId": row.get("matchId"),
        "matchKey": row.get("match_key"),
        "date": row.get("date"),
        "timestamp": row.get("timestamp"),
        "opponentName": row.get("opp"),
        "opponentTeamKey": row.get("opponent_team_key"),
    }


def _profile_summary(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if row is None:
        return None
    meta = row.get("meta") if isinstance(row.get("meta"), dict) else {}
    games = row.get("games") if isinstance(row.get("games"), list) else []
    return {
        "profileKey": row.get("profile_key"),
        "profileDate": row.get("profile_date"),
        "generatedAt": _iso(row.get("generated_at")),
        "matchType": row.get("match_type"),
        "leagueTeamCount": meta.get("leagueTeamCount"),
        "savedAt": _iso(meta.get("savedAt")),
        "games": [_profile_game_summary(game) for game in games if isinstance(game, dict)],
        "sampleSize": len(games),
        "statistics": _iso(row.get("statistics") or {}),
        "specials": _iso(row.get("specials") or {}),
        "behaviour": _iso(row.get("behaviour")),
    }


def read_team(database: Any, team_key: str, *, match_limit: int = 40) -> dict[str, Any] | None:
    team = database[SUPPORT_TEAMS].find_one({"team_key": team_key}, projection={"_id": 0})
    profile_rows = _latest_profiles(database, {"team_key": team_key}, cutoff=_product_date())
    if team is None and not profile_rows:
        return None
    current_by_type = {row["match_type"]: row for row in profile_rows}

    fallback_profile = current_by_type.get("home") or current_by_type.get("away") or (profile_rows[0] if profile_rows else {})
    meta = fallback_profile.get("meta") if isinstance(fallback_profile.get("meta"), dict) else {}
    league_key = str((team or {}).get("league_key") or fallback_profile.get("league_key") or meta.get("leagueKey") or "")
    league = database[SUPPORT_LEAGUES].find_one({"league_key": league_key}, projection={"_id": 0}) if league_key else None

    if team is None:
        team = {
            "team_key": team_key,
            "league_key": league_key or None,
            "team_name": meta.get("lagnamn"),
            "team_id": meta.get("lagId"),
        }

    fixtures = _find_rows(
        database,
        FIXTURES_CANONICAL,
        {"$or": [{"home_team_key": team_key}, {"away_team_key": team_key}]},
        sort=[("start_time", -1)],
        limit=match_limit,
    )
    match_keys = [str(row.get("match_key")) for row in fixtures if row.get("match_key")]
    results = _latest_results(database, match_keys)
    contexts = {side: _profile_summary(current_by_type.get(side)) for side in ("home", "away")}
    for side, summary in contexts.items():
        if summary is not None:
            summary["comparison"] = current_by_type[side].get("comparison")
    return {
        "team": _team_summary(team),
        "league": _league_summary(league) if league else None,
        "contexts": contexts,
        "matches": [_match_summary(row, results.get(str(row.get("match_key")))) for row in fixtures],
    }


def _filter_query(
    *,
    stat_key: str | None = None,
    period: str | None = None,
    scope: str | None = None,
    direction: str | None = None,
    model_id: str | None = None,
    policy_id: str | None = None,
    checkpoint: str | None = None,
) -> dict[str, Any]:
    query: dict[str, Any] = {}
    for field, value in (
        ("stat_key", stat_key),
        ("period", period),
        ("scope", scope),
        ("direction", direction),
        ("model_id", model_id),
        ("selection_policy_id", policy_id),
        ("snapshot_label", checkpoint),
    ):
        if value:
            query[field] = value
    return query


def _fixture_match_keys(
    database: Any,
    *,
    league_key: str | None = None,
    source_date: str | None = None,
) -> list[str]:
    fixture_query: dict[str, Any] = {}
    if league_key:
        fixture_query["league_key"] = league_key
    if source_date:
        fixture_query["fixture_date_stockholm"] = source_date
    rows = _find_rows(database, FIXTURES_CANONICAL, fixture_query)
    return [str(row.get("match_key")) for row in rows if row.get("match_key")]


def _with_fixture_filters(
    database: Any,
    query: dict[str, Any],
    *,
    league_key: str | None = None,
    source_date: str | None = None,
) -> dict[str, Any]:
    if not league_key and not source_date:
        return query
    keys = _fixture_match_keys(
        database,
        league_key=league_key,
        source_date=source_date,
    )
    return {**query, "match_key": {"$in": keys}}


def _with_league_filter(database: Any, query: dict[str, Any], league_key: str | None) -> dict[str, Any]:
    return _with_fixture_filters(database, query, league_key=league_key)


def _forward_selection_key(row: dict[str, Any]) -> str | None:
    for field_name in ("prediction_key", "selection_key", "tracking_key"):
        value = row.get(field_name)
        if isinstance(value, str) and value.strip():
            return value
    return None


def _forward_result_lookup(database: Any, rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    keys = sorted({key for row in rows if (key := _forward_selection_key(row)) is not None})
    if not keys:
        return {}
    result_rows = _find_rows(database, FORWARD_RESULTS, {"result_loop_key": {"$in": keys}})
    lookup: dict[str, dict[str, Any]] = {}
    for result in result_rows:
        for field_name in ("result_loop_key", "prediction_key", "selection_key", "tracking_key"):
            value = result.get(field_name)
            if isinstance(value, str) and value.strip():
                lookup[value] = result
    return lookup


def _market_snapshot_history_lookup(
    database: Any,
    rows: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    offer_keys = sorted(
        {
            str(row["offer_key"])
            for row in rows
            if row.get("offer_key")
        }
    )
    if not offer_keys:
        return {}
    match_keys = sorted(
        {
            str(row["match_key"])
            for row in rows
            if row.get("match_key")
        }
    )
    snapshot_rows = _find_rows(
        database,
        MARKET_SNAPSHOTS,
        {
            "match_key": {"$in": match_keys},
            "offer_key": {"$in": offer_keys},
            "invalid_for_model": {"$ne": True},
        },
        projection={
            "_id": 0,
            "snapshot_key": 1,
            "offer_key": 1,
            "snapshot_label": 1,
            "snapshot_time": 1,
            "line": 1,
            "line_value": 1,
            "over_odds": 1,
            "under_odds": 1,
        },
    )
    lookup: dict[str, list[dict[str, Any]]] = {}
    for snapshot in snapshot_rows:
        if excluded_market(snapshot):
            continue
        offer_key = str(snapshot.get("offer_key") or "")
        if offer_key:
            lookup.setdefault(offer_key, []).append(snapshot)
    return lookup


def _with_forward_results(
    rows: list[dict[str, Any]],
    result_lookup: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    combined: list[dict[str, Any]] = []
    for row in rows:
        result = result_lookup.get(_forward_selection_key(row) or "", {})
        merged = {**row, **result}
        merged["canonical_exposure_key"] = row.get(
            "canonical_exposure_key"
        )
        merged["canonical_evaluation_key"] = row.get(
            "canonical_evaluation_key"
        )
        combined.append(merged)
    return combined


def _same_market_value(left: Any, right: Any) -> bool:
    try:
        return abs(float(left) - float(right)) < 1e-9
    except (TypeError, ValueError):
        return str(left or "") == str(right or "")


def _with_ev_history(database: Any, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One indexed journal read per page. Never reconstruct EV from a later fit."""
    relevant = [row for row in rows if row.get("model_id") and row.get("match_key") and row.get("offer_key")]
    if not relevant:
        return rows
    query = {
        "match_key": {"$in": sorted({row["match_key"] for row in relevant})},
        "offer_key": {"$in": sorted({row["offer_key"] for row in relevant})},
        "formula_id": {"$in": sorted({f"ml:{row['model_id']}" for row in relevant})},
        "source_type": "frozen_ml_model", "domain_status": "in_domain", "valid_for_comparison": True,
    }
    columns = ("match_key", "offer_key", "model_id", "direction", "snapshot_label", "odds_snapshot_time",
               "offered_odds", "line_value", "expected_ev_pct", "artifact_sha256")
    observations = _find_rows(database, FORMULA_OBSERVATIONS, query,
                              projection={"_id": 0, **dict.fromkeys(columns, 1)})
    lookup = {}
    for item in observations:
        key = (item["match_key"], item["offer_key"], item["model_id"], item["direction"],
               item["snapshot_label"], _iso(item["odds_snapshot_time"]))
        lookup[key] = item if key not in lookup else None
    return [{**row, "_ev_history": lookup} for row in rows]


def _odds_history_read_model(row: dict[str, Any]) -> list[dict[str, Any]]:
    direction = str(row.get("direction") or "").lower()
    line_value = row.get("line_value")
    selected_labels = {
        str(label)
        for label in (
            list(row.get("snapshot_labels") or [])
            or [row.get("snapshot_label")]
        )
        if label
    }
    selected_snapshot_keys = {
        str(snapshot_key)
        for snapshot_key in (
            list(row.get("snapshot_keys") or [])
            or [row.get("snapshot_key")]
        )
        if snapshot_key
    }
    closing_checkpoint = str(
        row.get("closing_checkpoint")
        or row.get("closing_snapshot_label")
        or ""
    )
    history: list[dict[str, Any]] = []
    seen: set[tuple[str, str, float]] = set()
    for item in list(row.get("price_history") or []):
        item_direction = str(item.get("direction") or "").lower()
        if item_direction and direction and item_direction != direction:
            continue
        item_line = item.get("line_value", item.get("line"))
        if item_line is not None and not _same_market_value(item_line, line_value):
            continue
        odds = item.get("odds")
        if odds is None:
            odds = item.get("under_odds") if direction == "under" else item.get("over_odds")
        try:
            odds_value = float(odds)
        except (TypeError, ValueError):
            continue
        observed_at = _iso(item.get("observed_at") or item.get("snapshot_time"))
        snapshot_label = str(item.get("snapshot_label") or "")
        snapshot_key = str(item.get("snapshot_key") or "")
        dedupe_key = (snapshot_label, str(observed_at or ""), odds_value)
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        score = row.get("_ev_history", {}).get((
            row.get("match_key"), row.get("offer_key"), row.get("model_id"),
            direction, snapshot_label, observed_at,
        ))
        ev = {}
        if (score and _same_market_value(score.get("line_value"), line_value)
                and _same_market_value(score.get("offered_odds"), odds_value)
                and (not row.get("artifact_sha256") or score.get("artifact_sha256") == row["artifact_sha256"])
                and isinstance(score.get("expected_ev_pct"), (int, float))):
            ev["expectedEvPct"] = score["expected_ev_pct"]
        history.append(
            {
                **ev,
                "snapshotLabel": snapshot_label or None,
                "observedAt": observed_at,
                "odds": odds_value,
                "lineValue": line_value,
                "selected": bool(
                    (snapshot_key and snapshot_key in selected_snapshot_keys)
                    or (snapshot_label and snapshot_label in selected_labels)
                ),
                "closing": bool(
                    closing_checkpoint and snapshot_label == closing_checkpoint
                ),
            }
        )
    history.sort(
        key=lambda item: (
            str(item.get("observedAt") or ""),
            str(item.get("snapshotLabel") or ""),
        )
    )
    return history


def _closing_status(row: dict[str, Any]) -> str:
    if int(row.get("accepted_clv_count") or 0) > 0 or is_accepted_clv(row):
        return "accepted"
    if row.get("closing_odds") is not None:
        return "not_accepted"
    return "missing"


def _auto_result_status(row: dict[str, Any]) -> str:
    if (
        row.get("invalid_for_model") is True
        or row.get("valid_for_forward_evaluation") is False
        or row.get("valid_for_performance") is False
        or row.get("result_loop_status") == "excluded"
    ):
        return "excluded"
    settlement_result = str(row.get("settlement_result") or "")
    if settlement_result in {"win", "loss", "push"}:
        return settlement_result
    return "open"


def _matches_auto_status(row: dict[str, Any], status: str | None) -> bool:
    if not status or status == "all":
        return True
    result_status = _auto_result_status(row)
    if status == "settled":
        return result_status in {"win", "loss", "push"}
    return result_status == status


def _auto_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    result_statuses = [_auto_result_status(row) for row in rows]
    settled_rows = [
        row
        for row, result_status in zip(rows, result_statuses, strict=True)
        if result_status in {"win", "loss", "push"}
    ]
    open_rows = [
        row
        for row, result_status in zip(rows, result_statuses, strict=True)
        if result_status == "open"
    ]
    accepted_rows = [row for row in rows if is_accepted_clv(row)]
    accepted_clv_values = [
        float(row["clv_pct"])
        for row in accepted_rows
        if row.get("clv_pct") is not None
    ]
    total_stake = sum(float(row.get("stake_units") or 0) for row in settled_rows)
    total_pnl = sum(float(row.get("pnl_units") or 0) for row in settled_rows)
    return {
        "total": len(rows),
        "groups": len(group_forward_observation_docs(rows)),
        "valid": sum(
            row.get("valid_for_forward_evaluation") is True
            and not row.get("invalid_for_model")
            for row in rows
        ),
        "excluded": sum(status == "excluded" for status in result_statuses),
        "open": len(open_rows),
        "openGroups": len(group_forward_observation_docs(open_rows)),
        "settled": len(settled_rows),
        "wins": sum(status == "win" for status in result_statuses),
        "losses": sum(status == "loss" for status in result_statuses),
        "pushes": sum(status == "push" for status in result_statuses),
        "stakeUnits": total_stake,
        "pnlUnits": total_pnl,
        "roiPct": total_pnl / total_stake * 100.0 if total_stake else None,
        "acceptedClvCount": len(accepted_rows),
        "t30ClvCount": sum(
            accepted_clv_checkpoint(row) == "T_MINUS_30M"
            for row in accepted_rows
        ),
        "t10ClvCount": sum(
            accepted_clv_checkpoint(row) == "T_MINUS_10M"
            for row in accepted_rows
        ),
        "beatClosingLineCount": sum(
            row.get("beat_closing_line") is True for row in accepted_rows
        ),
        "averageAcceptedClvPct": (
            sum(accepted_clv_values) / len(accepted_clv_values)
            if accepted_clv_values
            else None
        ),
    }


def _forward_selection_read_model(
    row: dict[str, Any],
    fixture: dict[str, Any],
    result: dict[str, Any],
) -> dict[str, Any]:
    selected_odds = row.get("selected_odds") if row.get("selected_odds") is not None else row.get("saved_odds")
    return {
        "selectionKey": _forward_selection_key(row),
        "predictionKey": row.get("prediction_key"),
        "matchKey": row.get("match_key"),
        "leagueKey": fixture.get("league_key"),
        "leagueName": fixture.get("league_name") or row.get("league_name"),
        "homeTeamKey": fixture.get("home_team_key"),
        "awayTeamKey": fixture.get("away_team_key"),
        "homeTeamName": fixture.get("home_team_name") or row.get("home_team_name"),
        "awayTeamName": fixture.get("away_team_name") or row.get("away_team_name"),
        "statKey": row.get("stat_key"),
        "period": row.get("period"),
        "scope": row.get("scope"),
        "direction": row.get("direction"),
        "lineValue": row.get("line_value"),
        "selectedOdds": selected_odds,
        "predictedWinProbability": row.get("predicted_win_probability"),
        "expectedRoiUnits": row.get("expected_roi_units"),
        "modelId": row.get("model_id"),
        "modelStatus": row.get("model_status"),
        "policyId": row.get("selection_policy_id"),
        "policyStatus": row.get("selection_policy_status"),
        "snapshotKey": row.get("snapshot_key"),
        "snapshotLabel": row.get("snapshot_label"),
        "selectionGranularity": row.get("selection_granularity"),
        "canonicalExposureKey": row.get("canonical_exposure_key"),
        "observationCount": row.get("observation_count", 1),
        "checkpointLabels": row.get("snapshot_labels") or [],
        "bestCheckpointLabel": row.get("best_snapshot_label")
        or row.get("snapshot_label"),
        "bestSnapshotLabel": row.get("best_snapshot_label")
        or row.get("snapshot_label"),
        "bestExpectedRoiUnits": row.get("expected_roi_units"),
        "settledObservationCount": row.get(
            "settled_observation_count", 0
        ),
        "officialClvCount": row.get("official_clv_count", 0),
        "acceptedClvCount": row.get("accepted_clv_count", 0),
        "t30ClvCount": row.get("t30_clv_count", 0),
        "t10ClvCount": row.get("t10_clv_count", 0),
        "beatClosingLineCount": row.get(
            "accepted_beat_closing_line_count",
            row.get("beat_closing_line_count", 0),
        ),
        "clvBeatRate": row.get(
            "accepted_clv_beat_rate", row.get("clv_beat_rate")
        ),
        "averageClvPct": row.get(
            "average_accepted_clv_pct", row.get("average_clv_pct")
        ),
        "acceptedClv": is_accepted_clv(row),
        "officialClv": bool(row.get("official_clv")),
        "closingStatus": _closing_status(row),
        "closingQuality": row.get("closing_quality"),
        "closingCheckpoint": row.get("closing_checkpoint")
        or row.get("closing_snapshot_label"),
        "closingOdds": row.get("closing_odds"),
        "clvStatus": row.get("clv_status"),
        "clvPct": row.get("clv_pct"),
        "clvDistancePct": (
            abs(float(row["clv_pct"]))
            if row.get("clv_pct") is not None
            else None
        ),
        "beatClosingLine": row.get("beat_closing_line"),
        "oddsHistory": _odds_history_read_model(row),
        "offerKey": row.get("offer_key"),
        "oddsSnapshotTime": _iso(row.get("odds_snapshot_time")),
        "predictionCreatedAt": _iso(row.get("prediction_created_at")),
        "matchStartTime": _iso(row.get("match_start_time")),
        "validForForwardEvaluation": row.get("valid_for_forward_evaluation"),
        "invalidForModel": bool(row.get("invalid_for_model")),
        "selectionFamily": forward_selection_family(row),
        "resultStatus": result.get("result_loop_status"),
        "settlementStatus": result.get("settlement_status"),
        "settlementResult": result.get("settlement_result"),
        "actualValue": result.get("actual_value"),
        "pnlUnits": result.get("pnl_units"),
        "stakeUnits": result.get("stake_units"),
        "roiUnits": result.get("roi_units"),
        "groupStakeUnits": result.get("stake_units"),
        "groupPnlUnits": result.get("pnl_units"),
        "groupRoiUnits": result.get("roi_units"),
        "validForPerformance": result.get("valid_for_performance"),
    }


def read_auto(
    database: Any,
    *,
    limit: int = DEFAULT_PAGE_LIMIT,
    offset: int = 0,
    status: str | None = None,
    stat_key: str | None = None,
    period: str | None = None,
    scope: str | None = None,
    direction: str | None = None,
    model_id: str | None = None,
    policy_id: str | None = None,
    league_key: str | None = None,
    checkpoint: str | None = None,
    source_date: str | None = None,
) -> dict[str, Any]:
    page_limit, page_offset = _page_values(limit, offset)
    query = _with_fixture_filters(
        database,
        _filter_query(
            stat_key=stat_key,
            period=period,
            scope=scope,
            direction=direction,
            model_id=model_id,
            policy_id=policy_id,
            checkpoint=checkpoint,
        ),
        league_key=league_key,
        source_date=source_date,
    )
    raw_rows = _find_rows(database, FORWARD_BETS, query)
    canonical_rows, exposure_audit = canonicalize_forward_bet_docs(raw_rows)
    result_lookup = _forward_result_lookup(database, canonical_rows)
    enriched_rows = [
        row
        for row in _with_forward_results(canonical_rows, result_lookup)
        if _matches_auto_status(row, status)
    ]
    canonical_rows = enriched_rows
    grouped_rows = group_forward_observation_docs(enriched_rows)
    grouped_rows.sort(
        key=lambda row: (
            str(_iso(row.get("match_start_time")) or ""),
            forward_selection_family(row) == "v6",
            str(row.get("prediction_key") or ""),
        ),
        reverse=True,
    )
    summary = _auto_summary(enriched_rows)
    summary["byFamily"] = {
        family: _auto_summary(
            [
                row
                for row in enriched_rows
                if forward_selection_family(row) == family
            ]
        )
        for family in ("v6", "legacy")
    }
    rows = grouped_rows[page_offset:page_offset + page_limit]
    rows = _with_ev_history(database, rows)
    snapshot_history = _market_snapshot_history_lookup(database, rows)
    fixtures = _fixture_lookup(database, [str(row.get("match_key")) for row in rows if row.get("match_key")])
    selections = []
    for row in rows:
        fixture = fixtures.get(str(row.get("match_key") or ""), {})
        row_with_history = {
            **row,
            "price_history": [
                *snapshot_history.get(str(row.get("offer_key") or ""), []),
                *list(row.get("price_history") or []),
            ],
        }
        selections.append(
            _forward_selection_read_model(
                row_with_history,
                fixture,
                row_with_history,
            )
        )
    return {
        "count": len(grouped_rows),
        "observationCount": len(canonical_rows),
        "rawCount": exposure_audit["raw_count"],
        "excludedComboLegCount": exposure_audit["excluded_combo_leg_count"],
        "excludedShadowPredictionCount": exposure_audit["excluded_shadow_prediction_count"],
        "collapsedDuplicateCount": exposure_audit["collapsed_duplicate_count"],
        "summary": summary,
        "page": {
            "limit": page_limit,
            "offset": page_offset,
            "hasMore": page_offset + len(rows) < len(grouped_rows),
        },
        "selections": selections,
    }


def _result_read_model(row: dict[str, Any], fixture: dict[str, Any]) -> dict[str, Any]:
    return {
        "resultLoopKey": row.get("result_loop_key"),
        "predictionKey": row.get("prediction_key"),
        "selectionKey": row.get("selection_key"),
        "trackingKey": row.get("tracking_key"),
        "matchKey": row.get("match_key"),
        "leagueKey": fixture.get("league_key"),
        "leagueName": fixture.get("league_name") or row.get("league_name"),
        "homeTeamKey": fixture.get("home_team_key"),
        "awayTeamKey": fixture.get("away_team_key"),
        "homeTeamName": fixture.get("home_team_name") or row.get("home_team_name"),
        "awayTeamName": fixture.get("away_team_name") or row.get("away_team_name"),
        "statKey": row.get("stat_key"),
        "period": row.get("period"),
        "scope": row.get("scope"),
        "direction": row.get("direction"),
        "lineValue": row.get("line_value"),
        "snapshotKey": row.get("snapshot_key"),
        "snapshotLabel": row.get("snapshot_label"),
        "selectionGranularity": row.get("selection_granularity"),
        "canonicalExposureKey": row.get("canonical_exposure_key"),
        "observationCount": row.get("observation_count", 1),
        "checkpointLabels": row.get("snapshot_labels") or [],
        "bestCheckpointLabel": row.get("best_snapshot_label")
        or row.get("snapshot_label"),
        "bestSnapshotLabel": row.get("best_snapshot_label")
        or row.get("snapshot_label"),
        "bestExpectedRoiUnits": row.get("expected_roi_units"),
        "settledObservationCount": row.get(
            "settled_observation_count", 0
        ),
        "savedOdds": row.get("saved_odds"),
        "savedAt": _iso(row.get("saved_at")),
        "oddsSnapshotTime": _iso(row.get("odds_snapshot_time")),
        "predictionCreatedAt": _iso(row.get("prediction_created_at")),
        "matchStartTime": _iso(row.get("match_start_time")),
        "settlementStatus": row.get("settlement_status"),
        "settlementResult": row.get("settlement_result"),
        "actualValue": row.get("actual_value"),
        "homeValue": row.get("home_value"),
        "awayValue": row.get("away_value"),
        "win": row.get("win"),
        "roiUnits": row.get("roi_units"),
        "pnlUnits": row.get("pnl_units"),
        "stakeUnits": row.get("stake_units"),
        "groupStakeUnits": row.get("stake_units"),
        "groupPnlUnits": row.get("pnl_units"),
        "groupRoiUnits": row.get("roi_units"),
        "actualSource": row.get("actual_source"),
        "actualSourceStatus": row.get("actual_source_status"),
        "settledAt": _iso(row.get("settled_at")),
        "validForPerformance": row.get("valid_for_performance"),
        "invalidForModel": bool(row.get("invalid_for_model")),
        "resultLoopStatus": row.get("result_loop_status"),
        "statusReason": row.get("status_reason"),
        "openingOdds": row.get("opening_odds"),
        "latestObservedOdds": row.get("latest_observed_odds"),
        "closingOdds": row.get("closing_odds"),
        "closingQuality": row.get("closing_quality"),
        "closingSnapshotLabel": row.get("closing_snapshot_label"),
        "closingSnapshotTime": _iso(row.get("closing_snapshot_time")),
        "acceptedClv": is_accepted_clv(row),
        "officialClv": bool(row.get("official_clv")),
        "clvBasis": row.get("clv_basis"),
        "clvStatus": row.get("clv_status"),
        "clvPct": row.get("clv_pct"),
        "clvDistancePct": (
            abs(float(row["clv_pct"]))
            if row.get("clv_pct") is not None
            else None
        ),
        "beatClosingLine": row.get("beat_closing_line"),
        "closingStatus": _closing_status(row),
        "closingCheckpoint": row.get("closing_checkpoint")
        or row.get("closing_snapshot_label"),
        "acceptedClvCount": row.get("accepted_clv_count", 0),
        "t30ClvCount": row.get("t30_clv_count", 0),
        "t10ClvCount": row.get("t10_clv_count", 0),
        "officialClvCount": row.get("official_clv_count", 0),
        "beatClosingLineCount": row.get(
            "beat_closing_line_count", 0
        ),
        "clvBeatRate": row.get("clv_beat_rate"),
        "averageClvPct": row.get("average_clv_pct"),
        "prematchObservationCount": row.get("prematch_observation_count"),
        "oddsHistory": _odds_history_read_model(row),
        "refreshedAt": _iso(row.get("refreshed_at")),
    }


def read_results(
    database: Any,
    *,
    limit: int = DEFAULT_PAGE_LIMIT,
    offset: int = 0,
    status: str | None = None,
    stat_key: str | None = None,
    period: str | None = None,
    scope: str | None = None,
    direction: str | None = None,
    model_id: str | None = None,
    policy_id: str | None = None,
    league_key: str | None = None,
    checkpoint: str | None = None,
) -> dict[str, Any]:
    page_limit, page_offset = _page_values(limit, offset)
    query = _filter_query(
        stat_key=stat_key,
        period=period,
        scope=scope,
        direction=direction,
        model_id=model_id,
        policy_id=policy_id,
        checkpoint=checkpoint,
    )
    if status:
        query["result_loop_status"] = status
    query = _with_league_filter(database, query, league_key)
    raw_rows = _find_rows(database, FORWARD_RESULTS, query)
    canonical_rows, exposure_audit = canonicalize_forward_bet_docs(raw_rows)
    canonical_rows.sort(key=lambda row: str(_iso(row.get("match_start_time")) or ""), reverse=True)
    grouped_rows = group_forward_observation_docs(canonical_rows)
    grouped_rows.sort(key=lambda row: str(_iso(row.get("match_start_time")) or ""), reverse=True)
    valid_settled = [
        row
        for row in canonical_rows
        if row.get("settlement_status") == "settled" and row.get("valid_for_performance") is True
    ]
    rows = grouped_rows[page_offset:page_offset + page_limit]
    fixtures = _fixture_lookup(database, [str(row.get("match_key")) for row in rows if row.get("match_key")])
    total_stake = sum(float(row.get("stake_units") or 0) for row in valid_settled)
    total_pnl = sum(float(row.get("pnl_units") or 0) for row in valid_settled)
    official_clv_rows = [
        row for row in valid_settled if row.get("official_clv") is True
    ]
    beat_closing_count = sum(
        row.get("beat_closing_line") is True for row in official_clv_rows
    )
    return {
        "summary": {
            "rows": len(canonical_rows),
            "groups": len(grouped_rows),
            "settled": len(valid_settled),
            "wins": sum(
                1
                for row in valid_settled
                if row.get("settlement_result") == "win"
                or (row.get("settlement_result") is None and row.get("win") is True)
            ),
            "losses": sum(
                1
                for row in valid_settled
                if row.get("settlement_result") == "loss"
                or (row.get("settlement_result") is None and row.get("win") is False)
            ),
            "pushes": sum(1 for row in valid_settled if row.get("settlement_result") == "push"),
            "excluded": sum(1 for row in canonical_rows if row.get("valid_for_performance") is False),
            "stakeUnits": total_stake,
            "pnlUnits": total_pnl,
            "roiPct": (
                total_pnl / total_stake * 100.0
                if total_stake
                else None
            ),
            "officialClvObservations": len(official_clv_rows),
            "beatClosingLine": beat_closing_count,
            "clvBeatRatePct": (
                beat_closing_count / len(official_clv_rows) * 100.0
                if official_clv_rows
                else None
            ),
        },
        "rawCount": exposure_audit["raw_count"],
        "excludedComboLegCount": exposure_audit["excluded_combo_leg_count"],
        "excludedShadowPredictionCount": exposure_audit["excluded_shadow_prediction_count"],
        "collapsedDuplicateCount": exposure_audit["collapsed_duplicate_count"],
        "page": {
            "limit": page_limit,
            "offset": page_offset,
            "hasMore": page_offset + len(rows) < len(grouped_rows),
        },
        "rows": [_result_read_model(row, fixtures.get(str(row.get("match_key") or ""), {}))
                 for row in _with_ev_history(database, rows)],
    }


def _indexed_values(collection: Any, field: str) -> list[str]:
    """Every text value of an indexed field. Between two known values there is either a new one or nothing, and the index knows which.

    distinct(), a sorted search and counting each value all read every document: 20 seconds or more when they are not in memory."""
    values, gaps = [], [("", None)]
    while gaps:
        low, high = gaps.pop()
        row = collection.find_one({field: {"$gt": low, **({"$lt": high} if high else {})}}, projection={"_id": 0, field: 1})
        value = (row or {}).get(field)
        # A value outside its gap is a wrong answer, and would keep the loop going for ever.
        if value and value > low and (high is None or value < high):
            values.append(value)
            gaps += [(low, value), (value, high)]
    return sorted(values)


def read_model(database: Any) -> dict[str, Any]:
    scores = database[EV_MODEL_SCORES]
    read = _together(
        model_ids=lambda: _indexed_values(scores, "model_id"),
        score_count=scores.estimated_document_count,
        bets=lambda: _find_rows(database, FORWARD_BETS, {}),
        results=lambda: _find_rows(database, FORWARD_RESULTS, {}),
    )
    policy_ids, model_statuses, policy_statuses = (
        sorted({str(row[field]) for row in read["bets"] if row.get(field)}) for field in ("selection_policy_id", "model_status", "selection_policy_status"))
    canonical_forward, _ = canonicalize_forward_bet_docs(read["bets"])
    canonical_results, _ = canonicalize_forward_bet_docs(read["results"])
    return {
        "modelIds": read["model_ids"],
        "policyIds": policy_ids,
        "modelStatuses": model_statuses,
        "policyStatuses": policy_statuses,
        "scoreCount": read["score_count"],
        "forwardSelectionCount": len(canonical_forward),
        "settledForwardCount": sum(
            1
            for row in canonical_results
            if row.get("settlement_status") == "settled" and row.get("valid_for_performance") is True
        ),
        "officialClvCount": sum(
            1
            for row in canonical_results
            if row.get("clv_status") == "tracked" and row.get("official_clv") is True
        ),
    }


def read_system_status(database: Any, *, limit: int = 30) -> dict[str, Any]:
    return {
        "jobs": [_iso(row) for row in _find_rows(database, JOB_RUNS, {}, sort=[("started_at", -1)], limit=limit)],
        "health": [_iso(row) for row in _find_rows(database, HEALTH_REPORTS, {}, sort=[("generated_at", -1)], limit=limit)],
        "audits": [_iso(row) for row in _find_rows(database, AUDIT_REPORTS, {}, sort=[("generated_at", -1)], limit=limit)],
    }
