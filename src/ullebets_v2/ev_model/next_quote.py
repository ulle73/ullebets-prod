"""087. Forecast the next observation before applying outcome calibration."""
import numpy as np
import pandas as pd
from scipy.optimize import isotonic_regression, minimize
from scipy.special import expit, logit
from threadpoolctl import threadpool_limits

from ullebets_v2.ev_model.ordinal import LAYER, curves, evaluate
from ullebets_v2.ev_model.price_coherence import interval
from ullebets_v2.ev_model.team_strength import DAY, STATS

LINE = ["match_key", "event_id", "start", "stat", "scope", "line", "offer"]
FEATURES = ["log_price", "total", "lead", "seen", "elapsed", "change", "gap",
            "change_lead", "gap_lead"]


def sequences(quotes):
    if (quotes.key.duplicated().any() or quotes[LINE].isna().any().any()
            or not ((quotes.observed <= quotes.decision) & (quotes.decision < quotes.start)).all()
            or quotes.groupby(LAYER).decision.nunique().ne(1).any()):
        raise ValueError("Invalid identity or timing")
    frame = curves(quotes).sort_values(LINE + ["observed"]).reset_index(drop=True)
    if len(frame) != len(quotes):
        raise ValueError("Expected complete validated curves")
    groups = frame.groupby(LINE)
    frame["log_price"] = logit(frame.price)
    frame["total"] = (frame.scope == "all").astype(float)
    frame["lead"] = np.log1p((frame.start - frame.decision) / 3600)
    frame["seen"] = groups.cumcount().gt(0).astype(float)
    frame["elapsed"] = np.log1p(groups["observed"].diff().fillna(0) / 3600)
    frame["change"] = groups.price.diff().fillna(0)
    center = frame.groupby(LAYER).implied.transform("median")
    frame["gap"] = (frame.implied - center) / np.sqrt(center)
    frame["change_lead"] = frame.change * frame.lead
    frame["gap_lead"] = frame.gap * frame.lead
    frame["day"] = frame.observed // DAY * DAY
    # Attach targets before excluding late decisions so late prices remain observable.
    later = groups["observed"].shift(-1)
    frame["next_time"] = later.where(later > frame.decision)
    frame["next_price"] = groups.price.shift(-1).where(frame.next_time.notna())
    return frame[frame.start - frame.decision >= 900].copy()


def movement(train, batch):
    x = train[FEATURES].to_numpy()
    weights = 1 / train.groupby("match_key").key.transform("size").to_numpy()
    center = np.average(x, axis=0, weights=weights)
    scale = np.sqrt(np.average((x - center) ** 2, axis=0, weights=weights))
    scale[scale < 1e-8] = 1.
    x = (x - center) / scale
    y = (train.next_price - train.price).to_numpy()
    bias = np.average(y, weights=weights)
    xtw = x.T * weights
    coef = np.linalg.solve(xtw @ x + np.eye(x.shape[1]), xtw @ (y - bias))
    return bias + ((batch[FEATURES].to_numpy() - center) / scale) @ coef


def forecast(quotes):
    frame = sequences(quotes)
    results = []
    with threadpool_limits(limits=1):
        for stat, series in frame.groupby("stat"):
            observed = series[series.next_price.notna()]
            for day, batch in series.groupby("day"):
                train = observed[observed.start < day]
                if train.match_key.nunique() < 30:
                    continue
                if set(train.match_key) & set(batch.match_key):
                    raise ValueError("Fixture leakage across kickoffs")
                move = movement(train, batch)
                results.append(batch.assign(shifted=(batch.price + move).clip(.001, .999),
                                            move_end=train.start.max()))
    if not results:
        raise ValueError("Insufficient movement history")
    out = pd.concat(results).sort_values(LAYER + ["line"]).reset_index(drop=True)
    for indices in out.groupby(LAYER).indices.values():
        values = out.shifted.to_numpy()[indices]
        if (np.diff(values) > 0).any():
            out.loc[indices, "shifted"] = isotonic_regression(values, increasing=False).x
    return out


def _design(frame, column):
    return np.column_stack([frame.scope != "all", frame.scope == "all", logit(frame[column])])


def calibration(train):
    # Equal weight per match, then per curve, then per threshold (as in 085).
    sizes = train.groupby(LAYER).line.transform("size")
    n_curves = train.drop_duplicates(LAYER).groupby("match_key").size()
    weights = 1 / (sizes * train.match_key.map(n_curves)).to_numpy()
    x = _design(train, "price")
    y = train.y.to_numpy()

    def loss(beta):
        eta = x[:, -1] + x @ beta
        data = weights @ (np.logaddexp(0., eta) - y * eta)
        return data + beta @ beta / 2, x.T @ (weights * (expit(eta) - y)) + beta

    opt = minimize(loss, np.zeros(3), jac=True, method="L-BFGS-B",
                   bounds=[(None, None), (None, None), (-1., None)])
    if not opt.success or not np.isfinite(opt.x).all():
        raise ValueError(f"Calibration failed: {opt.message}")
    return opt.x


def calibrate(archive, quotes, forecasts):
    if set(archive.match_key) & set(quotes.match_key):
        raise ValueError("Overlapping archive")
    cols = LAYER + ["line", "available", "price", "y"]
    data = pd.concat([archive[cols], quotes[cols]], ignore_index=True)
    known = data.available.notna()
    if (not (data.available[known] >= data.start[known] + 10800).all()
            or not data.y[known].isin([0, 1]).all() or data.y[~known].notna().any()):
        raise ValueError("Invalid released outcome")
    frame = forecasts.merge(quotes[["key", "h", "a", "y", "available"]],
                            on="key", validate="one_to_one", how="left")
    with threadpool_limits(limits=1):
        for stat, series in frame.groupby("stat"):
            past = data[data.stat == stat]
            for day, batch in series.groupby("day"):
                train = past[past.available < day]
                if train.empty or set(train.match_key) & set(batch.match_key):
                    raise ValueError("Invalid calibration history")
                beta = calibration(train)
                frame.loc[batch.index, "train_end"] = train.available.max()
                for name, column in (("candidate", "shifted"), ("control", "price")):
                    x = _design(batch, column)
                    frame.loc[batch.index, name] = expit(x[:, -1] + x @ beta)
    return frame


def report(frame, settled, until):
    if not (frame.move_end < frame.day).all():
        raise ValueError("Future movement data")
    paired = frame[frame.next_time < until]
    if not ((paired.decision < paired.next_time) & (paired.next_time < paired.start)).all():
        raise ValueError("Invalid next quote")
    errors = paired[["shifted", "price"]].sub(paired.next_price, axis=0).pow(2)
    losses = errors.groupby(paired.match_key).mean()
    ci = interval(losses.shifted - losses.price, .05 / len(STATS))
    result = evaluate(frame, settled, until)
    result.update(movement_pairs=len(paired), movement_matches=len(losses),
                  mse=losses.mean().to_dict(), mse_interval=ci,
                  bets_without_return=int(settled.next_time.isna().sum()),
                  screen_passed=bool(result["screen_passed"] and len(losses) >= 150 and ci[1] < 0))
    return result
