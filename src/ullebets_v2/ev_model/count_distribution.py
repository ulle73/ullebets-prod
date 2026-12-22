"""112. Conditional recalibration from rolling archive forecasts only."""
import numpy as np
import pandas as pd
from scipy.special import gammainc, logit
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from ullebets_v2.ev_model.player_signal import compare
from ullebets_v2.ev_model.pressure import STATS, design_profiles, features
from ullebets_v2.ev_model.style_matchup import FIELDS, score_profiles

KEY = ["match_key", "day"]
EXTRA = tuple(prefix + stat for stat in STATS for prefix in ("root_", "product_"))
MOMENTS = [role + feature for role in ("own", "opp") for feature in ("_var_for", "_var_against", "_cov")]


def augmented(frame):
    out = frame.copy()
    for stat in STATS:
        home, away = (np.sqrt(frame[side + "_" + stat] + .375) for side in ("h", "a"))
        out["h_root_" + stat], out["a_root_" + stat] = home, away
        out["h_product_" + stat] = out["a_product_" + stat] = home * away
    return out


def moments(profiles):
    """Home row carries both teams' profiles in their own orientations."""
    home = profiles.loc[profiles.venue == 1]
    result = []
    for stat in STATS:
        out = home[KEY].assign(stat=stat)
        for role in ("own", "opp"):
            attack, defence = (home[role + "_" + s + "_root_" + stat] for s in ("for", "against"))
            out[role + "_var_for"] = home[role + "_for_" + stat] + .375 - attack ** 2
            out[role + "_var_against"] = home[role + "_against_" + stat] + .375 - defence ** 2
            out[role + "_cov"] = home[role + "_for_product_" + stat] - attack * defence
        result.append(out)
    return pd.concat(result, ignore_index=True)


def mean_inputs(profiles):
    # Keep the original PCA and mean fits independent of the additional moments.
    return profiles.drop(columns=[c for c in profiles if "_root_" in c or "_product_" in c])


def archive_folds(train, counts):
    if (len(train) != len(counts) or not np.array_equal(train.match_key, counts.index)
            or not (train.latest_input < train.day).all()):
        raise ValueError("Invalid training alignment")
    days = np.array_split(np.unique(train.day), 5)
    for block in days[1:]:
        before = (train.day < block[0]).to_numpy() & (counts.start.to_numpy() + 10800 < block[0])
        yield np.flatnonzero(before), np.flatnonzero(train.day.isin(block))


def historical_predictions(train, counts):
    rows = []
    base = mean_inputs(train)
    for fit, test in archive_folds(train, counts):
        scores, _, _ = score_profiles(base.iloc[fit], base.iloc[test], counts.iloc[fit])
        pair = scores.pivot(index=KEY + ["stat"], columns="venue", values="rich")
        pair = pair.rename(columns={1: "home_rich", 0: "away_rich"}).reset_index()
        pair["fit_last"] = counts.start.iloc[fit].max() + 10800
        rows.append(pair)
    held = pd.concat(rows, ignore_index=True)
    held = held.merge(moments(train), on=KEY + ["stat"], validate="one_to_one", how="left")
    outcomes = counts.loc[~counts.index.duplicated()]
    for stat in STATS:
        idx = held.stat == stat
        held.loc[idx, ["h", "a"]] = outcomes.loc[
            held.loc[idx, "match_key"], ["h_" + stat, "a_" + stat]
        ].to_numpy()
    return held


def over_fraction(threshold, counts, rates):
    """Fraction of each historical randomized survival interval below threshold."""
    lower = gammainc(counts + 1, rates)
    upper = gammainc(counts, rates)
    width = upper - lower
    # In a floating-point tail both endpoints may round to the same value.
    fraction = np.divide(threshold - lower, width, where=width > 0,
                         out=(threshold > lower).astype(float))
    return fraction.clip(0, 1)


def coordinates(frame):
    return np.column_stack([np.log(frame[["home_rich", "away_rich"]]), frame[MOMENTS]])


def calibrate(frame, held):
    if (held.duplicated(KEY + ["stat"]).any() or set(frame.match_key) & set(held.match_key)
            or not (held.fit_last < held.day).all() or held.day.max() >= frame.day.min()
            or not frame.scope.isin(["home", "away", "all"]).all()):
        raise ValueError("Unsafe calibration sample")
    out = frame.reset_index(drop=True).copy()
    for stat, batch in out.groupby("stat"):
        history = held[held.stat == stat].sort_values(KEY)
        old = coordinates(history)
        scale = StandardScaler().fit(old)
        lookup = NearestNeighbors(n_neighbors=300, algorithm="kd_tree").fit(scale.transform(old))
        for scope, quotes in batch.groupby("scope"):
            neighbors = lookup.kneighbors(scale.transform(coordinates(quotes)), return_distance=False)
            home, away = int(scope != "away"), int(scope != "home")
            rates = (home * history.home_rich + away * history.away_rich).to_numpy()[neighbors]
            counts = (home * history.h + away * history.a).to_numpy()[neighbors]
            means = home * quotes.home_rich + away * quotes.away_rich
            cutoff = gammainc(np.floor(quotes.line) + 1, means).to_numpy()[:, None]
            prob = over_fraction(cutoff, counts, rates).mean(axis=1)
            out.loc[quotes.index, "conditional"] = prob.clip(1e-6, 1 - 1e-6)
    return out.assign(correction=logit(out.conditional) - out.rich)


def prepare(history, live, quotes):
    train, current, counts = design_profiles(augmented(history), augmented(live), quotes, fields=FIELDS + EXTRA)
    held = historical_predictions(train, counts)
    scores, _, _ = score_profiles(mean_inputs(train), mean_inputs(current), counts)
    frame = features(quotes, scores).merge(moments(current), on=KEY + ["stat"], validate="many_to_one", how="left")
    return calibrate(frame, held), held


def replay(frame):
    return compare(frame, targets=STATS, indicators=["intercept", "total"],
                   base=["log_price", "signal", "delta"], extra=["correction"])
