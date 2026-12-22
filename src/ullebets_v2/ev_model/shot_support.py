"""118. Fixture-level concentration and coefficient stability, without scoring."""
from collections import Counter, defaultdict
from math import fsum

import numpy as np
from threadpoolctl import threadpool_limits

from ullebets_v2.ev_model import adaptive, shot_calibration as shots


def weighted_groups(groups, cutoff, *, parent=False):
    result = {}
    for key, samples in groups.items():
        kickoff = samples[0][2]
        # 079 weights the entire fixture at the first sample in score-key
        # order, even after a reschedule. 097 requires one confirmed kickoff.
        if any(start >= cutoff or row["match_key"] != key or (not parent and start != kickoff)
               for row, _, start in samples):
            raise ValueError("Invalid fixture membership")
        weight = 2 ** (-(cutoff - kickoff).total_seconds() / (45 * 86400))
        result[key] = [(row, outcome, weight / len(samples)) for row, outcome, _ in samples]
    return result


def support(weighted):
    mass = defaultdict(Counter)
    rows = Counter()
    for key, group in weighted.items():
        for row, _, weight in group:
            stat = row["stat_key"]
            if stat not in shots.STATS:
                raise ValueError("Unexpected market")
            mass[stat][key] += weight
            rows[stat] += 1
    total = fsum(fsum(part.values()) for part in mass.values())
    result = {}
    for stat in shots.STATS:
        values = mass[stat].values()
        volume = fsum(values)
        result[stat] = dict(matches=len(values), rows=rows[stat], weight_fraction=volume / total,
                            effective=volume ** 2 / fsum(x ** 2 for x in values) if volume else None,
                            largest_share=max(values) / volume if volume else None)
    return result


def terms(model):
    a, b, residual, history = model["coefficients"]
    return dict(intercept=a, shot_type=b, residual=residual, history=history,
                shotsOnGoal=a + b, totalShots=a - b)


def sensitivity(groups, evidence, model):
    if (model["status"] != "shadow_only" or model["matches"] != len(groups)
            or model["rows"] != len(evidence) or model["training_digest"] != adaptive.training_digest(evidence)
            or sum(map(len, groups.values())) != len(evidence)
            or {r["score_key"] for group in groups.values() for r, _, _ in group} != set(evidence)):
        raise ValueError("Cannot reproduce frozen training membership")
    mixed = sorted(k for k, group in groups.items() if len({start for _, _, start in group}) > 1)
    weighted = weighted_groups(groups, model["cutoff"], parent=model.get("version") == shots.VERSION)
    description = support(weighted)
    if "support" in model:
        for stat in shots.STATS:
            if any(model["support"][stat][k] != description[stat][k] for k in ("matches", "rows")):
                raise ValueError("Inconsistent frozen market support")

    def fit(omit=None):
        rows = [sample for key, group in weighted.items() if key != omit for sample in group]
        return shots.fit_coefficients(rows)

    with threadpool_limits(limits=1):
        original = fit()
        for name in ("control", "coefficients"):
            if not np.allclose(original[name], model[name], rtol=0, atol=1e-8):
                raise ValueError("Cannot reproduce frozen coefficients")
        if len(groups) <= shots.MIN_MATCHES:
            raise ValueError("Insufficient independent fixtures for deletion")
        trials = {key: terms(fit(key)) for key in weighted}
    original_terms = terms(original)
    bounds = {}
    for name in original_terms:
        eligible = set(weighted)
        if name in shots.STATS:
            members = {k for k, group in weighted.items() if any(r["stat_key"] == name for r, _, _ in group)}
            eligible = {k for k in weighted if members - {k}}
            description[name]["supported_deletions"] = len(eligible)
            if not members:
                original_terms[name] = None
        values = [trials[k][name] for k in eligible]
        bounds[name] = [min(values), max(values)] if values else None
    return dict(fit=model["_id"], training_digest=model["training_digest"], omitted=len(trials),
                mixed_kickoffs=mixed, support=description, terms=original_terms, deletion_ranges=bounds)
