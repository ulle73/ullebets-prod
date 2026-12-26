"""The same fit as team_strength._optimize, but it survives the end of the search being lost in rounding.

L-BFGS-B says ABNORMAL when it finds no lower value along its last direction. That mostly happens at the optimum, and depends on
the processor: the night of 26 December one machine stopped where another went through on the same matches. A fit that succeeds the first
time gives exactly the same numbers as before. An ABNORMAL one starts again from where it stood, and is accepted only if it then
succeeds or stands where the slope is zero.
"""
import numpy as np
from scipy.optimize import minimize

from ullebets_v2.ev_model import count_model, team_strength

FLAT = 1e-3  # fits that succeed stop at slopes up to 3.5e-3
OPTIONS = {"ftol": 1e-11, "maxiter": 300}


def slope(loss, x, bounds) -> float:
    """Largest slope that the bounds still let the fit follow."""
    down = -np.asarray(loss(x)[1], float)
    for i, (low, high) in enumerate(bounds or []):
        if (low is not None and x[i] <= low and down[i] < 0) or (high is not None and x[i] >= high and down[i] > 0):
            down[i] = 0.
    return float(np.abs(down).max())


def optimize(loss, initial, bounds=None):
    start = initial
    for _ in range(4):
        fit = minimize(loss, start, jac=True, method="L-BFGS-B", bounds=bounds, options=OPTIONS)
        if not np.isfinite(fit.x).all():
            break
        if fit.success:
            return fit.x
        if "ABNORMAL" not in str(fit.message):
            break
        start = fit.x
    else:
        if slope(loss, fit.x, bounds) <= FLAT:
            return fit.x
    raise ValueError(f"Strength model fit failed: {fit.message}")


def install():
    """For the training jobs. The two model files are locked and stay as they are."""
    team_strength._optimize = count_model._optimize = optimize
