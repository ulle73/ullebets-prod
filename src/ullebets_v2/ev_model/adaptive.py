"""Forward-only calibration. No access to the production selection registry."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from hashlib import sha256
import json
import math
from typing import Any

from ullebets_v2.ev_model import shot_calibration as shots
from ullebets_v2.forward_timing import to_utc_datetime
from ullebets_v2.formula_journal.observations import _finish_observation, _market_fields
from ullebets_v2.settlement.common import normalize_scope, result_is_finished

BASE = "ev_scope_interaction_recency45_asof_capped_v6_shadow"
VERSION = "corner_market_calibration_078_v1"
FORMULA = f"adaptive:{VERSION}"
MIN_MATCHES = 30
VERIFIED = {VERSION: "corner_receipts_097_v1", shots.VERSION: "shot_receipts_097_v1"}
VERSIONS = (VERSION, shots.VERSION, *VERIFIED.values())


def eligible(row: dict, artifact_sha: str, *, version: str = VERSION) -> bool:
    observed, scored, kickoff = (
        to_utc_datetime(row.get(field))
        for field in ("odds_snapshot_time", "score_created_at", "match_start_time")
    )
    market = row.get("market_side_probability")
    probability = row.get("predicted_win_probability")
    return bool(
        row.get("model_id") == BASE and row.get("artifact_sha256") == artifact_sha
        and row.get("formula_domain_status") == "in_domain"
        and row.get("valid_for_policy_evaluation") is True
        and row.get("invalid_for_model") is False
        and observed and scored and kickoff and observed <= scored < kickoff
        and row.get("direction") in ("over", "under")
        and float(row["line_value"]) % 1 == 0.5
        and isinstance(market, (float, int)) and 0 < market < 1
        and isinstance(probability, (float, int)) and 0 <= probability <= 1
        and math.isfinite(row["offered_odds"]) and row["offered_odds"] > 1
        and ((version == VERSION and row.get("stat_key") == "cornerKicks")
             or (version == shots.VERSION and shots.eligible_market(row)))
    )


def fit(scores: list[dict], results: list[dict], stats: list[dict], *,
        cutoff: datetime, artifact_sha: str, version: str = VERSION) -> dict:
    model, _ = fit_with_support(scores, results, stats, cutoff=cutoff,
                                artifact_sha=artifact_sha, version=version)
    return model


def training_samples(scores: list[dict], results: list[dict], stats: list[dict], *,
                     cutoff: datetime, artifact_sha: str, version: str) -> tuple[dict, dict]:
    """Return grouped samples and the fingerprint/actual pairs used by the frozen digest."""
    if version not in (VERSION, shots.VERSION):
        raise ValueError("Unknown calibration protocol")
    stat_keys = shots.STATS if version == shots.VERSION else ("cornerKicks",)
    finished = {
        row["match_key"]: row for row in results
        if result_is_finished(row) and to_utc_datetime(row.get("fetched_at"))
        and to_utc_datetime(row["fetched_at"]) < cutoff
    }
    actuals = {}
    for stat in stats:
        if stat["stat_key"] not in stat_keys:
            continue
        key = (stat["match_key"], stat["stat_key"], stat["period"], normalize_scope(stat["scope"]))
        value = stat.get("actual_value")
        if value is not None and value != actuals.setdefault(key, value):
            raise ValueError(f"Conflicting actuals for {key}")
    by_match = defaultdict(list)
    evidence = {}
    for row in sorted(scores, key=lambda score: score["score_key"]):
        if not eligible(row, artifact_sha, version=version):
            continue
        match = row["match_key"]
        start = to_utc_datetime(row["match_start_time"])
        if not cutoff - timedelta(days=90) <= start <= cutoff - timedelta(hours=3):
            continue
        if match not in finished or to_utc_datetime(finished[match]["fetched_at"]) < start:
            continue
        actual = actuals.get((match, row["stat_key"], row["period"], normalize_scope(row["scope"])))
        if not isinstance(actual, (float, int)) or not math.isfinite(actual) or actual < 0 or actual % 1:
            continue
        y = int((actual > row["line_value"]) == (row["direction"] == "over"))
        identity = row["score_key"]
        sample = (row["score_fingerprint_sha256"], actual)
        if identity in evidence:
            if evidence[identity] != sample:
                raise ValueError("Conflicting training score")
            continue
        evidence[identity] = sample
        by_match[match].append((row, y, start))
    return by_match, evidence


def model_fingerprint(doc: dict) -> str:
    payload = {k: v for k, v in doc.items() if k != "_id"}
    return sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def training_digest(evidence: dict) -> str:
    return sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()


def fit_with_support(scores: list[dict], results: list[dict], stats: list[dict], *,
                     cutoff: datetime, artifact_sha: str, version: str = VERSION) -> tuple[dict, dict]:
    """Report support from the exact selected samples outside the frozen artifact."""
    by_match, evidence = training_samples(scores, results, stats, cutoff=cutoff,
                                          artifact_sha=artifact_sha, version=version)
    stat_keys = shots.STATS if version == shots.VERSION else ("cornerKicks",)
    info = {"version": version, "artifact_sha256": artifact_sha, "cutoff": cutoff,
            "matches": len(by_match), "rows": len(evidence)}
    support = {}
    for stat_key in stat_keys:
        rows = [r for samples in by_match.values() for r, _, _ in samples if r["stat_key"] == stat_key]
        support[stat_key] = {
            "matches": len({r["match_key"] for r in rows}),
            "offers": len({(r["match_key"], r["offer_key"]) for r in rows}),
            "rows": len(rows),
        }
    minimum = shots.MIN_MATCHES if version == shots.VERSION else MIN_MATCHES
    if len(by_match) < minimum:
        return {**info, "status": "insufficient_history"}, support
    info.update(status="shadow_only", training_digest=training_digest(evidence))
    numerator, denominator = 0.0, 0.01
    shot_samples = []
    for samples in by_match.values():
        weight = 2 ** (-(cutoff - samples[0][2]).total_seconds() / (45 * 86400))
        if version == shots.VERSION:
            shot_samples.extend((row, y, weight / len(samples)) for row, y, _ in samples)
            continue
        deltas = [(row["predicted_win_probability"] - row["market_side_probability"],
                   y - row["market_side_probability"]) for row, y, _ in samples]
        numerator += weight * math.fsum(d * residual for d, residual in deltas) / len(samples)
        denominator += weight * math.fsum(d ** 2 for d, _ in deltas) / len(samples)
    if version == shots.VERSION:
        return {**info, "trained_stats": sorted({row["stat_key"] for row, _, _ in shot_samples}),
                **shots.fit_coefficients(shot_samples)}, support
    return {**info, "v6_weight": min(1.0, max(0.0, numerator / denominator))}, support


def predict_asof(scores: list[dict], models: list[dict], *, now: datetime,
                 fixtures: dict[str, dict[str, Any]]) -> list[dict]:
    # If fitting overlaps scoring, use the model that existed at quote time.
    docs = []
    for version in VERSIONS:
        remaining = list(scores)
        # A newer insufficient sample suspends its pair, without falling back to an old fit.
        candidates = [m for m in models if m.get("version") == version
                      and (m.get("status") == "shadow_only" or version in VERIFIED.values())]
        for model in sorted(candidates, key=lambda row: row["fitted_at"], reverse=True):
            ready, earlier = [], []
            for row in remaining:
                observed = to_utc_datetime(row.get("odds_snapshot_time"))
                if observed:
                    (ready if model["fitted_at"] < observed else earlier).append(row)
            if ready:
                docs.extend(predict(ready, model, now=now, fixtures=fixtures))
            remaining = earlier
            if not remaining:
                break
    return docs


def predict(scores: list[dict], model: dict, *, now: datetime,
            fixtures: dict[str, dict[str, Any]]) -> list[dict]:
    version = model.get("version")
    if version in VERIFIED.values() and model.get("status") == "shadow_only":
        return _paired_predictions(scores, model, now=now, fixtures=fixtures)
    if model.get("status") != "shadow_only" or version not in (VERSION, shots.VERSION):
        return []
    created = now.replace(microsecond=now.microsecond // 1000 * 1000)
    docs = []
    for row in scores:
        if not eligible(row, model["artifact_sha256"], version=version):
            continue
        observed = to_utc_datetime(row["odds_snapshot_time"])
        if not (model["cutoff"] <= model["fitted_at"] < observed
                <= to_utc_datetime(row["score_created_at"]) <= created
                < to_utc_datetime(row["match_start_time"])):
            continue
        market = row["market_side_probability"]
        base = row["predicted_win_probability"]
        extra = {}
        if version == shots.VERSION:
            # Never extrapolate a stat-type effect to a category absent at fit.
            if row["stat_key"] not in model["trained_stats"]:
                continue
            probability, control = shots.probabilities(row, model)
            extra["price_control_probability"] = control
            label = "Skott och pris (079)"
        else:
            probability = market + model["v6_weight"] * (base - market)
            label = "V6 + marknad (078)"
        ev = probability * row["offered_odds"] - 1
        docs.append(_finish_observation({
            **_market_fields(row, fixtures.get(row["match_key"], {})),
            "source_type": "adaptive_model", "source_score_key": row["score_key"],
            "formula_id": f"adaptive:{version}", "formula_version": version,
            "formula_family": "adaptive", "formula_label": label,
            "model_id": version, "artifact_sha256": model["_id"], **extra,
            "v6_probability": base, "market_probability": market,
            "predicted_win_probability": probability, "expected_roi_units": ev,
            "expected_ev_pct": ev * 100, "domain_status": "in_domain",
            "valid_for_comparison": True, "is_positive_ev": ev > 0,
            "shadow_stake_units": float(ev > 0), "exclusion_reason": None if ev > 0 else "not_positive_ev",
            "prediction_created_at": created, "journaled_at": created,
        }))
    return docs


def _paired_predictions(scores, model, *, now, fixtures):
    reference = model["reference"]
    parent = reference["version"]
    version = model["version"]
    if (VERIFIED.get(parent) != version or model["cutoff"] != reference["cutoff"]
            or model["_id"] != model_fingerprint(model) or reference["_id"] != model_fingerprint(reference)
            or model["artifact_sha256"] != reference["artifact_sha256"]
            or reference["fitted_at"] >= model["fitted_at"] or reference["status"] != "shadow_only"):
        raise ValueError("Mismatched receipt comparison")
    original = {r["source_score_key"]: r for r in predict(scores, reference, now=now, fixtures=fixtures)}
    audited = predict(scores, {**model, "version": parent}, now=now, fixtures=fixtures)
    paired = []
    for row in audited:
        prior = original.get(row["source_score_key"])
        if prior is None:
            raise ValueError("No matching original prediction")
        row.update(formula_id=f"adaptive:{version}", formula_version=version, model_id=version,
                   formula_label="Skott (097)" if parent == shots.VERSION else "Hörnor (097)",
                   reference_fit_id=reference["_id"],
                   reference_probability=prior["predicted_win_probability"])
        if parent == shots.VERSION:
            row["reference_control_probability"] = prior["price_control_probability"]
        paired.append(_finish_observation(row))
    return paired
