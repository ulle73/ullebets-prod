"""Prospective 079. A one-sided price is a break-even point, not a fair price."""
from __future__ import annotations

import math

VERSION = "shot_price_calibration_079_v1"
FORMULA = f"adaptive:{VERSION}"
STATS = ("shotsOnGoal", "totalShots")
MIN_MATCHES = 100


def eligible_market(row: dict) -> bool:
    values = row.get("feature_values") or {}
    history = values.get("history_role_expected_10")
    return (
        row.get("stat_key") in STATS and row.get("direction") == "over"
        and row.get("period") == "ALL" and row["line_value"] > 0
        and values.get("over_odds") == row["offered_odds"]
        and "under_odds" in values and values["under_odds"] is None
        and math.isclose(row["market_side_probability"], 1 / row["offered_odds"], abs_tol=1e-10)
        and type(history) in (float, int) and math.isfinite(history) and history >= 0
    )


def features(row: dict) -> tuple[float, ...]:
    line = row["line_value"]
    residual = (row["predicted_win_probability"] - 1 / row["offered_odds"]) / 0.1
    history = (row["feature_values"]["history_role_expected_10"] - line) / math.sqrt(line)
    return (1.0, 1.0 if row["stat_key"] == "shotsOnGoal" else -1.0,
            min(2.0, max(-2.0, residual)), min(2.0, max(-2.0, history)))


def fit_coefficients(samples: list[tuple]) -> dict:
    # Heavy numerical dependencies are only installed on training runners.
    import numpy as np
    from scipy.optimize import minimize
    from scipy.special import expit

    rows, outcomes, weights = zip(*samples)
    x = np.asarray([features(row) for row in rows])
    offset = np.asarray([-math.log(row["offered_odds"] - 1) for row in rows])
    y = np.asarray(outcomes)
    w = np.asarray(weights)

    def estimate(columns: int) -> list[float]:
        design = x[:, :columns]
        ridge = np.asarray([1.0, 4.0, 4.0, 4.0])[:columns]

        def loss(beta):
            z = offset + design @ beta
            penalty = ridge * beta
            value = w @ (np.logaddexp(0.0, z) - y * z) + 0.5 * (beta @ penalty)
            gradient = design.T @ (w * (expit(z) - y)) + penalty
            return value, gradient

        opt = minimize(loss, np.zeros(columns), method="BFGS", jac=True)
        if not opt.success or not np.isfinite(opt.x).all():
            raise ValueError(f"Shot calibration did not converge: {opt.message}")
        return opt.x.tolist()

    return {"control": estimate(2), "coefficients": estimate(4)}


def probabilities(row: dict, model: dict) -> tuple[float, float]:
    values = features(row)
    offset = -math.log(row["offered_odds"] - 1)

    def estimate(beta, columns):
        z = offset + math.fsum(x * b for x, b in zip(values[:columns], beta, strict=True))
        if not math.isfinite(z):
            raise ValueError("Non-finite shot prediction")
        return 1 / (1 + math.exp(-z))

    return estimate(model["coefficients"], 4), estimate(model["control"], 2)
