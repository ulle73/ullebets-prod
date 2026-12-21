"""Cross-check full-time historical attempts, shots on goal and corners."""
from collections import defaultdict
from itertools import product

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


def _read_copy(items, *, stats=STATS):
    """Keep display evidence separate from numeric corroboration."""
    shown = {}
    inconsistent = set()
    for stat, period, home, away, h, a in items:
        key = stat, period
        if stat not in stats or period not in PERIODS:
            return None, set()
        if not all(str(value).isascii() and str(value).isdecimal() for value in (home, away)):
            return None, set()
        pair = int(home), int(away)
        if shown.setdefault(key, pair) != pair:
            return None, set()
        if (not all(type(v) in (float, int) for v in (h, a)) or pair != (h, a)):
            inconsistent.add(stat)
    if set(shown) != set(product(stats, PERIODS)):
        return None, set()
    return shown, set(stats) - inconsistent


def _resolve(records, identity, original):
    evidence = None
    verified = set()
    mismatch = False
    for row in records:
        if (row["home"], row["away"], row["start"]) != identity:
            return "identity", None, mismatch
        shown, clean = _read_copy(row["items"])
        if not shown:
            return "incomplete_or_ambiguous", None, mismatch
        mismatch |= len(clean) < len(STATS)
        if evidence is not None and evidence != shown:
            return "display_disagreement", None, mismatch
        evidence = shown
        verified.update(clean)
    if not records:
        return "missing", None, False
    if verified != set(STATS):
        return "uncorroborated", None, mismatch
    if all(r["source"] == "mongo" for r in records) and evidence != original:
        return "different_mongo_archive", None, mismatch
    return "verified", evidence, mismatch


def from_sources(archive, copies, *, all_periods=False):
    """Build new counts without modifying either the observations or old features."""
    baseline, _ = reconcile(archive)
    accepted = set(baseline.match_key)
    sources = defaultdict(list)
    for row in copies:
        sources[row["match_key"]].append(row)
    new, audit = [], []
    for key, group in archive.groupby("match_key", sort=False):
        meta = group.iloc[0]
        original = {(r.stat, r.period): (r.h, r.a) for r in group.itertuples()}
        records = sources[key]
        status, values, mismatch = _resolve(records, (meta.home, meta.away, meta.start), original)
        audit.append(dict(match_key=key, status=status, copies=len(records), numeric_mismatch=mismatch,
                          previously_valid=key in accepted, changed=bool(values and values != original),
                          mongo_only=bool(records) and all(r["source"] == "mongo" for r in records)))
        if values:
            for (stat, period), (h, a) in values.items():
                new.append(dict(match_key=key, home=meta.home, away=meta.away, start=meta.start,
                                available=meta.available, stat=stat, period=period, h=h, a=a))
    if not new:
        raise ValueError("No corroborated records")
    records = pd.DataFrame(new)
    verified, _ = reconcile(records)
    log = pd.DataFrame(audit)
    invalid = log.status.eq("verified") & ~log.match_key.isin(verified.match_key)
    log.loc[invalid, "status"] = "count_contradiction"
    if all_periods:
        return records[records.match_key.isin(verified.match_key)].reset_index(drop=True), log
    return verified, log
