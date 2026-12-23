"""135. Fit binary count tables and update only the companion probabilities."""
from itertools import product

import numpy as np
import pandas as pd

from ullebets_v2.ev_model.distribution_blend import DAY, STATS, replay
from ullebets_v2.ev_model.price_coherence import probabilities

CELLS = np.array(list(product([0, 1], repeat=3)))
RECEIPT = ["match_key", "home", "away", "start", "observed", "scope"]


def rake(mass, probabilities, indices):
    """Minimum relative entropy fit for a batch of strictly positive tables."""
    table = np.array(mass, dtype=float, copy=True)
    targets = np.asarray(probabilities)
    if (table.ndim != 2 or table.shape[1] != len(CELLS) or not len(table)
            or not np.isfinite(table).all() or not (table > 0).all()
            or targets.shape != (len(table), len(indices))
            or not ((targets > 0) & (targets < 1)).all()):
        raise ValueError("Invalid joint table or marginals")
    table /= table.sum(axis=1, keepdims=True)
    bits = CELLS[:, indices].astype(bool)
    for _ in range(500):
        for j, mask in enumerate(bits.T):
            for part, total in ((mask, targets[:, j]), (~mask, 1 - targets[:, j])):
                table[:, part] *= (total / table[:, part].sum(axis=1))[:, None]
        if np.max(np.abs(table @ bits - targets)) < 1e-11:
            return table
    raise ValueError("Marginal fitting did not converge")


def update(mass, direct, price):
    baseline = rake(mass, direct, [0, 1, 2])
    forecasts = np.empty_like(direct, dtype=float)
    for target in range(3):
        others = [j for j in range(3) if j != target]
        fitted = rake(baseline, price[:, others], others)
        forecasts[:, target] = fitted @ CELLS[:, target]
    return forecasts


def tables(history, scopes, lines):
    home = history[["h_" + stat for stat in STATS]].to_numpy()
    away = history[["a_" + stat for stat in STATS]].to_numpy()
    counts = {"home": home, "away": away, "all": home + away}
    cached = {}
    output = []
    for scope, line in zip(scopes, lines, strict=True):
        key = (scope, *line)
        if key not in cached:
            index = (counts[scope] > line) @ np.array([4, 2, 1])
            cached[key] = np.bincount(index, minlength=8) + .5
        output.append(cached[key])
    return np.stack(output)


def project(frame, history):
    if (frame.key.duplicated().any() or not frame.stat.isin(STATS).all()
            or not frame.period.eq("ALL").all() or frame[RECEIPT].isna().any().any()
            or not (frame.latest_input < frame.day).all() or not (frame.day == frame.observed // DAY * DAY).all()
            or not ((frame.observed <= frame.created) & (frame.created < frame.start)).all()
            or history.match_key.duplicated().any() or not history.available.max() < frame.day.min()
            or set(history.match_key) & set(frame.match_key)):
        raise ValueError("Invalid receipt, archive or input time")
    group = frame.groupby(RECEIPT)
    valid = (group.stat.transform("size") == 3) & (group.stat.transform("nunique") == 3)
    latest = group.created.transform("max")
    rows = frame[valid & (latest < frame.start - 900)].copy()
    if rows.empty:
        raise ValueError("No complete shot and corner receipts")
    rows["decision"] = latest.loc[rows.index]
    rows["price"] = probabilities(rows)
    indexed = rows.set_index(RECEIPT + ["stat"])
    lines = indexed.line.unstack().loc[:, list(STATS)]
    lines = lines[lines.totalShots > lines.shotsOnGoal]
    if lines.empty:
        raise ValueError("No complete shot and corner receipts")
    direct = indexed.direct.unstack().loc[lines.index, list(STATS)]
    price = indexed.price.unstack().loc[lines.index, list(STATS)]
    mass = tables(history, lines.index.get_level_values("scope"), lines.to_numpy())
    values = update(mass, direct.to_numpy(), price.to_numpy())
    joint = pd.DataFrame(values, index=lines.index, columns=STATS).reset_index().melt(
        id_vars=RECEIPT, var_name="stat", value_name="joint")
    return rows.merge(joint, on=RECEIPT + ["stat"], validate="one_to_one")


def compare(batch):
    base = replay(batch)
    improved = replay(batch.assign(direct=batch.joint))
    if not base.key.equals(improved.key) or not np.allclose(base.control, improved.control, atol=1e-10, rtol=0):
        raise ValueError("Different controls on the two paths")
    return improved.assign(price_control=base.control, control=base.candidate,
                           original_direct=base.direct, original_share=base.share)
