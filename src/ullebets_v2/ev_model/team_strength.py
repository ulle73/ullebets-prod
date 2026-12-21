"""Experiment 080. Learn opponent-adjusted counts, then price the residual."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, gammainc, logit
from threadpoolctl import threadpool_limits

DAY = 86400
STATS = ("cornerKicks", "shotsOnGoal", "totalShots")
IDENTITY = ["match_key", "stat", "home", "away", "start"]


def _optimize(loss, initial, bounds=None):
    fit = minimize(loss, initial, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"ftol": 1e-11, "maxiter": 300})
    if not fit.success or not np.isfinite(fit.x).all():
        raise ValueError(f"Strength model fit failed: {fit.message}")
    return fit.x


def fit_rates(history: pd.DataFrame, cutoff: float) -> pd.DataFrame:
    """One Poisson regression per statistic. Each game contributes two counts."""
    if history.empty or history.available.max() >= cutoff or history.stat.nunique() != 1:
        raise ValueError("Expected earlier counts for a single statistic")
    teams, index = np.unique(np.r_[history.home, history.away], return_inverse=True)
    n = len(teams)
    attack = index
    defence = np.roll(index, len(history))
    venue = np.repeat([0, 1], len(history))
    y = np.r_[history.h, history.a].astype(float)
    weight = np.tile(np.exp2((history.start.to_numpy() - cutoff) / (180 * DAY)), 2)
    base = np.bincount(venue, weights=y * weight) / np.bincount(venue, weights=weight)
    # The per-coefficient information in one Poisson game is its mean.
    ridge = np.r_[0., 0., np.full(2 * n, 8 * base.mean())]

    def loss(beta):
        eta = beta[venue] + beta[2 + attack] + beta[2 + n + defence]
        rate = np.exp(eta)
        error = weight * (rate - y)
        gradient = np.concatenate([
            np.bincount(k, weights=error) for k in (venue, attack, defence)
        ])
        penalty = ridge * beta
        return float(weight @ (rate - y * eta) + beta @ penalty / 2), gradient + penalty

    beta = _optimize(loss, np.r_[np.log(base.clip(min=1e-6)), np.zeros(2 * n)])
    return pd.DataFrame(dict(home_base=beta[0], away_base=beta[1],
                             attack=beta[2:2+n], defence=beta[2+n:],
                             games=np.bincount(index)), index=teams)


def _predict_counts(history, prices, cutoff):
    rates = fit_rates(history, cutoff)
    home = rates.reindex(prices.home).set_axis(prices.index)
    away = rates.reindex(prices.away).set_axis(prices.index)
    ready = (home.games >= 5) & (away.games >= 5)
    h = np.exp(home.home_base + home.attack + away.defence)
    a = np.exp(away.away_base + away.attack + home.defence)
    mean = h.where(prices.scope != "away", 0) + a.where(prices.scope != "home", 0)
    # P(X > k) = regularized lower incomplete gamma(k+1, mean).
    tail = gammainc(np.floor(prices.line) + 1, mean)
    signal = logit(tail.clip(1e-6, 1 - 1e-6)) - logit(prices.price)
    return prices.assign(mean=mean, signal=signal, latest_input=history.available.max())[ready]


def _design(frame):
    return np.column_stack([*(frame.stat == name for name in STATS), frame.signal])


def _calibrate(train, use_strength):
    x = _design(train)
    offset = logit(train.price.to_numpy())
    y = train.y.to_numpy()
    weight = 1 / train.groupby("match_key").key.transform("size").to_numpy()

    def loss(beta):
        eta = offset + x @ beta
        value = weight @ (np.logaddexp(0., eta) - y * eta) + beta @ beta / 2
        return value, x.T @ (weight * (expit(eta) - y)) + beta

    return _optimize(loss, np.zeros(x.shape[1]),
                     [(None, None)] * len(STATS) + [(0, None if use_strength else 0)])


def _validate(counts, prices):
    values = counts[["h", "a"]].to_numpy(dtype=float)
    if (not np.isfinite(values).all() or (values < 0).any() or (values % 1 != 0).any()
            or counts.duplicated(["match_key", "stat"]).any()
            or counts.isna().any().any() or not counts.stat.isin(STATS).all()
            or not (counts.available >= counts.start + 10800).all()):
        raise ValueError("Invalid history or availability")
    if (prices.key.duplicated().any() or prices.isna().any().any()
            or prices.duplicated(["match_key", "observed", "scope", "line", "stat"]).any()
            or not prices.scope.isin(["home", "away", "all"]).all()
            or not prices.stat.isin(STATS).all()
            or not (prices.observed < prices.start).all()
            or not ((prices.line > 0) & (prices.line % 1 == .5)).all()
            or not prices.price.between(0, 1, inclusive="neither").all()
            or not prices.v6.between(0, 1).all()
            or not (np.isfinite(prices.odds) & (prices.odds > 1)).all()):
        raise ValueError("Invalid score")
    identities = pd.concat([frame[["match_key", "home", "away", "start"]]
                            for frame in (counts, prices)]).drop_duplicates()
    if identities.match_key.duplicated().any() or (identities.home == identities.away).any():
        raise ValueError("Inconsistent match identity")


def replay(counts: pd.DataFrame, prices: pd.DataFrame):
    """Daily refits. Keep late or missing outcomes out of the calibration set."""
    _validate(counts, prices)
    features = []
    with threadpool_limits(limits=1):
        for (day, stat), batch in prices.groupby([prices.observed // DAY, "stat"]):
            cutoff = day * DAY
            history = counts[(counts.stat == stat) & (counts.available < cutoff)]
            if not history.empty:
                features.append(_predict_counts(history, batch, cutoff))
        if not features:
            raise ValueError("No previous counts")
        frame = pd.concat(features, ignore_index=True).merge(
            counts, on=IDENTITY, how="left", validate="many_to_one")
        actual = np.select([frame.scope == "home", frame.scope == "away"],
                           [frame.h, frame.a], default=frame.h + frame.a)
        frame["y"] = np.where(np.isfinite(actual), (actual > frame.line).astype(float), np.nan)
        frame["day"] = frame.observed // DAY * DAY
        for day, batch in frame.groupby("day"):
            train = frame[(frame.available < day) & (frame.day < day)]
            sizes = train.groupby("stat").match_key.nunique()
            eligible = batch[batch.stat.isin(sizes[sizes >= 30].index)]
            if eligible.empty:
                continue
            for name in ("control", "strength"):
                beta = _calibrate(train, name == "strength")
                probability = expit(logit(eligible.price) + _design(eligible) @ beta)
                frame.loc[eligible.index, name] = probability
            frame.loc[eligible.index, "strength_weight"] = beta[-1]
            frame.loc[eligible.index, "latest_grade"] = train.available.max()
    if "strength" not in frame:
        raise ValueError("Insufficient calibration history")
    return frame


def evaluate(frame, until):
    predictions = frame.dropna(subset=["strength"])
    if not ((predictions.latest_input < predictions.day)
            & (predictions.latest_grade < predictions.day)).all():
        raise ValueError("Lookahead in training data")
    graded = predictions[predictions.available < until]
    if graded.empty:
        raise ValueError("No graded predictions")
    columns = ["strength", "price", "control", "v6"]
    losses = graded[columns].sub(graded.y, axis=0).pow(2).groupby(graded.match_key).mean()
    mean = losses.mean()
    intervals = {}
    for comparator in ("control", "price", "v6"):
        diff = (losses.strength - losses[comparator]).to_numpy()
        draws = np.random.default_rng(80).choice(diff, size=(10000, len(diff)))
        intervals[comparator] = np.quantile(draws.mean(axis=1), [.025, .975]).tolist()
    selected = graded[graded.strength * graded.odds > 1]
    passed = (len(losses) >= 150 and mean.strength < mean.drop("strength").min()
              and intervals["control"][1] < 0)
    return dict(feature_rows=len(frame), predicted=len(predictions), graded=len(graded),
                matches=len(losses), brier=mean.to_dict(), paired_ci=intervals,
                positive_prices=len(selected), positive_matches=selected.match_key.nunique(),
                positive_markets=len(selected.drop_duplicates(["match_key", "stat", "scope", "line"])),
                estimated_ev=float((selected.odds * selected.strength - 1).mean()) if len(selected) else None,
                virtual_roi=float((selected.odds * selected.y - 1).mean()) if len(selected) else None,
                screen_passed=bool(passed))
