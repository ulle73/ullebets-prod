"""126. Exact receipt-group effects on frozen logistic coefficients."""
from collections import Counter
from functools import lru_cache
from itertools import permutations
from math import factorial

import numpy as np
from threadpoolctl import threadpool_limits

from ullebets_v2.ev_model import shot_calibration as shots
from ullebets_v2.ev_model.shot_support import weighted_groups


def contributions(membership, estimate):
    """Average each removal over all orders, refitting each subset once."""
    reasons = sorted(set(membership.values()) - {"verified"})
    if "verified" not in membership.values() or len(reasons) > 6:
        raise ValueError("Invalid group inventory")
    effects = {k: np.zeros(4) for k in reasons}
    cached = lru_cache(maxsize=None)(estimate)
    for order in permutations(reasons):
        removed = frozenset()
        for reason in order:
            after = removed | {reason}
            effects[reason] += (cached(after) - cached(removed)) / factorial(len(reasons))
            removed = after
    np.testing.assert_allclose(sum(effects.values(), np.zeros(4)),
                               cached(frozenset(reasons)) - cached(frozenset()), atol=1e-10, rtol=0)
    return effects


def attribute(groups, membership, parent, pair):
    if set(groups) != set(membership) or parent["cutoff"] != pair["cutoff"]:
        raise ValueError("Different receipt universe")
    weighted = weighted_groups(groups, parent["cutoff"], parent=True)
    if Counter(membership.values())["verified"] < shots.MIN_MATCHES:
        raise ValueError("Insufficient verified fixtures")

    def estimate(removed):
        samples = [s for key, rows in weighted.items() if membership[key] not in removed for s in rows]
        fitted = shots.fit_coefficients(samples)
        endpoint = parent if not removed else pair if len(removed) == len(set(membership.values())) - 1 else None
        if endpoint:
            for field in ("control", "coefficients"):
                np.testing.assert_allclose(fitted[field], endpoint[field], atol=1e-8, rtol=0)
        return np.asarray(fitted["coefficients"])

    with threadpool_limits(limits=1):
        return contributions(membership, estimate)
