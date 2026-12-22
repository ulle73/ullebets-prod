"""105. Interaction of pre-match playing styles using an archive-only basis."""
import re

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.linear_model import PoissonRegressor
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from ullebets_v2.ev_model.archive_integrity import _read_copy
from ullebets_v2.ev_model.pressure import EXTRA, STATS, design_profiles

RATIOS = ("accurateCross", "accurateLongBalls")
ADDITIONAL = EXTRA + RATIOS + ("passes", "finalThirdEntries", "throwIns", "ballRecovery",
                               "totalTackle", "interceptionWon", "dispossessed", "goalKicks")
FIELDS = STATS + ADDITIONAL


def numerator(text):
    match = re.fullmatch(r"([0-9]+)/([0-9]+)(?: \([0-9]+%\))?", str(text))
    if not match:
        return text
    wins, attempts = map(int, match.groups())
    return wins if wins <= attempts else None


def extract(payload):
    rows = []
    for period in payload["statistics"]:
        for group in period["groups"]:
            for item in group["statisticsItems"]:
                key = item["key"]
                if key not in ADDITIONAL:
                    continue
                home, away = item["home"], item["away"]
                if key in RATIOS:
                    home, away = numerator(home), numerator(away)
                rows.append([key, period["period"], home, away, item["homeValue"], item["awayValue"]])
    shown, clean = _read_copy(rows, stats=ADDITIONAL)
    if clean != set(ADDITIONAL):
        return []
    return [dict(stat=k, period=p, h=h, a=a) for (k, p), (h, a) in sorted(shown.items())]


def matrices(train, current):
    """Each training team appears once as own and once as opponent per match."""
    names = [name.removeprefix("own_") for name in train if name.startswith("own_")]

    def values(frame, role):
        return frame[[role + "_" + name for name in names]].to_numpy()

    scale = StandardScaler().fit(values(train, "own"))
    profiles = scale.transform(values(train, "own")).clip(-3, 3)
    basis = PCA(n_components=8, svd_solver="full").fit(profiles)
    axes = StandardScaler().fit(basis.transform(profiles))

    def transform(frame):
        both = [scale.transform(values(frame, role)).clip(-3, 3) for role in ("own", "opp")]
        own, opp = [axes.transform(basis.transform(x)).clip(-3, 3) for x in both]
        base = np.column_stack([frame.venue, *both])
        cross = (own[:, :, None] * opp[:, None, :]).reshape(len(frame), 64)
        return base, np.column_stack([base, cross])

    return transform(train), transform(current), basis.explained_variance_ratio_.sum()


def score(history, live, quotes):
    return score_profiles(*design_profiles(history, live, quotes, fields=FIELDS))


def score_designs(train, current, counts, designs):
    rows = []
    with threadpool_limits(limits=1):
        for stat in STATS:
            target = np.where(train.venue == 1, counts["h_" + stat], counts["a_" + stat])
            result = current[["match_key", "day", "venue", "latest_input"]].copy()
            result["stat"] = stat
            for name, (x, batch) in designs.items():
                model = PoissonRegressor(alpha=1., max_iter=500, tol=1e-8).fit(x, target)
                if model.n_iter_ >= model.max_iter:
                    raise ValueError("Unconverged style model")
                result[name] = model.predict(batch)
            rows.append(result)
    return pd.concat(rows, ignore_index=True)


def score_profiles(train, current, counts):
    with threadpool_limits(limits=1):
        design, test, fraction = matrices(train, current)
    designs = dict(zip(("base", "rich"), zip(design, test)))
    return score_designs(train, current, counts, designs), len(train), float(fraction)
