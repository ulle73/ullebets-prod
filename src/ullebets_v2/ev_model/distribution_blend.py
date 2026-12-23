"""134. Freeze archive distributions and learn a daily residual against the price."""
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

from ullebets_v2.ev_model.empirical_tilt import fit
from ullebets_v2.ev_model.pressure import META, STATS, design_profiles
from ullebets_v2.ev_model.price_coherence import DAY, SCOPES, probabilities


def wide(counts, period):
    data = counts[counts.period == period]
    if (data.empty or data.duplicated(["match_key", "stat"]).any()
            or not data.stat.isin(STATS).all() or data[META].isna().any().any()
            or (data.home == data.away).any() or not (data.available >= data.start + 10800).all()):
        raise ValueError("Invalid fixture references")
    matrix = data.pivot(index=META, columns="stat", values=["h", "a"])
    values = matrix.to_numpy()
    if (len(matrix.columns) != 2 * len(STATS) or not np.isfinite(values).all()
            or (values < 0).any() or (values % 1).any()
            or (matrix.xs("totalShots", axis=1, level=1) < matrix.xs("shotsOnGoal", axis=1, level=1)).any().any()):
        raise ValueError("Incomplete or conflicting counts")
    matrix.columns = [f"{side}_{stat}" for side, stat in matrix.columns]
    return matrix.reset_index()


def forecast(quotes, archive, live):
    if (len(quotes[["period", "stat"]].drop_duplicates()) != 1
            or quotes.key.duplicated().any() or not (quotes.observed <= quotes.created).all()
            or not (quotes.created < quotes.start).all()
            or quotes.groupby("match_key")[["start", "home", "away"]].nunique().gt(1).any().any()):
        raise ValueError("Invalid quote universe")
    frame = quotes[quotes.created < quotes.start - 900].copy()
    frame = frame.assign(day=frame.observed // DAY * DAY, decision=frame.created, price=probabilities(frame))
    stat = frame.stat.iloc[0]
    train, current, counts = design_profiles(archive, live, frame, fields=STATS)
    # Both profiles are present on a single home-oriented row. The three
    # targets use different labels, never two observations per fixture.
    home = train.venue.eq(1).to_numpy()
    features = train.loc[home]
    outcomes = counts.iloc[home]
    current = current[current.venue == 1]
    cols = [k for k in features if k.startswith(("own_", "opp_"))]
    if (features.match_key.duplicated().any() or not (features.latest_input < features.day).all()
            or not (current.latest_input < current.day).all()
            or not np.array_equal(features.match_key, outcomes.index)):
        raise ValueError("Misaligned features or history leakage")
    batch = frame.merge(current, on=["match_key", "day"], validate="many_to_one")
    batch["latest_input"] = np.maximum(batch.latest_input, archive.available.max())
    batch["training_fixtures"] = len(features)
    for scope in SCOPES:
        mask = batch.scope == scope
        if not mask.any():
            continue
        target = ((outcomes["h_" + stat] if scope != "away" else 0)
                  + (outcomes["a_" + stat] if scope != "home" else 0))
        model = fit(features[cols].to_numpy(), target.to_numpy())
        probability, spread = model.tail(batch.loc[mask, cols].to_numpy(), batch.loc[mask, "line"])
        batch.loc[mask, "direct"] = probability
        batch.loc[mask, "archive_scale"] = spread
    return batch


def blend(train, batch, *, use_distribution):
    design = np.column_stack([np.ones(len(train)), logit(train.direct) - logit(train.price)])
    weight = 1 / train.groupby("match_key").key.transform("size").to_numpy()
    target = train.y.to_numpy()
    offset = logit(train.price).to_numpy()
    precision = np.array([25., 16.])

    def loss(beta):
        eta = offset + design @ beta
        penalty = precision * beta
        value = weight @ (np.logaddexp(0., eta) - target * eta) + beta @ penalty / 2
        return value, design.T @ (weight * (expit(eta) - target)) + penalty

    result = minimize(loss, np.zeros(2), jac=True, method="L-BFGS-B",
                      bounds=[(None, None), (0., float(use_distribution))], options={"ftol": 1e-12})
    if not result.success or not np.isfinite(result.x).all():
        raise ValueError(f"Price blend failed: {result.message}")
    intercept, share = result.x
    return expit(intercept + (1 - share) * logit(batch.price) + share * logit(batch.direct)), share


def replay(frame):
    if (frame.key.duplicated().any() or len(frame[["stat", "period"]].drop_duplicates()) != 1
            or not (frame.latest_input < frame.day).all() or not (frame.day == frame.observed // DAY * DAY).all()
            or not (frame.decision < frame.start - 900).all() or not (frame.observed <= frame.decision).all()
            or not frame.direct.between(0, 1, inclusive="neither").all()
            or not frame.price.between(0, 1, inclusive="neither").all()
            or not frame.y.notna().equals(frame.available.notna())):
        raise ValueError("Unusable price history")
    known = frame[frame.available.notna()]
    if not (known.available >= known.start + 10800).all() or not known.y.isin([0, 1]).all():
        raise ValueError("Invalid grades")
    output = []
    for day, batch in frame.groupby("day"):
        train = known[known.available < day]
        if train.match_key.nunique() < 50:
            continue
        if set(batch.match_key) & set(train.match_key) or not (train.day < day).all():
            raise ValueError("Overlapping train and test")
        control, _ = blend(train, batch, use_distribution=False)
        candidate, share = blend(train, batch, use_distribution=True)
        output.append(batch.assign(candidate=candidate, control=control, train_end=train.available.max(),
                                   train_matches=train.match_key.nunique(), share=share))
    if not output:
        raise ValueError("Insufficient calibration history")
    return pd.concat(output, ignore_index=True)
