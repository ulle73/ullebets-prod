"""132. Compare team count rates on identical opponent and venue distributions."""
from collections import defaultdict
from functools import lru_cache
import math

import numpy as np
import pandas as pd
from scipy.special import logit

from ullebets_v2.ev_model.conditional_dispersion import DAY, FIELDS, calibrate, first_balanced, prepare_prices
from ullebets_v2.ev_model.team_memory import FIELDS as COUNT_FIELDS

BASE = ["log_price", "log_line", "lead", "gap"]
EXTRA = ["shift"]


def schedules(counts):
    values = counts[["h", "a"]].to_numpy(dtype=float)
    if (counts.match_key.duplicated().any() or counts[COUNT_FIELDS].isna().any().any()
            or (counts.home == counts.away).any() or not np.isfinite(values).all()
            or (values < 0).any() or (values % 1).any()
            or not (counts.available >= counts.start + 10800).all()):
        raise ValueError("Invalid count history")
    games = defaultdict(list)
    for r in counts.sort_values(["start", "match_key"]).itertuples(index=False):
        games[r.home].append((r.start, r.available, (r.away, "home"), r.h, r.a))
        games[r.away].append((r.start, r.available, (r.home, "away"), r.a, r.h))

    def schedule(team, omit, day):
        return {key: (math.exp2((start - day) / (180 * DAY)), attack, conceded, release)
                for start, release, key, attack, conceded in games[team]
                if release < day and key[0] != omit}

    @lru_cache(maxsize=None)
    def lookup(home, away, day):
        if home == away:
            raise ValueError("Duplicate team")
        left, right = schedule(home, away, day), schedule(away, home, day)
        latest = max((x[3] for side in (left, right) for x in side.values()), default=0.)
        if not left or not right:
            return None, (0., 0.), 0, latest

        def means(side, weights):
            denominator = sum(weights.values())
            return np.array([sum(w * side[k][j] for k, w in weights.items()) / denominator
                             for j in (1, 2)])

        a, b = [means(side, {k: v[0] for k, v in side.items()}) for side in (left, right)]
        base = (a + b[::-1]) / 2
        common = {k: min(left[k][0], right[k][0]) for k in sorted(left.keys() & right.keys())}
        if not common:
            return base, (0., 0.), 0, latest
        balanced = (means(left, common) + means(right, common)[::-1]) / 2
        mass = sum(common.values())
        return base, (balanced - base) * mass / (mass + 5), len(common), latest

    return lookup


def features(frame, counts):
    lookup = schedules(counts)
    output = []
    for r in frame.itertuples(index=False):
        if not (r.day == r.observed // DAY * DAY and r.observed <= r.decision < r.start - 900
                and r.line > 0 and 0 < r.price < 1 and r.scope in ("home", "away", "all")):
            raise ValueError("Invalid price or decision time")
        base, change, overlap, latest = lookup(r.home, r.away, r.day)
        indices = {"all": (0, 1), "home": (0,), "away": (1,)}[r.scope]
        gap = 0. if base is None else (sum(base[j] for j in indices) - r.line) / math.sqrt(r.line)
        shift = sum(change[j] for j in indices) / math.sqrt(r.line)
        output.append((gap, shift, overlap, latest))
    return frame.assign(intercept=1., is_home=(frame.scope == "home").astype(float),
                        total=(frame.scope == "all").astype(float), log_price=logit(frame.price),
                        lead=np.log((frame.start - frame.observed) / 3600), log_line=np.log(frame.line)
                        ).join(pd.DataFrame(output, index=frame.index,
                                            columns=["gap", "shift", "overlap", "latest_input"]))


def replay(history, quotes, old, labels):
    seed = first_balanced(history).reset_index(drop=True)
    batch, _ = prepare_prices(seed, quotes)
    if (set(old.match_key) & set(quotes.match_key) or old.available.max() >= batch.day.min()
            or not set(seed.match_key) <= set(old.match_key)):
        raise ValueError("Overlapping archive or late counts")
    seed = seed.assign(day=seed.observed // DAY * DAY, decision=seed.observed,
                       key=seed.match_key + "|" + seed.stat + "|" + seed.scope)
    earlier = features(seed[FIELDS].assign(available=seed.start + 10800),
                       old.assign(available=old.start + 10800))
    current = features(batch, pd.concat([old[COUNT_FIELDS], pd.DataFrame(labels, columns=COUNT_FIELDS)],
                                        ignore_index=True))
    prior = earlier.assign(available=seed.available)
    return (calibrate(earlier, base=BASE, extra=EXTRA),
            calibrate(current, prior=prior, base=BASE, extra=EXTRA), seed)
