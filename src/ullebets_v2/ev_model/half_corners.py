"""082: model the first-half share of each team's full-match corner count."""
import numpy as np
import pandas as pd
from scipy.optimize import brentq, minimize
from scipy.special import expit, gammainc, gammaincinv, logit
from threadpoolctl import threadpool_limits

from ullebets_v2.ev_model.price_coherence import GROUP, balanced
from ullebets_v2.ev_model.team_strength import DAY

IDENTITY = ["match_key", "start", "home", "away"]
HALVES = ["1ST", "2ND"]


def complete_counts(counts):
    """Quarantine partial or inconsistent results, never suppress their prior forecasts."""
    if (counts.duplicated(["match_key", "period"]).any()
            or not counts.stat.eq("cornerKicks").all()
            or not counts.period.isin(["ALL", *HALVES]).all()
            or not (counts.available >= counts.start + 10800).all()):
        raise ValueError("Invalid count identity or release time")
    values = counts[["h", "a"]].to_numpy(dtype=float)
    if not (np.isfinite(values) & (values >= 0) & (values % 1 == 0)).all():
        raise ValueError("Non-integer corner count")
    pairs = counts.pivot(index=IDENTITY, columns="period", values=["h", "a"])
    pairs.columns = ["_".join(k) for k in pairs.columns]
    pairs = pairs.reindex(columns=[f"{k}_{p}" for k in ("h", "a") for p in ("ALL", *HALVES)])
    valid = ((pairs.h_ALL == pairs.h_1ST + pairs.h_2ND)
             & (pairs.a_ALL == pairs.a_1ST + pairs.a_2ND))
    release = counts.groupby(IDENTITY).available.max()
    return pairs[valid].join(release).reset_index()


def simultaneous(prices):
    if (not prices.stat.eq("cornerKicks").all() or prices.key.duplicated().any()
            or not prices.v6.between(0, 1).all()
            or not ((prices.observed <= prices.created) & (prices.created < prices.start)).all()):
        raise ValueError("Expected audited pre-match corner quotes")
    key = GROUP + ["home", "away"]
    full = balanced(prices[prices.period == "ALL"]).copy()
    full["volume"] = gammaincinv(np.floor(full.line) + 1, full.price)
    anchor = full.pivot(index=key, columns="scope", values="volume").reindex(
        columns=["home", "away", "all"]
    ).add_prefix("rate_")
    anchor["full_ready"] = full.groupby(key).created.max()
    halves = pd.concat([balanced(prices[prices.period == p]) for p in HALVES])
    frame = halves.join(anchor, on=key, how="inner", validate="many_to_one")
    frame = frame.dropna(subset=["rate_home", "rate_away"])
    frame = frame[(frame.scope != "all") | frame.rate_all.notna()].copy()
    group = frame.groupby(key + ["scope"])
    frame["decision"] = np.maximum(frame.full_ready, group.created.transform("max"))
    frame["day"] = frame.observed // DAY * DAY
    return frame[group.period.transform("nunique") == 2].reset_index(drop=True)


def fit_shares(history, day):
    if history.empty or not (history.available < day).all():
        raise ValueError("Late or missing history")
    teams, attack = np.unique(np.r_[history.home, history.away], return_inverse=True)
    opponent = np.roll(attack, len(history))
    venue = np.repeat([0, 1], len(history))
    n = len(teams)
    trials = np.r_[history.h_ALL, history.a_ALL]
    early = np.r_[history.h_1ST, history.a_1ST]
    weight = np.tile(np.exp2((history.start.to_numpy() - day) / (180 * DAY)), 2)
    raw = np.bincount(venue, weights=weight * early) / np.bincount(venue, weights=weight * trials)
    if not ((raw > 0) & (raw < 1)).all():
        raise ValueError("Degenerate venue history")

    def loss(beta):
        eta = beta[venue] + beta[2 + attack] + beta[2 + n + opponent]
        residual = weight * (trials * expit(eta) - early)
        gradient = np.concatenate([np.bincount(idx, weights=residual)
                                   for idx in (venue, attack, opponent)])
        gradient[2:] += 12 * beta[2:]
        value = weight @ (trials * np.logaddexp(0., eta) - early * eta)
        return value + 6 * (beta[2:] @ beta[2:]), gradient

    result = minimize(loss, np.r_[logit(raw), np.zeros(2 * n)], jac=True, method="L-BFGS-B")
    if not result.success or not np.isfinite(result.x).all():
        raise ValueError(f"Corner shares failed to converge: {result.message}")
    beta = result.x
    ratings = pd.DataFrame(dict(attack=beta[2:2+n], defence=beta[2+n:],
                                games=np.bincount(attack)), index=teams)
    return ratings, beta[:2], raw


def project(batch, history, day):
    ratings, venue, raw = fit_shares(history, day)
    home = ratings.reindex(batch.home).set_axis(batch.index)
    away = ratings.reindex(batch.away).set_axis(batch.index)
    team_h = expit(venue[0] + home.attack + away.defence)
    team_a = expit(venue[1] + away.attack + home.defence)
    result = batch.copy()
    result["latest_count"] = history.available.max()
    for name, h, a in (("candidate", team_h, team_a), ("control", raw[0], raw[1])):
        overall = (batch.rate_home * h + batch.rate_away * a) / (batch.rate_home + batch.rate_away)
        share = np.select([batch.scope == "home", batch.scope == "away"], [h, a], default=overall)
        volume = np.select([batch.scope == "home", batch.scope == "away"],
                           [batch.rate_home, batch.rate_away], default=batch.rate_all)
        mean = volume * np.where(batch.period == "1ST", share, 1 - share)
        probability = gammainc(np.floor(batch.line) + 1, mean)
        result[name + "_shift"] = logit(probability.clip(1e-6, 1 - 1e-6)) - logit(batch.price)
    return result[(home.games >= 5) & (away.games >= 5)]


def calibrate(train, name):
    offset = logit(train.price.to_numpy())
    shift = train[name + "_shift"].to_numpy()
    weight = 1 / train.groupby("match_key").key.transform("size").to_numpy()

    def derivative(b):
        return weight @ ((expit(offset + b * shift) - train.y.to_numpy()) * shift) + b

    if derivative(0) >= 0:
        return 0.
    # The derivative is increasing and the unit ridge dominates beyond this bound.
    return brentq(derivative, 0., 1 + weight @ np.abs(shift))


def replay(quotes, history):
    if pd.concat([quotes[IDENTITY], history[IDENTITY]]).drop_duplicates().match_key.duplicated().any():
        raise ValueError("Mismatched fixture")
    aligned = simultaneous(quotes)
    batches = []
    with threadpool_limits(limits=1):
        for day, batch in aligned.groupby("day"):
            batches.append(project(batch, history[history.available < day], day))
    if not batches:
        raise ValueError("No matching period prices")
    frame = pd.concat(batches, ignore_index=True).merge(history, how="left", on=IDENTITY,
                                                       validate="many_to_one")
    first = frame.period == "1ST"
    home = frame.h_1ST.where(first, frame.h_2ND)
    away = frame.a_1ST.where(first, frame.a_2ND)
    actual = np.select([frame.scope == "home", frame.scope == "away"], [home, away], default=home + away)
    frame["y"] = np.where(np.isfinite(actual), (actual > frame.line).astype(float), np.nan)
    for day, batch in frame.groupby("day"):
        train = frame[(frame.available < day) & (frame.day < day)]
        if train.match_key.nunique() < 30:
            continue
        frame.loc[batch.index, "train_end"] = max(train.available.max(), batch.latest_count.max())
        for name in ("control", "candidate"):
            weight = calibrate(train, name)
            frame.loc[batch.index, name + "_weight"] = weight
            frame.loc[batch.index, name] = expit(logit(batch.price) + weight * batch[name + "_shift"])
    if "candidate" not in frame:
        raise ValueError("Insufficient calibration history")
    return frame.dropna(subset=["train_end"]).copy()
