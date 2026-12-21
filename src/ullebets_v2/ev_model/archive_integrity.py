"""Cross-check full-time historical attempts, shots on goal and corners."""
import numpy as np
import pandas as pd

from ullebets_v2.ev_model.team_strength import STATS

PERIODS = ["ALL", "1ST", "2ND"]


def reconcile(rows):
    """Quarantine the whole fixture on any inconsistency. Never infer a correction."""
    keys = ["match_key", "stat", "period"]
    if (rows.empty or rows[keys].isna().any().any() or rows.duplicated(keys).any()
            or not rows.stat.isin(STATS).all() or not rows.period.isin(PERIODS).all()):
        raise ValueError("Invalid archive identity")
    ids = rows.groupby("match_key")[["home", "away", "start", "available"]].nunique()
    expected = pd.MultiIndex.from_product([ids.index, STATS, PERIODS], names=keys)
    matrix = rows.set_index(keys)[["h", "a"]].reindex(expected)
    values = matrix.to_numpy().reshape(len(ids), len(STATS), len(PERIODS), 2)
    invalid = (~np.isfinite(values) | (values < 0) | (values % 1 != 0)).any(axis=(1, 2, 3))
    invalid |= ids.ne(1).any(axis=1).to_numpy()
    mismatched = (values[:, :, 0] != values[:, :, 1:].sum(axis=2)).any(axis=2)
    impossible = (values[:, STATS.index("shotsOnGoal")] > values[:, STATS.index("totalShots")])
    remove = invalid | mismatched.any(axis=1) | impossible.any(axis=(1, 2))
    clean = rows[(rows.period == "ALL") & rows.match_key.isin(ids.index[~remove])]
    audit = dict(fixtures=len(ids), quarantined=int(remove.sum()), incomplete_or_invalid=int(invalid.sum()),
                 impossible_full_time=int(impossible[:, 0].any(axis=1).sum()),
                 impossible_any_period=int(impossible.any(axis=(1, 2)).sum()),
                 period_mismatch={stat: int(mismatched[:, i].sum()) for i, stat in enumerate(STATS)})
    return clean.drop(columns="period").reset_index(drop=True), audit
