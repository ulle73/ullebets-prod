"""104. Partial pooling for recurring team-level errors in the pre-match market."""
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.sparse import csr_matrix, hstack
from scipy.special import expit, logit
from threadpoolctl import threadpool_limits

from ullebets_v2.ev_model.price_coherence import DAY, probabilities

SCALE = .20


def effects(rows):
    """Fixed team identities only. Unseen columns have zero gradient and estimate."""
    if rows[["home", "away"]].isna().any().any() or (rows.home == rows.away).any():
        raise ValueError("Invalid teams")
    codes, teams = pd.factorize(pd.concat([rows.home, rows.away]))
    home, away = np.split(codes, 2)
    n = len(teams)
    i = np.arange(len(rows))
    total = rows.scope.eq("all").to_numpy()
    value = np.where(total, SCALE / np.sqrt(2), SCALE)
    result = csr_matrix((len(rows), 2 * n))
    for role, shooter, opponent in (("home", home, away), ("away", away, home)):
        take = total | rows.scope.eq(role).to_numpy()
        result += csr_matrix((np.tile(value[take], 2),
                              (np.tile(i[take], 2), np.r_[shooter[take], opponent[take] + n])),
                             shape=result.shape)
    return result


def estimate(matrix, offset, labels, weight, train, test):
    features = matrix[train]
    y, z, w = labels[train], offset[train], weight[train]

    def loss(beta):
        eta = z + features @ beta
        return (w @ (np.logaddexp(0., eta) - y * eta) + beta @ beta / 2,
                features.T @ (w * (expit(eta) - y)) + beta)

    opt = minimize(loss, np.zeros(features.shape[1]), method="L-BFGS-B", jac=True)
    if not opt.success or not np.isfinite(opt.x).all():
        raise ValueError(f"Team fit failed: {opt.message}")
    return expit(offset[test] + matrix[test] @ opt.x)


def prepare_prices(history, quotes, *, additional=()):
    fields = ["stat", "period"]
    if (len(pd.concat([history[fields], quotes[fields]]).drop_duplicates()) != 1
            or quotes.key.duplicated().any() or set(history.match_key) & set(quotes.match_key)
            or not ((quotes.observed <= quotes.created) & (quotes.created < quotes.start)).all()
            or not (history.observed < history.start - 900).all()):
        raise ValueError("Invalid price universe")
    batch = quotes[quotes.created < quotes.start - 900].copy().reset_index(drop=True)
    batch["under"] = pd.to_numeric(batch.under, errors="raise")
    batch["price"] = probabilities(batch)
    batch["decision"] = batch.created
    batch["day"] = batch.observed // DAY * DAY
    if history.empty or batch.empty or not history.available.max() < batch.day.min():
        raise ValueError("Invalid archive boundary")
    keep = ["home", "away", "match_key", "observed", "start", "price", "scope", "y", "available", *additional]
    frame = pd.concat([history.assign(price=probabilities(history))[keep], batch[keep]], ignore_index=True)
    graded = frame[frame.available.notna()]
    if (not (graded.available >= graded.start + 10800).all() or not graded.y.isin([0, 1]).all()
            or frame.groupby("match_key")[["home", "away", "start", "available"]]
                    .nunique(dropna=False).gt(1).any().any()):
        raise ValueError("Inconsistent fixture or release")
    return batch, frame


def forecast(history, quotes):
    batch, frame = prepare_prices(history, quotes)
    offset = logit(frame.price.to_numpy())
    base = csr_matrix(np.column_stack([np.ones(len(frame)), frame.scope == "home",
                                       frame.scope == "all", offset]))
    full = hstack([base, effects(frame)], format="csr")
    weights = 1 / frame.groupby("match_key").price.transform("size").to_numpy()
    labels = frame.y.to_numpy()
    with threadpool_limits(limits=1):
        for day, group in batch.groupby("day"):
            # Every eligible training receipt precedes kickoff and therefore grade release.
            train = (frame.available < day).to_numpy()
            test = group.index.to_numpy() + len(history)
            batch.loc[group.index, "train_end"] = frame.available[train].max()
            batch.loc[group.index, "train_matches"] = frame.match_key[train].nunique()
            for model, matrix in (("control", base), ("candidate", full)):
                batch.loc[group.index, model] = estimate(matrix, offset, labels, weights, train, test)
    return batch
