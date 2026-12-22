"""106. Train the price response on a separate earlier season, then freeze it."""
from datetime import datetime, UTC

import numpy as np
import pandas as pd
from scipy.special import logit
from threadpoolctl import threadpool_limits

from ullebets_v2.ev_model.player_signal import predict
from ullebets_v2.ev_model.pressure import DAY, STATS, Profiles, features
from ullebets_v2.ev_model.price_coherence import balanced, probabilities
from ullebets_v2.ev_model.style_matchup import FIELDS, score_profiles

SPLIT = datetime(2025, 11, 1, tzinfo=UTC).timestamp()


def first_prices(archive):
    raw = archive[archive.period == "ALL"]
    by = ["match_key", "stat", "scope"]
    first = raw[raw.observed == raw.groupby(by)["observed"].transform("min")]
    rows = balanced(first).copy()
    if (rows.duplicated(by).any() or not (rows.observed >= SPLIT).all()
            or not (rows.observed < rows.start - 900).all()):
        raise ValueError("Invalid archive window")
    rows["day"] = rows.observed // DAY * DAY
    rows["created"] = rows.observed
    rows["key"] = rows.match_key + "|" + rows.stat + "|" + rows.scope
    return rows


def profiles(history, live, seed, quotes):
    release = history.available.max()
    original = set(history.match_key) | set(seed.match_key)
    if (original & (set(live.match_key) | set(quotes.match_key))
            or not max(seed.available.max(), release) < quotes.day.min()
            or not (history.available >= history.start + 10800).all()):
        raise ValueError("Archive not separated from evaluation")
    training = history[history.start + 10800 < SPLIT].copy()
    training["day"] = training.start // DAY * DAY
    train = Profiles(training, archive_fit=True, fields=FIELDS).design(training)
    counts = training.set_index("match_key").loc[train.match_key]
    ids = ["match_key", "home", "away", "day"]
    # Within historical training only. Never assign proxy availability to V2 inputs.
    old = Profiles(history, archive_fit=True, fields=FIELDS).design(seed[ids].drop_duplicates())
    recent = Profiles(pd.concat([history, live], ignore_index=True), fields=FIELDS)
    current = recent.design(quotes[ids].drop_duplicates())
    scores, n, fraction = score_profiles(train, pd.concat([old, current], ignore_index=True), counts)
    return features(seed, scores), features(quotes, scores), n, fraction


def transfer(seed, quotes):
    def design(frame):
        if (frame.key.duplicated().any() or not (frame.latest_input < frame.day).all()
                or not (frame.day == frame.observed // DAY * DAY).all()
                or not ((frame.observed <= frame.created) & (frame.created == frame.decision)
                        & (frame.created < frame.start)).all()
                or not np.isfinite(frame[["signal", "delta"]]).all().all()):
            raise ValueError("Invalid features or clock")
        return frame.assign(intercept=1., log_price=logit(probabilities(frame)))

    if (set(seed.match_key) & set(quotes.match_key) or not seed.y.isin([0, 1]).all()
            or not (seed.available >= seed.start + 10800).all()
            or not seed.available.max() < quotes.day.min()):
        raise ValueError("Late or overlapping price training")
    seed, quotes = design(seed), design(quotes)
    scores = []
    with threadpool_limits(limits=1):
        for stat in STATS:
            train = seed[seed.stat == stat]
            batch = quotes[quotes.stat == stat].copy()
            if train.match_key.nunique() < 50 or batch.empty:
                raise ValueError("Insufficient calibration or evaluation fixtures")
            batch["train_end"] = train.available.max()
            base = ["log_price", "signal"]
            for name, cols in (("control", base), ("candidate", base + ["delta"])):
                batch[name] = predict(train, batch, cols, ["intercept", "total"])
            scores.append(batch)
    return pd.concat(scores, ignore_index=True)
