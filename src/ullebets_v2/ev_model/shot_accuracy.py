"""088. Use earlier on/off-target attempts to translate a companion price."""
import numpy as np
import pandas as pd
from scipy.special import betaincinv, gammainc, gammaincinv, logit

from ullebets_v2.ev_model.player_signal import compare
from ullebets_v2.ev_model.price_coherence import probabilities
from ullebets_v2.ev_model.team_strength import DAY

TARGETS = ("shotsOnGoal", "totalShots")
FIXTURE = ["match_key", "start", "home", "away"]
RECEIPT = FIXTURE + ["scope", "observed", "event_id", "raw_payload_hash"]


def history(counts):
    shots = counts[counts.stat.isin(TARGETS)]
    if (shots.duplicated(["stat", "match_key"]).any() or shots[FIXTURE].isna().any().any()
            or shots.home.eq(shots.away).any() or not (shots.available >= shots.start + 10800).all()):
        raise ValueError("Invalid fixture or release")
    data = shots[shots.stat == TARGETS[0]].merge(
        shots[shots.stat == TARGETS[1]], on=FIXTURE, validate="one_to_one", suffixes=("_on", "_all"))
    values = data[["h_on", "a_on", "h_all", "a_all"]].to_numpy()
    if (not np.isfinite(values).all() or (values < 0).any() or (values % 1 != 0).any()
            or (values[:, :2] > values[:, 2:]).any()):
        raise ValueError("Impossible shot counts")
    return data.assign(available=np.maximum(data.available_on, data.available_all))


def paired(prices):
    if (not prices.stat.isin(TARGETS).all() or prices[RECEIPT].isna().any().any()
            or prices.key.duplicated().any()
            or not ((prices.observed <= prices.created) & (prices.created < prices.start)).all()):
        raise ValueError("Invalid pair inputs")
    group = prices.groupby(RECEIPT)
    valid = (group.stat.transform("size") == 2) & (group.stat.transform("nunique") == 2)
    frame = prices[valid].copy().reset_index(drop=True)
    frame["under"] = pd.to_numeric(frame.under, errors="raise")
    probabilities(frame)
    frame["rate"] = gammaincinv(np.floor(frame.line) + 1, frame.price)
    group = frame.groupby(RECEIPT)
    frame["decision"] = group.created.transform("max")
    frame["companion"] = group.rate.transform("sum") - frame.rate
    frame["log_ratio"] = np.where(frame.stat == TARGETS[0], 1, -1) * np.log(frame.rate / frame.companion)
    return frame


def profiles(previous, day):
    if previous.empty or not (previous.available < day).all():
        raise ValueError("Unreleased shot history")
    ids, index = np.unique(np.r_[previous.home, previous.away], return_inverse=True)
    weight = np.exp2(-(day - previous.start.to_numpy()) / (180 * DAY))

    def summed(h, a):
        return np.bincount(index, weights=np.r_[weight * h, weight * a])

    on = summed(previous.h_on, previous.a_on)
    attempts = summed(previous.h_all, previous.a_all)
    if not 0 < on.sum() < attempts.sum():
        raise ValueError("Undefined accuracy prior")
    rates = pd.DataFrame(dict(games=np.bincount(index), on=on, attempts=attempts,
                              allowed=summed(previous.a_on, previous.h_on),
                              faced=summed(previous.a_all, previous.h_all)), index=ids)
    return rates, on.sum() / attempts.sum()


def project(batch, previous, day):
    if not batch.day.eq(day).all() or set(batch.match_key) & set(previous.match_key):
        raise ValueError("Overlapping fixture history")
    rates, prior = profiles(previous, day)
    h = rates.reindex(batch.home).set_axis(batch.index)
    a = rates.reindex(batch.away).set_axis(batch.index)
    ready = h.games.ge(5) & a.games.ge(5)
    frame = batch[ready].copy()

    def pooled(own, against):
        home = (h[own] + a[against]).where(batch.scope != "away", 0)
        away = (a[own] + h[against]).where(batch.scope != "home", 0)
        return ((home + away) / 2)[ready].to_numpy()

    on = pooled("on", "allowed")
    attempts = pooled("attempts", "faced")
    alpha = prior * 100 + on
    beta = (1 - prior) * 100 + attempts - on
    quantiles = betaincinv(alpha[:, None], beta[:, None], (np.arange(32) + .5) / 32)
    scale = np.where((frame.stat == TARGETS[0]).to_numpy()[:, None], quantiles, 1 / quantiles)
    rate = frame.companion.to_numpy()[:, None] * scale
    p = gammainc(np.floor(frame.line.to_numpy())[:, None] + 1, rate).mean(axis=1)
    return frame.assign(accuracy=alpha / (alpha + beta), latest_pair=previous.available.max(),
                        translated=p, gap=logit(p.clip(1e-6, 1 - 1e-6)) - logit(frame.price))


def replay(frame):
    if not (frame.latest_pair < frame.day).all():
        raise ValueError("Late accuracy data")
    return compare(frame.assign(total=(frame.scope == "all").astype(float)),
                   targets=TARGETS, indicators=["intercept", "total"],
                   base=["log_price", "signal", "log_ratio"], extra=["gap"])
