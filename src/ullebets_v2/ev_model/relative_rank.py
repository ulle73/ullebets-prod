"""110. Conditional ranking within simultaneous team and match price triples."""
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit, log_softmax
from threadpoolctl import threadpool_limits

from ullebets_v2.ev_model.player_signal import paired_design, predict
from ullebets_v2.ev_model.price_coherence import DAY, GROUP, probabilities, triples

COLUMNS = ["log_price", "signal", "delta"]
FLAGS = ["intercept", "total"]


def ranking_loss(beta, features, offset, labels, weight):
    logits = (offset + features @ beta).reshape(-1, 3)
    y = labels.reshape(-1, 3)
    hits = y.sum(axis=1, keepdims=True)
    direction = np.where(hits == 1, 1., np.where(hits == 2, -1., 0.))
    target = np.where(direction == 1, y, 1 - y)
    log_prob = log_softmax(direction * logits, axis=1)
    w = weight.reshape(-1, 3).sum(axis=1, keepdims=True)
    value = -(abs(direction) * w * target * log_prob).sum() + beta @ beta / 2
    gradient = w * direction * (np.exp(log_prob) - target)
    return value, features.T @ gradient.ravel() + beta


def redistribute(logits, reference):
    """Match the pointwise expected number of winning overs for each receipt."""
    x = np.asarray(logits).reshape(-1, 3)
    target = np.asarray(reference).reshape(-1, 3).sum(axis=1, keepdims=True)
    if (not np.isfinite(x).all() or not ((target > 0) & (target < 3)).all()
            or len(x) != len(target)):
        raise ValueError("Invalid reference or rank")
    center = logit(target / 3)
    low = center - x.max(axis=1, keepdims=True)
    high = center - x.min(axis=1, keepdims=True)
    for _ in range(50):
        mid = (low + high) / 2
        below = expit(x + mid).sum(axis=1, keepdims=True) < target
        low, high = np.where(below, mid, low), np.where(below, high, mid)
    return expit(x + (low + high) / 2).ravel()


def replay(quotes):
    probabilities(quotes)
    if (quotes.key.duplicated().any() or not (quotes.latest_input < quotes.day).all()
            or not (quotes.day == quotes.observed // DAY * DAY).all()
            or not ((quotes.observed <= quotes.created) & (quotes.created < quotes.start)).all()
            or not np.isfinite(quotes[["signal", "delta"]]).all().all()
            or not quotes.available.isna().equals(quotes.y.isna())
            or quotes.groupby(["stat", "match_key"])[["home", "away", "start", "available"]]
                     .nunique(dropna=False).gt(1).any().any()):
        raise ValueError("Unsafe feature or label timing")
    frame = triples(quotes).sort_values(GROUP + ["scope"]).reset_index(drop=True)
    frame["decision"] = frame.groupby(GROUP).created.transform("max")
    frame["intercept"] = 1.
    frame["log_price"] = logit(frame.price)
    with threadpool_limits(limits=1):
        for (stat, day), batch in frame.groupby(["stat", "day"]):
            train = frame[(frame.stat == stat) & (frame.day < day) & (frame.available < day)]
            if train.match_key.nunique() < 50:
                continue
            if not train.y.isin([0, 1]).all() or not (train.available >= train.start + 10800).all():
                raise ValueError("Invalid training grade")
            control = predict(train, batch, COLUMNS, FLAGS)
            matrix, test, w = paired_design(train, batch, COLUMNS, FLAGS)
            fit = minimize(ranking_loss, np.zeros(matrix.shape[1]), method="L-BFGS-B", jac=True,
                           args=(matrix, train.log_price.to_numpy(), train.y.to_numpy(), w))
            if not fit.success:
                raise ValueError(f"Rank optimization failed: {fit.message}")
            frame.loc[batch.index, "train_end"] = train.available.max()
            frame.loc[batch.index, "control"] = control
            frame.loc[batch.index, "candidate"] = redistribute(batch.log_price + test @ fit.x, control)
    return frame.dropna(subset=["candidate"]).copy()
