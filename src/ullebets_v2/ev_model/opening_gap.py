"""137. Attribute Brier gains on existing one-sided shot quotes."""
import numpy as np
from scipy.special import logit

from ullebets_v2.ev_model.ordinal_price import first_balanced


def openings(predictions, supported):
    fields = ["match_key", "observed", "scope", "line", "odds", "direct", "y", "available"]
    left = predictions.set_index("key", verify_integrity=True)[fields].sort_index()
    right = supported.set_index("key", verify_integrity=True)[fields].reindex(left.index)
    if not left.equals(right):
        raise ValueError("Prediction differs from supported quote")
    first = first_balanced(supported)
    return predictions[predictions.key.isin(first.key)].copy(), len(first)


def decompose(price, outcome, forecast, weights):
    delta, residual = forecast - price, outcome - price
    def mean(values):
        return float(np.average(values, weights=weights))

    shift = mean(delta)
    level = 2 * shift * mean(residual) - shift**2
    variation = 2 * mean((delta - shift) * (residual - mean(residual))) - mean((delta - shift)**2)
    gain = mean(residual**2 - (outcome - forecast)**2)
    if not abs(gain - level - variation) < 1e-12:
        raise ValueError("Brier decomposition mismatch")
    return dict(gain=gain, level=level, variation=variation, mean_gap=shift,
                min_gap=float(delta.min()), max_gap=float(delta.max()))


def report(rows, leagues):
    if (rows.empty or rows.key.duplicated().any() or not rows.stat.eq("totalShots").all()
            or not rows.period.eq("ALL").all() or rows.under.notna().any()
            or not np.allclose(rows.price, 1 / rows.odds, rtol=0, atol=1e-12)
            or not (rows.latest_input < rows.day).all() or not (rows.train_end < rows.day).all()
            or not (rows.decision < rows.start - 900).all()
            or not rows.available.notna().equals(rows.y.notna())):
        raise ValueError("Invalid price history")
    signal = rows.share * (logit(rows.direct) - logit(rows.price))
    intercept = logit(rows.candidate) - logit(rows.price) - signal
    if intercept.groupby(rows.day).agg(lambda s: s.max() - s.min()).max() > 1e-10:
        raise ValueError("Inconsistent daily calibration")
    scored = rows[rows.y.notna()]
    w = 1 / scored.groupby("match_key").key.transform("size")
    metrics = {k: decompose(scored.price, scored.y, scored[k], w)
               for k in ("direct", "control", "candidate")}
    positive = rows.candidate * rows.odds > 1
    coverage = rows.drop_duplicates("match_key").match_key.map(leagues).fillna("unknown")
    return dict(rows=len(rows), matches=len(coverage), league=coverage.value_counts().to_dict(),
                graded=len(scored), graded_matches=scored.match_key.nunique(),
                hours=float(np.average((scored.start - scored.observed) / 3600, weights=w)),
                price=float(np.average(scored.price, weights=w)), observed=float(np.average(scored.y, weights=w)),
                intercept=float(np.average(intercept.loc[scored.index], weights=w)),
                signal=float(np.average(signal.loc[scored.index], weights=w)),
                peak_logit_gap=float((intercept + signal).max()),
                positive=int(positive.sum()), positive_matches=rows[positive].match_key.nunique(), metrics=metrics)
