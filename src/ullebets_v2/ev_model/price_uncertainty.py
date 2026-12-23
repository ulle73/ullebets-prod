"""133. Local sensitivity of fixed, one-unit logistic price decisions."""
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.linalg import solve_triangular

from ullebets_v2.ev_model.player_signal import paired_design, predict


def logit_spread(matrix, test, weight, fitted):
    """Local scale from the curvature of the exact penalized training objective."""
    if (not np.isfinite(matrix).all() or not np.isfinite(test).all()
            or not np.isfinite(weight).all() or not (weight > 0).all()
            or not ((0 < fitted) & (fitted < 1)).all()):
        raise ValueError("Invalid training design or probability")
    curvature = weight * fitted * (1 - fitted)
    hessian = np.eye(matrix.shape[1]) + matrix.T @ (matrix * curvature[:, None])
    projected = solve_triangular(np.linalg.cholesky(hessian), test.T, lower=True)
    return np.linalg.norm(projected, axis=0)


def sensitivity(train, batch, columns, indicators):
    if (batch.day.nunique() != 1 or not (train.available < batch.day.iloc[0]).all()
            or not (train.day < batch.day.iloc[0]).all() or set(train.match_key) & set(batch.match_key)
            or not train.y.isin([0, 1]).all() or not (train.latest_input < train.day).all()
            or not (batch.latest_input < batch.day).all()
            or not (batch.train_matches == train.match_key.nunique()).all()
            or not (batch.train_end == train.available.max()).all()):
        raise ValueError("Training receipt mismatch")
    matrix, test, weight = paired_design(train, batch, columns, indicators)
    # Refit on exactly the original training rows, predicting those rows as
    # well to compute curvature without changing the trusted fitted model.
    combined = pd.concat([train, batch], ignore_index=True)
    fitted = np.asarray(predict(train, combined, columns, indicators))
    error = np.abs(fitted[len(train):] - batch.candidate.to_numpy())
    if not (error < 1e-10).all():
        raise ValueError("Forecast mismatch")
    return batch.assign(spread=logit_spread(matrix, test, weight, fitted[:len(train)]), error=error)


def stress(picks):
    if (picks.match_key.duplicated().any() or not picks.side.isin(["over", "under"]).all()
            or not np.isfinite(picks.spread).all() or (picks.spread < 0).any()
            or not picks.candidate.between(0, 1, inclusive="neither").all()):
        raise ValueError("Invalid original picks")
    side_logit = logit(picks.candidate) * np.where(picks.side == "over", 1, -1)
    if not (picks.taken * expit(side_logit) > 1).all():
        raise ValueError("Nonpositive original EV")
    stressed = picks.taken * expit(side_logit - 1.644854 * picks.spread) - 1
    return picks.assign(stressed_ev=stressed)
