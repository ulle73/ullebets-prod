"""128. Primal and dual bounds on one simultaneous set of corner prices."""
import numpy as np
from scipy.optimize import linprog

TOLERANCE = 1e-7


def bound(quotes):
    """Return a certified gross bound without publishing allocations."""
    scopes, lines, over, under = zip(*quotes, strict=True)
    threshold = np.asarray(lines, dtype=float)
    odds = np.asarray([over, under], dtype=float)
    if (set(scopes) != {"home", "away", "all"} or len(set(zip(scopes, lines))) != len(lines)
            or not np.isfinite(odds).all() or not (odds > 1).all()
            or not ((threshold > 0) & (threshold % 1 == .5)).all()):
        raise ValueError("Invalid or incomplete prices")
    # Larger counts are indistinguishable for every team and match bet.
    cap = int(max(threshold)) + 1
    home, away = np.indices((cap + 1, cap + 1)).reshape(2, -1)
    counts = {"home": home, "away": away, "all": home + away}
    over_wins = np.column_stack([counts[s] > line for s, line in zip(scopes, lines)])
    pay = np.column_stack((over_wins * odds[0], (~over_wins) * odds[1]))
    n = pay.shape[1]
    result = linprog(np.r_[np.zeros(n), -1.], A_ub=np.column_stack((-pay, np.ones(len(pay)))),
                     b_ub=np.zeros(len(pay)), A_eq=[np.r_[np.ones(n), 0.]], b_eq=[1.],
                     method="highs")
    if not result.success:
        raise ValueError(result.message)
    allocation = result.x[:-1]
    distribution = -result.ineqlin.marginals
    for v in (allocation, distribution):
        if not np.isfinite(v).all() or v.min() < -TOLERANCE or abs(v.sum() - 1) > TOLERANCE:
            raise ValueError("Invalid certificate")
    lower = float((pay @ allocation).min())
    upper = float((distribution @ pay).max())
    single = float((1 / (1 / odds).sum(axis=0)).max())
    if abs(lower - upper) > TOLERANCE or lower < single - TOLERANCE:
        raise ValueError("Uncertified bound")
    return dict(single=single, floor=lower, ceiling=upper, states=len(pay))
