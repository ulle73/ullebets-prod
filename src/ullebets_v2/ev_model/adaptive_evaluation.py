"""Paired, match-weighted assessment of prospective calibrations."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
import math
from statistics import fmean

from scipy.stats import t

from ullebets_v2.ev_model.adaptive import FORMULA, VERIFIED, VERSION
from ullebets_v2.ev_model.shot_calibration import FORMULA as SHOT_FORMULA, VERSION as SHOT_VERSION, STATS
from ullebets_v2.formula_journal.results import _result_fingerprint

COMPARISONS = 455
VERIFIED_CORNER = f"adaptive:{VERIFIED[VERSION]}"
VERIFIED_SHOT = f"adaptive:{VERIFIED[SHOT_VERSION]}"
PROBABILITIES = ("predicted_win_probability", "v6_probability", "market_probability")


@dataclass
class _Sample:
    losses: dict = field(default_factory=lambda: defaultdict(list))
    stakes: dict = field(default_factory=lambda: defaultdict(list))
    markets: set = field(default_factory=set)
    clv: list = field(default_factory=list)
    earlier: int = 0
    pending: int = 0

    def metrics(self, names):
        brier = {
            key: fmean(fmean(row[i] for row in group) for group in self.losses.values()) if self.losses else None
            for i, key in enumerate(names)
        }
        count = sum(map(len, self.stakes.values()))
        return {
            "pending": self.pending, "paired_rows": sum(map(len, self.losses.values())),
            "paired_matches": len(self.losses), "brier": brier,
            "selections": count, "selection_matches": len(self.stakes), "selection_markets": len(self.markets),
            "roi_units": sum(map(math.fsum, self.stakes.values())) / count if count else None,
            "earlier": self.earlier, "official": len(self.clv),
            "coverage": len(self.clv) / self.earlier if self.earlier else None,
            "mean_clv_pct": fmean(self.clv) if self.clv else None,
        }


def evaluate(rows, *, now: datetime, formula: str = FORMULA, on_grade=None) -> dict:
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
    pooled = _Sample()
    # These are descriptive slices only. Apply the registered gates once, to the pooled sample.
    slices = ({(stat, "ALL"): _Sample() for stat in STATS} if is_shot
              else {("cornerKicks", period): _Sample() for period in ("ALL", "1ST", "2ND")})
    seen = set()
    invalid = 0
    for row in rows:
        key = row["source_score_key"]
        market = (row.get("stat_key"), row.get("period"))
        if (key in seen or row.get("formula_id") != formula or market not in slices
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
        samples = (pooled, slices[market])
        if row.get("settlement_status") in {"pending_result", "missing_actual"}:
            for sample in samples:
                sample.pending += 1
            continue
        if (row["match_start_time"] >= now or row.get("settlement_valid_for_calibration") is not True
                or row.get("settlement_result") not in {"win", "loss"}
                or row.get("timing_status") != "prematch_valid"
                or any(type(row.get(p)) not in (float, int) or not 0 <= row[p] <= 1 for p in fields)):
            invalid += 1
            continue
        match = row["match_key"]
        if on_grade is not None:
            on_grade(row)
        y = int(row["settlement_result"] == "win")
        loss = tuple((row[p] - y) ** 2 for p in fields)
        for sample in samples:
            sample.losses[match].append(loss)
        if not row["is_positive_ev"]:
            continue
        if row["valid_for_performance"] is not True or row["stake_units"] != 1:
            invalid += 1
            continue
        # A new price is a new virtual observation of the same outcome.
        # Report exposure separately without changing the registered test.
        for sample in samples:
            sample.stakes[match].append(row["pnl_units"])
            sample.markets.add((match, *market, row["scope"], row["direction"], row["line_value"]))
        if row["snapshot_label"] == "T_MINUS_10M":
            continue
        for sample in samples:
            sample.earlier += 1
        if row.get("official_clv"):
            if (row.get("closing_snapshot_label") == "T_MINUS_10M"
                    and row["prediction_created_at"] < row["closing_snapshot_time"] < row["match_start_time"]
                    and math.isfinite(row["clv_pct"])):
                for sample in samples:
                    sample.clv.append(row["clv_pct"])
            else:
                invalid += 1

    metrics = pooled.metrics(names)
    count, matches = metrics["selections"], metrics["selection_matches"]
    brier, roi = metrics["brier"], metrics["roi_units"]
    lower = adjusted = None
    if matches >= 2:
        # Sandwich SE for the unit-stake mean. Prices from a single fixture
        # form one cluster regardless of side, line or checkpoint.
        residuals = [math.fsum(group) - roi * len(group) for group in pooled.stakes.values()]
        se = math.sqrt(matches / (matches - 1) * math.fsum(r*r for r in residuals)) / count
        if se > 0:
            lower = float(roi - t.ppf(0.975, matches - 1) * se)
            comparisons = 458 if paired else (456 if is_shot else COMPARISONS)
            adjusted = min(1.0, float(t.sf(roi / se, matches - 1)) * comparisons)
    coverage, mean_clv = metrics["coverage"], metrics["mean_clv_pct"]
    gates = {
        "sample": count >= 300 and matches >= 150,
        "brier": bool(pooled.losses and all(brier["adaptive"] < brier[name] for name in names[1:])),
        "closing": bool(coverage and coverage >= 0.8 and mean_clv > 0),
        "roi": lower is not None and lower > 0 and adjusted < 0.05,
        "integrity": invalid == 0,
    }
    return {
        "formula_id": formula, "as_of": now, "shadow_only": True,
        "status": "review_required" if all(gates.values()) else "unproven",
        "gates": gates, "invalid": invalid, **metrics,
        "roi_cluster_lower_95": lower, "adjusted_p": adjusted,
        "market_diagnostics": [
            {"stat_key": stat, "period": period, **sample.metrics(names)}
            for (stat, period), sample in slices.items()
        ],
    }
