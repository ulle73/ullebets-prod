"""119. Compare ordered count and binary likelihood with an identical price anchor."""
import numpy as np
from scipy.optimize import minimize
from scipy.special import log_ndtr, ndtr, ndtri
from threadpoolctl import threadpool_limits

from ullebets_v2.ev_model.price_coherence import balanced
from ullebets_v2.ev_model.team_errors import prepare_prices

LOG_NORMAL = .5 * np.log(2 * np.pi)


def first_balanced(history):
    starts = history.groupby(["match_key", "scope"])["observed"].transform("min")
    return balanced(history[history.observed == starts])


def intervals(frame, *, binary):
    boundary = 2 * np.sqrt(frame.line.to_numpy())
    if binary:
        over = frame.y.to_numpy() == 1
        return np.where(over, boundary, -np.inf), np.where(over, np.inf, boundary)
    actual = (frame.h.where(frame.scope != "away", 0) + frame.a.where(frame.scope != "home", 0)).to_numpy()
    if (not np.isfinite(actual).all() or (actual < 0).any() or (actual % 1).any()
            or not np.array_equal(actual > frame.line.to_numpy(), frame.y.to_numpy())):
        raise ValueError("Invalid count or side")
    lower = np.where(actual == 0, -np.inf, 2 * np.sqrt(np.maximum(0., actual - .5)))
    return lower, 2 * np.sqrt(actual + .5)


def likelihood(theta, x, anchor, bounds, weights):
    position, spread = np.split(theta, 2)
    mean = anchor + x @ position
    log_sd = np.tanh(x @ spread)
    precision = np.exp(-log_sd)
    lo, hi = [(edge - mean) * precision for edge in bounds]
    # Reflect upper-tail intervals to avoid subtracting two CDFs near one.
    a = log_ndtr(np.where(lo > 0, -lo, hi))
    b = log_ndtr(np.where(lo > 0, -hi, lo))
    log_mass = a + np.log(-np.expm1(b - a))

    def ratio(z):
        return np.exp(-.5 * z ** 2 - LOG_NORMAL - log_mass)

    left, right = ratio(lo), ratio(hi)
    location = (left - right) * precision
    scale = (np.where(np.isfinite(lo), lo, 0.) * left
             - np.where(np.isfinite(hi), hi, 0.) * right) * (1 - log_sd ** 2)
    gradient = np.r_[x.T @ (weights * location), x.T @ (weights * scale)]
    return -weights @ log_mass + 5 * (theta @ theta), 10 * theta - gradient


def design(train, test):
    weights = 1 / train.groupby("match_key").price.transform("size").to_numpy()

    def columns(rows):
        return np.log(np.column_stack([rows.line, (rows.start - rows.observed) / 3600]))

    history = columns(train)
    center = np.average(history, axis=0, weights=weights)
    sd = np.sqrt(np.average((history - center) ** 2, axis=0, weights=weights))
    active = sd > 1e-8

    def transform(rows):
        scaled = (columns(rows)[:, active] - center[active]) / sd[active]
        return np.column_stack([np.ones(len(rows)), rows.scope == "home", rows.scope == "all", scaled])

    return transform(train), transform(test), weights


def probability(theta, x, price):
    position, spread = np.split(theta, 2)
    return ndtr((ndtri(price) + x @ position) * np.exp(-np.tanh(x @ spread)))


def forecast(history, quotes):
    seed = first_balanced(history)
    batch, frame = prepare_prices(seed, quotes, additional=["h", "a", "line"])
    with threadpool_limits(limits=1):
        for day, test in batch.groupby("day"):
            train = frame[frame.available < day]
            if not (train.observed < day).all() or train.match_key.nunique() < 50:
                raise ValueError("Insufficient earlier calibration data")
            x, z, weights = design(train, test)
            anchor = 2 * np.sqrt(train.line.to_numpy()) + ndtri(train.price.to_numpy())
            batch.loc[test.index, "train_end"] = train.available.max()
            batch.loc[test.index, "train_matches"] = train.match_key.nunique()
            for model in ("control", "candidate"):
                bounds = intervals(train, binary=model == "control")
                fit = minimize(likelihood, np.zeros(2 * x.shape[1]), args=(x, anchor, bounds, weights),
                               method="L-BFGS-B", jac=True)
                if not fit.success or not np.isfinite(fit.x).all():
                    raise ValueError(f"Ordinal fit failed: {fit.message}")
                batch.loc[test.index, model] = probability(fit.x, z, test.price.to_numpy())
    if not np.isfinite(batch[["candidate", "control"]]).all().all():
        raise ValueError("Invalid probability")
    return batch
