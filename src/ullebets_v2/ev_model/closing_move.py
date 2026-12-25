"""S1. How the bookmaker's implied count moves from the first price to the last.

Shared by the offline test, the nightly training and the job that stores tips.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ullebets_v2.ev_model.count_model import logit

KEY = ["match_key", "stat", "scope"]
CONTROL = ["gap_total", "hours", "tilt"]
FEATURES = ["signal", *CONTROL]
SCOPES = ("all", "home", "away")
EARLIEST = 60  # minutes before kickoff
MINIMUM = 100


def describe(rows: pd.DataFrame) -> pd.DataFrame:
    """Everything known at the first price: our count against theirs, home plus away against the total, time and price."""
    rows = rows.copy()
    rows["signal"] = np.log(rows["mean"] / rows.market_mean)
    wide = rows.pivot(index=["match_key", "stat"], columns="scope", values="market_mean").reindex(columns=list(SCOPES))
    gap = np.log((wide.home + wide.away) / wide["all"]).rename("gap_total")
    rows = rows.join(gap, on=["match_key", "stat"])
    rows["gap_total"] = rows.gap_total.fillna(0) * np.where(rows.scope == "all", 1, -1)
    rows["hours"], rows["tilt"] = np.log(rows.minutes_before / 60), logit(rows.price)
    return rows


def pairs(first: pd.DataFrame, last: pd.DataFrame) -> pd.DataFrame:
    """First price with forecast, joined with the implied count of the last price."""
    last = last[KEY + ["observed", "market_mean", "minutes_before", "line", "price", "over", "under"]]
    rows = first.merge(last, on=KEY, suffixes=("", "_c"), validate="one_to_one")
    rows = rows[rows.minutes_before.ge(EARLIEST) & (rows.observed_c - rows["observed"]).ge(1800)].copy()
    rows["move"] = np.log(rows.market_mean_c / rows.market_mean)
    return describe(rows).reset_index(drop=True)


def _matrix(rows, learned):
    values = (rows[learned["features"]] - np.array(learned["mean"])) / np.array(learned["scale"])
    return np.column_stack([*(rows.scope == s for s in SCOPES), values]).astype(float)


def learn(train: pd.DataFrame, features=FEATURES) -> dict:
    """Ridge with equal match weight, one intercept per scope, standardized inputs and unit penalty."""
    weight = 1 / train.groupby("match_key").line.transform("size").to_numpy()
    mean = np.average(train[features], axis=0, weights=weight)
    scale = np.sqrt(np.average((train[features] - mean) ** 2, axis=0, weights=weight)).clip(1e-9)
    learned = dict(features=list(features), mean=mean.tolist(), scale=scale.tolist(), matches=int(train.match_key.nunique()))
    x = _matrix(train, learned)
    learned["beta"] = np.linalg.solve(x.T @ (weight[:, None] * x) + np.eye(x.shape[1]), x.T @ (weight * train.move)).tolist()
    return learned


def predict(rows: pd.DataFrame, learned: dict) -> np.ndarray:
    return _matrix(rows, learned) @ np.array(learned["beta"])


def choose(rows: pd.DataFrame, learned: dict | None) -> dict | None:
    """The side expected to shorten most. One tip per match and statistic, whatever its expected value."""
    if not learned or rows.empty or rows.minutes_before.min() < EARLIEST:
        return None
    rows = describe(rows)
    options = []
    for r, move in zip(rows.itertuples(), predict(rows, learned)):
        side, odds = ("over", r.over) if move > 0 else ("under", r.under)
        if odds > 1:
            options.append(dict(scope=r.scope, side=side, line=float(r.line), odds=float(odds), move=float(move)))
    return min(options, key=lambda o: (-abs(o["move"]), o["scope"])) if options else None
