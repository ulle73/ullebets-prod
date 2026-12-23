"""134. Conditional integer distributions from matches with or without prices."""
from dataclasses import dataclass

import numpy as np
from scipy.linalg import solve_triangular
from scipy.optimize import minimize
from scipy.special import log_softmax, softmax


def _moments(x, basis, probability, reference, precision):
    """Information for the baseline logits and the two profile tilts."""
    p = probability[:-1]
    d = x.shape[1]
    mean = p @ basis
    base = np.diag(p.sum(axis=0)) - p.T @ p
    # Half an observation per class on a single, zero-feature profile.
    q = probability[-1]
    base += .5 * len(q) * (np.diag(q) - np.outer(q, q))
    keep = np.arange(len(q)) != reference
    cross = np.hstack([(p * (b - mu[:, None])).T @ x for b, mu in zip(basis.T, mean.T, strict=True)])
    slopes = np.diag(precision)
    for i in range(2):
        for j in range(2):
            covariance = p @ (basis[:, i] * basis[:, j]) - mean[:, i] * mean[:, j]
            slopes[i*d:(i+1)*d, j*d:(j+1)*d] += x.T @ (covariance[:, None] * x)
    return np.block([[base[keep][:, keep], cross[keep]], [cross[keep].T, slopes]])


@dataclass(frozen=True)
class CountDistribution:
    center: np.ndarray
    scale: np.ndarray
    baseline: np.ndarray
    basis: np.ndarray
    coefficient: np.ndarray
    reference: int
    factor: np.ndarray

    def scores(self, x):
        standardized = np.clip((x - self.center) / self.scale, -3, 3)
        score = self.baseline + (standardized @ self.coefficient.T) @ self.basis.T
        return standardized, score

    def tail(self, x, lines):
        """Tail probability and local scale of its logit at a quoted half-line."""
        lines = np.asarray(lines)
        if (lines.shape != (len(x),) or not np.isfinite(x).all()
                or not ((lines > 0) & (lines % 1 == .5) & (lines < len(self.baseline) - 1)).all()):
            raise ValueError("Invalid features or unsupported line")
        standardized, score = self.scores(x)
        higher = np.arange(len(self.baseline)) > lines[:, None]
        probability = (softmax(score, axis=1) * higher).sum(axis=1)
        # d log(P(over)/P(under)) is the difference of conditional means.
        delta = (softmax(np.where(higher, score, -np.inf), axis=1)
                 - softmax(np.where(higher, -np.inf, score), axis=1))
        tilt = (delta @ self.basis)[:, :, None] * standardized[:, None, :]
        gradient = np.column_stack([np.delete(delta, self.reference, axis=1), tilt.reshape(len(x), -1)])
        scaled = solve_triangular(self.factor, gradient.T, lower=True)
        if not ((probability > 0) & (probability < 1)).all():
            raise ValueError("Degenerate tail probability")
        return probability, np.linalg.norm(scaled, axis=0)


def fit(x, y):
    x, y = np.asarray(x, dtype=float), np.asarray(y)
    if (x.ndim != 2 or not x.size or not np.isfinite(x).all() or y.shape != (len(x),)
            or not np.isfinite(y).all() or (y < 0).any() or (y % 1).any()):
        raise ValueError("Invalid training profiles or counts")
    center, sd = x.mean(axis=0), x.std(axis=0)
    scale = np.where(sd > 1e-8, sd, 1.)
    x = np.clip((x - center) / scale, -3, 3)
    y = y.astype(int)
    classes = int(y.max()) + 2
    frequencies = np.bincount(y, minlength=classes) + .5
    reference = int(frequencies.argmax())
    z = 2 * np.sqrt(np.arange(classes) + .375)
    z -= z[y].mean()
    basis = np.column_stack([z, np.minimum(z**2, 9.)])
    precision = np.repeat([100., 400.], x.shape[1])
    intercepts = np.log(frequencies / frequencies[reference])
    initial = np.r_[np.delete(intercepts, reference), np.zeros(len(precision))]

    def unpack(theta):
        baseline = np.insert(theta[:classes - 1], reference, 0.)
        slopes = theta[classes - 1:].reshape(2, -1)
        scores = baseline + (x @ slopes.T) @ basis.T
        return baseline, slopes, np.vstack([scores, baseline])

    def loss(theta):
        _, slopes, scores = unpack(theta)
        lp = log_softmax(scores, axis=1)
        penalty = precision * slopes.ravel()
        value = -lp[np.arange(len(y)), y].sum() - .5 * lp[-1].sum() + .5 * penalty @ slopes.ravel()
        residual = np.exp(lp)
        residual[np.arange(len(y)), y] -= 1
        residual[-1] = .5 * (classes * residual[-1] - 1)
        grad = (residual[:-1] @ basis).T @ x
        return value, np.r_[np.delete(residual.sum(axis=0), reference), grad.ravel() + penalty]

    def hessian(theta):
        return _moments(x, basis, softmax(unpack(theta)[2], axis=1), reference, precision)

    result = minimize(loss, initial, jac=True, hess=hessian, method="trust-exact", options={"gtol": 1e-5})
    theta = result.x
    if not np.isfinite(theta).all():
        raise ValueError(f"Distribution fitting failed: {result.message}")
    # Near the optimum, improvements can be smaller than one ulp of the
    # summed likelihood. Require a small Newton decrement, then verify the
    # score equations directly after polishing instead of accepting stagnation.
    step = np.linalg.solve(hessian(theta), result.jac)
    if not 0 <= result.jac @ step < 1e-8:
        raise ValueError(f"Unresolved distribution optimum: {result.message}")
    theta = theta - step
    if not np.max(np.abs(loss(theta)[1])) < 1e-7:
        raise ValueError("Nonstationary distribution")
    baseline, slopes, _ = unpack(theta)
    return CountDistribution(center, scale, baseline, basis, slopes, reference,
                             np.linalg.cholesky(hessian(theta)))
