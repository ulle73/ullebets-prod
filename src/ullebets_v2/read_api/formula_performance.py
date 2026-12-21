from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ullebets_v2.ev_model.adaptive import FORMULA, VERSION
from ullebets_v2.ev_model import shot_calibration as shots
from ullebets_v2.formula_journal.performance import _Accumulator, load_performance
from ullebets_v2.storage.collections import ADAPTIVE_EV_MODELS, AUDIT_REPORTS, JOB_RUNS


MAX_PAGE_LIMIT = 200


def _policy_evidence(database: Any) -> dict[str, Any] | None:
    source = database[AUDIT_REPORTS].find_one(
        {"audit_type": "ev_score_policy_evaluation", "scope_key": "v3_vs_v4_shadow"},
        projection={"metrics.registered_policy_evaluation": 1, "generated_at": 1},
        sort=[("generated_at", -1)],
    )
    if not source:
        return None
    registry = source["metrics"].get("registered_policy_evaluation") or {}
    policies = registry.get("policies", [])
    # Show the prespecified primary and primary challenger regardless of
    # their ranking. Never turn a missing promotion decision into approval.
    by_id = {row["policy_id"]: row for row in policies}
    items = []
    for key, label in (
        ("v3_all_targets_primary", "V3 · Alla marknader"),
        ("v6_scope_interaction_corners_away_total_primary_challenger", "V6 · Hörnor, borta och totalt"),
    ):
        row = by_id.get(key)
        if not row:
            continue
        interval = row["cluster_bootstrap"]
        clv = row.get("clv") or {}
        strict = "non_forward_comparisons" in clv
        items.append({
            "id": key, "label": label, "settled": row["settlement"]["settled"],
            "matches": interval["clusters"], "roiPct": row["performance"]["roi_pct"],
            "lowPct": interval["low_95_pct"], "highPct": interval["high_95_pct"],
            "official": clv.get("rows_with_clv") if strict else None,
            "meanClvPct": clv.get("mean_clv_pct") if strict else None,
            "selected": row["selected_bets"],
        })
    if not items:
        return None
    return {
        "asOf": source["generated_at"].isoformat(), "policies": items,
        "evaluated": len(policies),
        "passed": sum((r.get("promotion_gate") or {}).get("eligible_for_promotion") is True
                      for r in policies),
    }


def _adaptive_evidence(database: Any, *, shot_model: bool = False) -> dict[str, Any] | None:
    """Keep global prospective evidence separate from retrospective UI filters."""
    version = shots.VERSION if shot_model else VERSION
    formula = shots.FORMULA if shot_model else FORMULA
    field = "shot_forward" if shot_model else "adaptive_forward"
    fit = database[ADAPTIVE_EV_MODELS].find_one(
        {"version": version, "status": "shadow_only"},
        projection={"fitted_at": 1, "matches": 1, "rows": 1, "v6_weight": 1, "trained_stats": 1},
        sort=[("fitted_at", -1)],
    )
    if not fit:
        return None
    data = {
        "fittedAt": fit["fitted_at"].isoformat(), "trainingMatches": fit["matches"],
        "trainingRows": fit["rows"], "v6Weight": None if shot_model else fit["v6_weight"], "evaluation": None,
    }
    if shot_model:
        data["trainedStats"] = fit["trained_stats"]
    job = database[JOB_RUNS].find_one(
        {"job_name": "refresh_formula_results", "status": "succeeded",
         f"metrics.{field}.formula_id": formula},
        projection={f"metrics.{field}": 1}, sort=[("started_at", -1)],
    )
    if job:
        report = job["metrics"][field]
        data["evaluation"] = {
            "asOf": report["as_of"].isoformat(), "pairedMatches": report["paired_matches"],
            "pairedRows": report["paired_rows"], "brier": report["brier"],
            "selections": report["selections"], "selectionMatches": report["selection_matches"],
            "selectionMarkets": report.get("selection_markets"),
            "earlier": report.get("earlier"), "official": report.get("official"),
            "roiLower95": report.get("roi_cluster_lower_95"), "adjustedP": report.get("adjusted_p"),
            "gates": report.get("gates"),
            "roi": report["roi_units"], "meanClvPct": report["mean_clv_pct"],
            "invalid": report["invalid"], "pending": report["pending"],
            "reviewRequired": report["status"] == "review_required",
        }
    return data


def _round(value: float | None, digits: int = 2) -> float | None:
    return None if value is None else round(value, digits)


def _ratio(numerator: float, denominator: float, *, scale: float = 1.0) -> float | None:
    return numerator / denominator * scale if denominator else None


def _evidence_level(accumulator: _Accumulator) -> str:
    matches = len(accumulator.settled_bet_matches)
    if accumulator.settled_bets >= 300 and matches >= 150:
        return "comparable"
    if accumulator.settled_bets >= 30 and matches >= 15:
        return "growing"
    return "early"


def _render_accumulator(accumulator: _Accumulator) -> dict[str, Any]:
    return {
        "formulaId": accumulator.formula_id,
        "formulaLabel": accumulator.formula_label,
        "formulaFamily": accumulator.formula_family,
        "observations": accumulator.observations,
        "shadowBets": accumulator.shadow_bets,
        "settled": accumulator.settled,
        "settledBets": accumulator.settled_bets,
        "uniqueMatches": len(accumulator.matches),
        "uniqueSettledMatches": len(accumulator.settled_bet_matches),
        "wins": accumulator.wins,
        "losses": accumulator.losses,
        "pushes": accumulator.pushes,
        "stakeUnits": _round(accumulator.stake_units),
        "pnlUnits": _round(accumulator.pnl_units),
        "roiPct": _round(
            _ratio(accumulator.pnl_units, accumulator.stake_units, scale=100.0)
        ),
        "averagePredictedProbabilityPct": _round(
            _ratio(accumulator.probability_sum, accumulator.probability_count, scale=100.0)
        ),
        "averageEvPct": _round(
            _ratio(accumulator.ev_sum, accumulator.ev_count, scale=100.0)
        ),
        "calibrationObservations": accumulator.calibration_count,
        "brierScore": _round(
            _ratio(accumulator.brier_sum, accumulator.calibration_count),
            4,
        ),
        "logLoss": _round(
            _ratio(accumulator.log_loss_sum, accumulator.calibration_count),
            4,
        ),
        "officialClvObservations": accumulator.official_clv_count,
        "averageClvPct": _round(
            _ratio(accumulator.clv_sum, accumulator.official_clv_count)
        ),
        "beatClosingLine": accumulator.beat_closing_count,
        "clvBeatRatePct": _round(
            _ratio(
                accumulator.beat_closing_count,
                accumulator.official_clv_count,
                scale=100.0,
            )
        ),
        "evidenceLevel": _evidence_level(accumulator),
    }


def _facet_rows(counts: dict[tuple[str, str], int]) -> list[dict[str, Any]]:
    rows = [
        {"value": value, "label": label, "count": count}
        for (value, label), count in counts.items()
        if value
    ]
    return sorted(rows, key=lambda row: (-row["count"], row["label"], row["value"]))


def _query_for_filters(
    *,
    formula_id: str | None,
    family: str | None,
    stat_key: str | None,
    scope: str | None,
    period: str | None,
    direction: str | None,
    league_key: str | None,
    checkpoint: str | None,
    status: str | None,
    mode: str,
) -> dict[str, Any]:
    query: dict[str, Any] = {}
    if mode == "positive_ev":
        query["valid_for_performance"] = True
    exact_filters = {
        "formula_id": formula_id,
        "formula_family": family,
        "stat_key": stat_key,
        "scope": scope,
        "period": period,
        "direction": direction,
        "league_key": league_key,
        "snapshot_label": checkpoint,
    }
    query.update({field: value for field, value in exact_filters.items() if value})
    normalized_status = str(status or "").lower()
    if normalized_status == "open":
        query["settlement_status"] = {"$in": ["pending_result", "missing_actual"]}
    elif normalized_status == "settled":
        query["settlement_status"] = "settled"
    elif normalized_status == "won":
        query["settlement_result"] = "win"
    elif normalized_status == "lost":
        query["settlement_result"] = "loss"
    elif normalized_status == "push":
        query["settlement_result"] = "push"
    elif normalized_status == "excluded":
        query["settlement_status"] = "excluded"
    return query


def read_formula_performance(
    database: Any,
    *,
    limit: int = 100,
    offset: int = 0,
    formula_id: str | None = None,
    family: str | None = None,
    stat_key: str | None = None,
    scope: str | None = None,
    period: str | None = None,
    direction: str | None = None,
    league_key: str | None = None,
    checkpoint: str | None = None,
    status: str | None = None,
    mode: str = "positive_ev",
) -> dict[str, Any]:
    normalized_mode = "all_scores" if mode == "all_scores" else "positive_ev"
    query = _query_for_filters(
        formula_id=formula_id,
        family=family,
        stat_key=stat_key,
        scope=scope,
        period=period,
        direction=direction,
        league_key=league_key,
        checkpoint=checkpoint,
        status=status,
        mode=normalized_mode,
    )
    overall, groups, facet_counts = load_performance(database, query)

    rendered_groups = [_render_accumulator(group) for group in groups.values()]
    rendered_groups.sort(
        key=lambda row: (
            -row["settledBets"],
            -row["uniqueSettledMatches"],
            str(row["formulaLabel"]),
            str(row["formulaId"]),
        )
    )
    page_limit = max(1, min(int(limit), MAX_PAGE_LIMIT))
    page_offset = max(0, int(offset))
    page_rows = rendered_groups[page_offset : page_offset + page_limit]
    return {
        "generatedAt": datetime.now(tz=UTC).isoformat().replace("+00:00", "Z"),
        "mode": normalized_mode,
        "adaptive": _adaptive_evidence(database),
        "shotCalibration": _adaptive_evidence(database, shot_model=True),
        "policyReview": _policy_evidence(database),
        "summary": _render_accumulator(overall),
        "facets": {
            name: _facet_rows(counts)
            for name, counts in facet_counts.items()
        },
        "page": {
            "limit": page_limit,
            "offset": page_offset,
            "hasMore": page_offset + len(page_rows) < len(rendered_groups),
        },
        "groups": page_rows,
    }
