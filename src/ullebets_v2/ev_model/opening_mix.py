"""138. Compare existing first-price forecasts on common fixture strata."""
import numpy as np
import pandas as pd

from ullebets_v2.ev_model.opening_gap import report

BINS = ((.25, 50/60), (1, 6), (6, 18), (18, 36), (36, 60), (60, 84))
METRICS = ["gain", "relative"]


def fixtures(frame, leagues):
    report(frame, leagues)
    if (frame.duplicated(["match_key", "scope"]).any()
            or not frame.scope.isin(["home", "away", "all"]).all()):
        raise ValueError("Invalid opening scopes")
    hours = (frame.start - frame.observed) / 3600.
    window = np.select([(hours >= lo) & (hours < hi) for lo, hi in BINS],
                       list(range(len(BINS))), default=-1)
    loss = (frame.y - frame.candidate)**2
    group = frame.assign(window=window, gain=(frame.y - frame.price)**2 - loss,
                         relative=(frame.y - frame.control)**2 - loss).groupby("match_key")
    if group.available.nunique(dropna=False).gt(1).any():
        raise ValueError("Conflicting releases")
    data = group[METRICS].mean()
    data["window"] = group.window.first()
    data["league"] = data.index.map(leagues)
    valid = (group.size() == 3) & (group.window.nunique() == 1) & data.league.notna() & data.league.ne("unknown")
    data["eligible"] = valid & (data.window >= 0)
    return data


def standardized(left, right, columns):
    if not left.index.intersection(right.index).empty:
        raise ValueError("Samples overlap")
    counts = []
    for frame in (left, right):
        sample = frame[frame.eligible]
        counts.append(sample.groupby(columns).gain.agg(["size", "count"]))
    cells = pd.concat(counts, axis=1, keys=["old", "new"]).fillna(0).astype(int)
    mass = cells.xs("count", level=1, axis=1).min(axis=1)
    result = dict(shared_before=int((cells.xs("size", level=1, axis=1).min(axis=1) > 0).sum()),
                  shared=int((mass > 0).sum()), mass=int(mass.sum()))
    if not result["mass"]:
        return result
    for era, frame in (("old", left), ("new", right)):
        weight = (mass / cells[era]["count"].replace(0, np.nan)).rename("weight")
        joined = frame[frame.eligible & frame.gain.notna()].join(weight, on=columns)
        common = joined[joined.weight > 0]
        if not np.isclose(common.weight.sum(), mass.sum()):
            raise ValueError("Weight mismatch")
        w = common.weight / mass.sum()
        result[era] = dict(matches=len(common), effective=float(1 / w.pow(2).sum()),
                           raw=frame[METRICS].mean().to_dict(), common=common[METRICS].mean().to_dict(),
                           adjusted=common[METRICS].mul(w, axis=0).sum().to_dict())
    for metric in METRICS:
        raw, common, adjusted = [result["old"][k][metric] - result["new"][k][metric]
                                 for k in ("raw", "common", "adjusted")]
        result[metric] = dict(difference=raw, support=raw-common, mix=common-adjusted, within=adjusted)
    return result
