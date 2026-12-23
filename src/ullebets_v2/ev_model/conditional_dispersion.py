"""130. Daily team residuals conditional on the quoted half-line."""
from collections import defaultdict
from functools import lru_cache

import numpy as np
import pandas as pd
from scipy.special import gammaincinv, logit
from threadpoolctl import threadpool_limits

from ullebets_v2.ev_model.ordinal_price import first_balanced
from ullebets_v2.ev_model.player_signal import predict
from ullebets_v2.ev_model.price_coherence import DAY, SCOPES
from ullebets_v2.ev_model.team_errors import prepare_prices

INDICATORS = ["intercept", "is_home", "total"]
BASE = ["log_price", "log_line", "lead", "bias"]
EXTRA = ["excess", "interaction"]
FIELDS = ["match_key", "home", "away", "start", "observed", "decision", "day", "stat", "period",
          "key", "scope", "line", "odds", "under", "price", "y", "available", "h", "a"]


def roles(scope, home, away):
    if scope == "all":
        return ("total", home), ("total", away)
    attack, defence = (home, away) if scope == "home" else (away, home)
    return ("attack", attack), ("defence", defence)


def profile_lookup(history):
    """Use one price per fixture and scope, ordered by actual release, not kickoff."""
    complete = history[history.available.notna()]
    records = defaultdict(list)
    if not complete.empty:
        first = first_balanced(complete)
        rates = gammaincinv(np.floor(first.line.to_numpy()) + 1, first.price.to_numpy())
        for row, rate in zip(first.itertuples(index=False), rates, strict=True):
            count = (row.h if row.scope != "away" else 0) + (row.a if row.scope != "home" else 0)
            if (not np.isfinite(count) or count < 0 or count % 1 or (count > row.line) != row.y
                    or not row.decision < row.start - 900 or not row.available >= row.start + 10800
                    or not 0 < rate < np.inf):
                raise ValueError("Invalid released count or price")
            error = count - rate
            entry = (row.available, row.start, error / np.sqrt(rate), (error ** 2 - count) / rate)
            for identity in roles(row.scope, row.home, row.away):
                records[identity].append(entry)
    timelines = {k: np.asarray(sorted(v)) for k, v in records.items()}

    @lru_cache(maxsize=None)
    def lookup(identity, day):
        rows = timelines.get(identity)
        if rows is None:
            return 0., 0., 0.
        n = rows[:, 0].searchsorted(day, side="left")
        if not n:
            return 0., 0., 0.
        weights = np.exp2(-(day - rows[:n, 1]) / (180 * DAY))
        bias, excess = (weights @ rows[:n, 2:]) / (10 + weights.sum())
        return bias, excess, rows[n - 1, 0]

    return lookup


def features(frame, *, prior=None):
    universe = frame if prior is None else pd.concat([prior[FIELDS], frame[FIELDS]], ignore_index=True)
    ready = universe.available.notna()
    if (frame.empty or universe.key.duplicated().any()
            or len(universe[["stat", "period"]].drop_duplicates()) != 1
            or not universe.scope.isin(SCOPES).all()
            or not (universe.home != universe.away).all()
            or not ready.equals(universe.y.notna())
            or not (universe.day == universe.observed // DAY * DAY).all()
            or not ((universe.observed <= universe.decision) & (universe.decision < universe.start - 900)).all()
            or not universe.price.between(0, 1, inclusive="neither").all()
            or universe.groupby("match_key")[["home", "away", "start", "available"]]
                       .nunique(dropna=False).gt(1).any().any()):
        raise ValueError("Invalid fixture, market or release")
    lookup = profile_lookup(universe)
    values = []
    for row in frame.itertuples(index=False):
        a, b = [lookup(identity, row.day) for identity in roles(row.scope, row.home, row.away)]
        values.append(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, max(a[2], b[2])))
    bias, excess, latest = np.asarray(values).T
    return frame.assign(intercept=1., is_home=(frame.scope == "home").astype(float),
                        total=(frame.scope == "all").astype(float), log_price=logit(frame.price),
                        log_line=np.log(frame.line), lead=np.log((frame.start - frame.observed) / 3600),
                        bias=bias, excess=excess, interaction=excess * logit(frame.price), latest_input=latest)


def calibrate(rows, *, prior=None, base=BASE, extra=EXTRA):
    train_pool = rows if prior is None else pd.concat([prior, rows], ignore_index=True)
    if not (train_pool.latest_input < train_pool.day).all():
        raise ValueError("Late team feature")
    out = rows.copy()
    with threadpool_limits(limits=1):
        for day, test in rows.groupby("day"):
            train = train_pool[train_pool.available < day]
            n = train.match_key.nunique()
            if n < 50:
                continue
            if (not (train.day < day).all() or not train.y.isin([0, 1]).all()
                    or set(test.match_key) & set(train.match_key)):
                raise ValueError("Late or overlapping calibration inputs")
            out.loc[test.index, "train_end"] = train.available.max()
            out.loc[test.index, "train_matches"] = n
            out.loc[test.index, "control"] = predict(train, test, base, INDICATORS)
            out.loc[test.index, "candidate"] = predict(train, test, base + extra, INDICATORS)
    if "candidate" not in out:
        raise ValueError("Insufficient calibration history")
    return out[out.train_end.notna()].copy()


def replay(history, quotes):
    seed = first_balanced(history).reset_index(drop=True)
    batch, _ = prepare_prices(seed, quotes)
    seed = seed.assign(day=seed.observed // DAY * DAY, decision=seed.observed,
                       key=seed.match_key + "|" + seed.stat + "|" + seed.scope)
    # Older training examples use a release proxy only to construct historical features.
    # All older labels enter the live era at the documented archive release floor.
    historical = features(seed[FIELDS].assign(available=seed.start + 10800))
    earlier = calibrate(historical)
    prior = historical.assign(available=seed.available)
    current = calibrate(features(batch, prior=prior), prior=prior)
    return earlier, current, seed
