"""Paired, match-weighted assessment of prospective calibrations."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
import math
from statistics import fmean

from scipy.stats import t

from ullebets_v2.ev_model.adaptive import FORMULA, VERIFIED, VERSION
from ullebets_v2.ev_model.shot_calibration import FORMULA as SHOT_FORMULA, VERSION as SHOT_VERSION
from ullebets_v2.formula_journal.results import _result_fingerprint

COMPARISONS = 455
VERIFIED_CORNER = f"adaptive:{VERIFIED[VERSION]}"
VERIFIED_SHOT = f"adaptive:{VERIFIED[SHOT_VERSION]}"
PROBABILITIES = ("predicted_win_probability", "v6_probability", "market_probability")


def evaluate(rows, *, now: datetime, formula: str = FORMULA) -> dict:
    paired = formula in (VERIFIED_CORNER, VERIFIED_SHOT)
    if formula not in (FORMULA, SHOT_FORMULA) and not paired:
        raise ValueError("Unknown prospective formula")
    is_shot = formula in (SHOT_FORMULA, VERIFIED_SHOT)
    fields = (*PROBABILITIES, "price_control_probability") if is_shot else PROBABILITIES
    names = ("adaptive", "v6", "market", "control") if is_shot else ("adaptive", "v6", "market")
    if paired:
        fields += ("reference_probability",)
        names += ("reference",)
        if is_shot:
            fields += ("reference_control_probability",)
            names += ("reference_control",)
    losses = defaultdict(list)
    stakes = defaultdict(list)
    markets = set()
    seen = set()
    clv = []
    earlier = invalid = pending = 0
    for row in rows:
        key = row["source_score_key"]
        if (key in seen or row.get("formula_id") != formula
                or (paired and (not row.get("reference_fit_id")
                                or row["reference_fit_id"] == row.get("artifact_sha256")))
                or row.get("source_type") != "adaptive_model"
                or row.get("result_fingerprint_sha256") != _result_fingerprint(row)
                or row.get("domain_status") != "in_domain"
                or row.get("valid_for_comparison") is not True
                or not row["odds_snapshot_time"] <= row["prediction_created_at"] < row["match_start_time"]):
            invalid += 1
            continue
        seen.add(key)
        if row.get("settlement_status") in {"pending_result", "missing_actual"}:
            pending += 1
            continue
        if (row["match_start_time"] >= now or row.get("settlement_valid_for_calibration") is not True
                or row.get("settlement_result") not in {"win", "loss"}
                or row.get("timing_status") != "prematch_valid"
                or any(type(row.get(p)) not in (float, int) or not 0 <= row[p] <= 1 for p in fields)):
            invalid += 1
            continue
        match = row["match_key"]
        y = int(row["settlement_result"] == "win")
        losses[match].append(tuple((row[p] - y) ** 2 for p in fields))
        if not row["is_positive_ev"]:
            continue
        if row["valid_for_performance"] is not True or row["stake_units"] != 1:
            invalid += 1
            continue
        stakes[match].append(row["pnl_units"])
        # A new price is a new virtual observation of the same outcome.
        # Report exposure separately without changing the registered test.
        markets.add((match, row["stat_key"], row["period"], row["scope"], row["direction"], row["line_value"]))
        if row["snapshot_label"] == "T_MINUS_10M":
            continue
        earlier += 1
        if row.get("official_clv"):
            if (row.get("closing_snapshot_label") == "T_MINUS_10M"
                    and row["prediction_created_at"] < row["closing_snapshot_time"] < row["match_start_time"]
                    and math.isfinite(row["clv_pct"])):
                clv.append(row["clv_pct"])
            else:
                invalid += 1

    brier = {
        key: fmean(fmean(row[i] for row in group) for group in losses.values()) if losses else None
        for i, key in enumerate(names)
    }
    count = sum(map(len, stakes.values()))
    matches = len(stakes)
    roi = sum(map(math.fsum, stakes.values())) / count if count else None
    lower = adjusted = None
    if matches >= 2:
        # Sandwich SE for the unit-stake mean. Prices from a single fixture
        # form one cluster regardless of side, line or checkpoint.
        residuals = [math.fsum(group) - roi * len(group) for group in stakes.values()]
        se = math.sqrt(matches / (matches - 1) * math.fsum(r*r for r in residuals)) / count
        if se > 0:
            lower = float(roi - t.ppf(0.975, matches - 1) * se)
            comparisons = 458 if paired else (456 if is_shot else COMPARISONS)
            adjusted = min(1.0, float(t.sf(roi / se, matches - 1)) * comparisons)
    coverage = len(clv) / earlier if earlier else None
    mean_clv = fmean(clv) if clv else None
    gates = {
        "sample": count >= 300 and matches >= 150,
        "brier": bool(losses and all(brier["adaptive"] < brier[name] for name in names[1:])),
        "closing": bool(coverage and coverage >= 0.8 and mean_clv > 0),
        "roi": lower is not None and lower > 0 and adjusted < 0.05,
        "integrity": invalid == 0,
    }
    return {
        "formula_id": formula, "as_of": now, "shadow_only": True,
        "status": "review_required" if all(gates.values()) else "unproven",
        "gates": gates, "pending": pending, "invalid": invalid,
        "paired_rows": sum(map(len, losses.values())), "paired_matches": len(losses),
        "brier": brier, "selections": count, "selection_matches": matches,
        "selection_markets": len(markets),
        "roi_units": roi, "roi_cluster_lower_95": lower, "adjusted_p": adjusted,
        "earlier": earlier, "official": len(clv), "coverage": coverage, "mean_clv_pct": mean_clv,
    }
