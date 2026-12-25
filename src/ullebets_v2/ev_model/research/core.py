"""Frozen copy of the 134/135 functions, so the bench stays still while others change the live code."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import betainc, expit, gammainc, gammaln, logit

DAY = 86400
RELEASE = 3 * 3600  # a result counts as known three hours after kickoff
CLIP = 1e-6
STATS = ("cornerKicks", "shotsOnGoal", "totalShots")
SCOPES = ("all", "away", "home")


def optimize(loss, initial, bounds=None, maxiter=300):
    fit = minimize(loss, initial, jac=True, method="L-BFGS-B", bounds=bounds, options={"ftol": 1e-11, "maxiter": maxiter})
    if not np.isfinite(fit.x).all():
        raise ValueError(f"Fit failed: {fit.message}")
    return fit.x


def log_loss(y, mean, spread):
    """Negative binomial with variance spread times mean. Poisson at one. Accepts arrays."""
    y, mean, spread = np.broadcast_arrays(np.asarray(y, float), np.asarray(mean, float), np.asarray(spread, float))
    size = mean / np.maximum(spread - 1, 1e-9)
    nb = -(gammaln(y + size) - gammaln(size) - gammaln(y + 1) - size * np.log(spread) + y * np.log1p(-1 / np.maximum(spread, 1 + 1e-9)))
    return np.where(spread <= 1 + 1e-6, mean - y * np.log(mean) + gammaln(y + 1), nb)


def fit_spread(y, mean) -> float:
    return float(minimize_scalar(lambda s: log_loss(y, mean, s).mean(), bounds=(1, 6), method="bounded").x)


def over(line, mean, spread):
    """P(count > line). Accepts arrays for all three."""
    line, mean, spread = np.broadcast_arrays(np.asarray(line, float), np.asarray(mean, float), np.asarray(spread, float))
    k = np.floor(line) + 1
    wide = np.maximum(spread, 1 + 1e-6)
    return np.where(spread <= 1 + 1e-6, gammainc(k, mean), betainc(k, mean / (wide - 1), 1 - 1 / wide))


def implied_mean(line, probability, spread):
    """Mean count that gives the quoted probability of over."""
    line, probability, spread = np.broadcast_arrays(np.asarray(line, float), np.asarray(probability, float), np.asarray(spread, float))
    low, high = np.full(line.shape, 1e-3), np.full(line.shape, 200.)
    for _ in range(60):
        middle = (low + high) / 2
        above = over(line, middle, spread) > probability
        high, low = np.where(above, middle, high), np.where(above, low, middle)
    return (low + high) / 2


def fit_count_weight(market, model, y, scope, share, use_model, ridge=1.):
    """Poisson correction of the price-implied mean. One intercept per scope, one nonnegative weight."""
    offset = np.log(market)
    x = np.column_stack([*(scope == name for name in SCOPES), np.log(model) - offset]).astype(float)

    def loss(beta):
        eta = offset + x @ beta
        rate = np.exp(eta)
        return float(share @ (rate - y * eta) + ridge * beta @ beta / 2), x.T @ (share * (rate - y)) + ridge * beta

    return optimize(loss, np.zeros(4), [(None, None)] * 3 + [(0, None if use_model else 0)])


def learn_counts(train: pd.DataFrame, column="mean") -> dict:
    share = 1 / (train.groupby("match_key").line.transform("size") * train.spread).to_numpy()
    return {name: fit_count_weight(train.market_mean.to_numpy(), train[column].to_numpy(), train.actual.to_numpy(float),
                                   train.scope.to_numpy(), share, name == "blend") for name in ("control", "blend")}


def correct(rows: pd.DataFrame, beta, column="mean") -> pd.DataFrame:
    """Corrected mean count and its probability of over at the quoted line."""
    beta = np.asarray(beta)
    shift = beta[:3][np.searchsorted(SCOPES, rows.scope)]
    mean = np.exp(np.log(rows.market_mean) + shift + beta[3] * np.log(rows[column] / rows.market_mean))
    return pd.DataFrame(dict(mean=mean, probability=over(rows.line, mean, rows.spread).clip(CLIP, 1 - CLIP)), index=rows.index)


def walk_forward_counts(rows: pd.DataFrame, minimum: int = 100, column="mean") -> pd.DataFrame:
    """Daily refits of the price correction for one statistic, on results released before the day of the price."""
    out = rows.assign(day=rows.observed // DAY * DAY, control=np.nan, blend=np.nan, weight=np.nan, control_mean=np.nan, blend_mean=np.nan)
    for today, batch in out.groupby("day"):
        train = out[(out.start + RELEASE < today) & (out.day < today)]
        if train.match_key.nunique() < minimum:
            continue
        for name, beta in learn_counts(train, column).items():
            out.loc[batch.index, [name + "_mean", name]] = correct(batch, beta, column).to_numpy()
        out.loc[batch.index, "weight"] = beta[3]
    return out.dropna(subset=["blend"])


def fair_over(over_odds, under_odds):
    """Proportional removal of the margin. Without an under price: 1/odds, margin still inside."""
    raw = 1 / over_odds
    return np.where(np.isnan(under_odds), raw, raw / (raw + 1 / under_odds))


def binary_loss(y, p):
    p = np.clip(p, CLIP, 1 - CLIP)
    return -(y * np.log(p) + (1 - y) * np.log1p(-p))


__all__ = [n for n in dir() if not n.startswith("_")]
