"""120. Gaussian team histories under two fixed memory horizons."""
from functools import lru_cache

import numpy as np
import pandas as pd
from scipy.special import logit
from threadpoolctl import threadpool_limits

from ullebets_v2.ev_model.ordinal_price import first_balanced
from ullebets_v2.ev_model.player_signal import predict
from ullebets_v2.ev_model.price_coherence import DAY
from ullebets_v2.ev_model.team_errors import prepare_prices

HORIZONS = {"control": 120, "candidate": np.inf}
FIELDS = ["match_key", "start", "available", "home", "away", "h", "a"]
INDICATORS = ["intercept", "is_home", "total"]
INPUTS = ["log_price", "lead"]
CALIBRATION = ["day", "match_key", "key", "available", "y", "latest_input", *INDICATORS, *INPUTS,
               *(name + k for name in HORIZONS for k in ("_gap", "_variance"))]


def covariance(days, same_role):
    return .16 * np.exp2(-days / 365) + .04 * same_role * np.exp2(-days / 90)


def posterior(age, role, target_role, deviations):
    """Two independent Gaussian processes reuse a solve for the same design."""
    if len(age) == 0:
        return np.zeros(2), .2
    kernel = covariance(np.abs(age[:, None] - age), role[:, None] == role)
    cross = covariance(age, role == target_role)
    weight = np.linalg.solve(kernel + np.eye(len(age)), cross)
    return weight @ deviations, .2 - weight @ cross


def profiles(counts):
    counts = counts.sort_values(["start", "match_key"])
    values = counts[["h", "a"]].to_numpy(dtype=float)
    if (counts.match_key.duplicated().any() or counts[FIELDS].isna().any().any()
            or (counts.home == counts.away).any() or not np.isfinite(values).all()
            or (values < 0).any() or (values % 1).any()
            or not (counts.available >= counts.start + 10800).all()):
        raise ValueError("Invalid team history")
    transformed = 2 * np.sqrt(values + .375)
    start = counts.start.to_numpy()
    release = counts.available.to_numpy()
    teams = counts[["home", "away"]].to_numpy()
    index = {}
    for i, pair in enumerate(teams):
        for role, team in enumerate(pair):
            index.setdefault(team, []).append((i, role))
    index = {k: np.asarray(v).T for k, v in index.items()}

    @lru_cache(maxsize=1024)
    def baseline(day):
        seen = release < day
        if not seen.any():
            raise ValueError("No earlier games for pooled mean")
        return transformed[seen].mean(axis=0), release[seen].max()

    @lru_cache(maxsize=16384)
    def profile(team, target_role, kickoff, day, horizon):
        mean, latest = baseline(day)
        obs, role = index.get(team, np.empty((2, 0), dtype=int))
        keep = (release[obs] < day) & (start[obs] >= kickoff - horizon * DAY)
        obs, role = obs[keep][-60:], role[keep][-60:]
        age = (kickoff - start[obs]) / DAY
        residuals = transformed[obs] - mean
        ordered = np.column_stack([residuals[np.arange(len(obs)), col] for col in (role, 1 - role)])
        shift, variance = posterior(age, role, target_role, ordered)
        return mean[target_role], shift, variance, len(obs), latest

    return profile


def features(rows, counts):
    profile = profiles(counts)
    result = []
    for r in rows.itertuples(index=False):
        if not r.day <= r.observed < r.start:
            raise ValueError("Invalid price time")
        row = {}
        for name, horizon in HORIZONS.items():
            teams = [profile(t, i, r.start, r.day, horizon) for i, t in enumerate((r.home, r.away))]
            estimate = 0.
            for i, side in enumerate(("home", "away")):
                if r.scope in (side, "all"):
                    base, own, _, _, _ = teams[i]
                    latent = base + own[0] + teams[1 - i][1][1]
                    estimate += max(0., (max(0., latent) / 2) ** 2 - .375)
            row[name + "_gap"] = (estimate - r.line) / np.sqrt(r.line)
            row[name + "_variance"] = (teams[0][2] + teams[1][2]) / 2
            row[name + "_games"] = teams[0][3] + teams[1][3]
            row["latest_input"] = teams[0][4]
        result.append(row)
    frame = rows.assign(intercept=1., is_home=(rows.scope == "home").astype(float),
                        total=(rows.scope == "all").astype(float), log_price=logit(rows.price),
                        lead=np.log((rows.start - rows.observed) / 3600))
    return frame.join(pd.DataFrame(result, index=rows.index))


def forecast(history, quotes, *, old, live):
    seed = first_balanced(history).reset_index(drop=True)
    batch, _ = prepare_prices(seed, quotes)
    if (set(old.match_key) & set(quotes.match_key) or old.available.max() >= batch.day.min()
            or not set(seed.match_key) <= set(old.match_key)):
        raise ValueError("Overlapping archive or late counts")
    # Proxy times only within older training features. The price labels
    # and all counts used at V2 decisions retain their real release floor.
    proxy = old.assign(available=old.start + 10800)
    counts = pd.concat([old[FIELDS], pd.DataFrame(live, columns=FIELDS)], ignore_index=True)
    with threadpool_limits(limits=1):
        prior = features(seed.assign(day=seed.observed // DAY * DAY, key=seed.match_key), proxy)
        batch = features(batch, counts)
        return calibrate(batch, prior=prior)


def calibrate(rows, *, prior=None, opening_only=False):
    batch = rows.drop(columns=[*HORIZONS, "train_end", "train_matches"], errors="ignore")
    frame = batch
    if opening_only:
        # A match enters the fit only once all its eligible quotes precede
        # the same release. Keep all rows on the prediction side.
        released = batch[batch.available.notna()]
        if (batch.groupby("match_key").available.nunique(dropna=False).gt(1).any()
                or not (released.decision < released.available).all()):
            raise ValueError("Inconsistent fixture release")
        frame = first_balanced(released)
    frame = frame[CALIBRATION]
    if prior is not None:
        frame = pd.concat([prior[CALIBRATION], frame], ignore_index=True)
    if (not (frame.latest_input < frame.day).all() or batch.key.duplicated().any()
            or not (batch.day == batch.observed // DAY * DAY).all()
            or not (batch.decision < batch.start - 900).all()):
        raise ValueError("Invalid features or release")
    with threadpool_limits(limits=1):
        for day, test in batch.groupby("day"):
            train = frame[frame.available < day]
            n = train.match_key.nunique()
            if prior is None and n < 50:
                continue
            if n < 50 or not (train.day < day).all() or not train.y.isin([0, 1]).all():
                raise ValueError("Missing or late calibration data")
            batch.loc[test.index, "train_end"] = train.available.max()
            batch.loc[test.index, "train_matches"] = n
            for name in HORIZONS:
                columns = [*INPUTS, name + "_gap", name + "_variance"]
                batch.loc[test.index, name] = predict(train, test, columns, INDICATORS)
    if "train_end" not in batch:
        raise ValueError("Insufficient calibration fixtures")
    batch = batch[batch.train_end.notna()].copy()
    if not np.isfinite(batch[list(HORIZONS)]).all().all():
        raise ValueError("Invalid probability")
    return batch


def earlier(history, old, excluded):
    if (set(old.match_key) & excluded or not set(history.match_key) <= set(old.match_key)
            or old.stat.nunique() != 1 or old.period.nunique() != 1):
        raise ValueError("Invalid archive universe")
    seed = first_balanced(history).reset_index(drop=True)
    seed = seed.assign(day=seed.observed // DAY * DAY, available=seed.start + 10800,
                       decision=seed.observed, key=seed.match_key + "|" + seed.stat + "|" + seed.scope)
    columns = ["key", "match_key", "home", "away", "start", "observed", "decision", "day",
               "stat", "period", "scope", "line", "odds", "under", "price", "y", "available"]
    with threadpool_limits(limits=1):
        rows = features(seed[columns], old.assign(available=old.start + 10800))
        return calibrate(rows), seed
