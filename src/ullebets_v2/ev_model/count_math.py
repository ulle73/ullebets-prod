"""Chances for counts, shared by the jobs and the read API. Standard library only."""
from __future__ import annotations

from math import exp, floor, log


def over(line: float, mean: float, spread: float) -> float:
    """P(count > line). Negative binomial with variance spread times mean, Poisson at one."""
    if spread <= 1 + 1e-6:
        term, size, ratio = exp(-mean), None, None
    else:
        size, ratio = mean / (spread - 1), 1 - 1 / spread
        term = exp(-size * log(spread))
    below = 0.0
    for n in range(floor(line) + 1):
        below += term
        term *= mean / (n + 1) if size is None else (size + n) / (n + 1) * ratio
    return min(1.0, max(0.0, 1 - below))


def implied_mean(line: float, probability: float, spread: float) -> float:
    low, high = 1e-3, 200.0
    for _ in range(60):
        middle = (low + high) / 2
        if over(line, middle, spread) > probability:
            high = middle
        else:
            low = middle
    return (low + high) / 2
