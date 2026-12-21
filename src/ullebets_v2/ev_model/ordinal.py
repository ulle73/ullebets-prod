"""085. Calibrate a categorical distribution over threshold intervals."""
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, gammainc, gammaincinv, logit
from threadpoolctl import threadpool_limits

from ullebets_v2.ev_model.price_coherence import GROUP, interval, probabilities
from ullebets_v2.ev_model.team_strength import DAY, STATS

LAYER = GROUP + ["scope"]


def curves(rows):
    frame = rows.assign(price=probabilities(rows)).sort_values(LAYER + ["line"])
    groups = frame.groupby(LAYER)
    valid = (groups.line.transform("size") >= 2)
    inversions = groups.price.diff() > 0
    valid &= ~inversions.groupby(groups.ngroup()).transform("any")
    frame = frame[valid].copy()
    frame["implied"] = gammaincinv(np.floor(frame.line) + 1, frame.price)
    center = frame.groupby(LAYER).implied.transform("median")
    frame["tail"] = .95 * frame.price + .05 * gammainc(np.floor(frame.line) + 1, center)
    return frame.reset_index(drop=True)


class Ladders:
    """Ragged array layout. Each price block gains one final unbounded bin."""

    def __init__(self, rows):
        self.rows = rows.sort_values(LAYER + ["line"]).reset_index(drop=True)
        layer = self.rows.groupby(LAYER, sort=False)
        self.lengths = layer.size().to_numpy()
        if len(self.lengths) == 0 or self.lengths.min() < 2:
            raise ValueError("Missing complete ladders")
        self.starts = np.cumsum(np.r_[0, self.lengths[:-1] + 1])
        self.ends = self.starts + self.lengths
        self.group = np.repeat(np.arange(len(self.starts)), self.lengths + 1)
        self.quoted = np.ones(len(self.group), dtype=bool)
        self.quoted[self.ends] = False
        cdf = np.ones(len(self.group))
        cdf[self.quoted] = 1 - self.rows["tail"].to_numpy()
        left = np.roll(cdf, 1)
        left[self.starts] = 0
        self.mass = cdf - left
        if not (self.mass > 0).all():
            raise ValueError("Invalid interval mass")
        midpoint = left + cdf - 1
        meta = layer[["match_key", "scope"]].first().reset_index(drop=True)
        total = (meta.scope == "all").to_numpy()[self.group]
        self.features = np.column_stack([midpoint, midpoint ** 2, midpoint * total])
        self.weights = 1 / meta.groupby("match_key").scope.transform("size").to_numpy()
        self.offset = logit(self.rows.price.to_numpy())
        self.base = np.column_stack([self.rows.scope != "all", self.rows.scope == "all", self.offset])

    def distribution(self, beta):
        scores = self.features @ beta + np.log(self.mass)
        scores -= np.maximum.reduceat(scores, self.starts)[self.group]
        raw = np.exp(scores)
        return raw / np.add.reduceat(raw, self.starts)[self.group]

    def predict(self, beta):
        mass = self.distribution(beta)
        cdf = np.cumsum(mass)
        before = np.r_[0., cdf[self.ends[:-1]]]
        return (1 - (cdf - before[self.group]))[self.quoted]

    def fit(self):
        y = self.rows.y.to_numpy()
        grouped = self.rows.groupby(LAYER, sort=False).y
        if not np.isin(y, [0, 1]).all() or grouped.diff().gt(0).any():
            raise ValueError("Contradictory or missing interval outcome")
        realized = self.starts + grouped.sum().to_numpy(dtype=int)
        weights = np.repeat(self.weights / self.lengths, self.lengths)

        def ordinal(beta):
            mass = self.distribution(beta)
            value = -self.weights @ np.log(mass[realized])
            residual = mass * self.weights[self.group]
            residual[realized] -= self.weights
            return value + beta @ beta / 2, self.features.T @ residual + beta

        def binary(beta):
            eta = self.offset + self.base @ beta
            value = weights @ (np.logaddexp(0., eta) - y * eta)
            return value + beta @ beta / 2, self.base.T @ (weights * (expit(eta) - y)) + beta

        return _fit(ordinal), _fit(binary)


def _fit(objective):
    opt = minimize(objective, np.zeros(3), method="L-BFGS-B", jac=True)
    if not opt.success or not np.isfinite(opt.x).all():
        raise ValueError(f"Distribution fit failed: {opt.message}")
    return opt.x


def replay(archive, quotes):
    if (quotes.key.duplicated().any() or set(archive.match_key) & set(quotes.match_key)
            or not ((quotes.decision >= quotes.observed) & (quotes.decision < quotes.start)).all()):
        raise ValueError("Invalid score identity or price timing")
    columns = LAYER + ["line", "price", "tail", "y", "available"]
    data = pd.concat([archive[columns], quotes[columns]], ignore_index=True)
    known = data.available.notna()
    if not (data.available[known] >= data.start[known] + 10800).all():
        raise ValueError("Invalid release time")
    results = []
    with threadpool_limits(limits=1):
        for stat, test in quotes.groupby("stat"):
            history = data[data.stat == stat]
            for day, batch in test.groupby(test.observed // DAY * DAY):
                train = history[history.available < day]
                beta, control = Ladders(train).fit()
                current = Ladders(batch)
                result = current.rows.assign(day=day, train_end=train.available.max(),
                                             candidate=current.predict(beta),
                                             control=expit(current.offset + current.base @ control))
                results.append(result)
    return pd.concat(results, ignore_index=True)


def evaluate(frame, settled, until):
    if (not (frame.train_end < frame.day).all() or frame.stat.nunique() != 1
            or not frame.candidate.between(0, 1).all()
            or frame.sort_values("line").groupby(LAYER).candidate.diff().gt(0).any()):
        raise ValueError("Invalid ordinal prediction")
    graded = frame[frame.available < until]
    cols = ["candidate", "price", "control"]
    errors = graded[cols].sub(graded.y, axis=0).pow(2)
    per_curve = errors.groupby([graded[k] for k in LAYER]).mean()
    loss = per_curve.groupby(level="match_key").mean()
    mean = loss.mean()
    anchors = graded[graded.v6.notna()]
    paired = anchors[["candidate", "v6"]].sub(anchors.y, axis=0).pow(2).groupby(anchors.match_key).mean()
    delta = interval(loss.candidate - loss.control, .05 / len(STATS))
    roi = interval(settled.profit)
    passed = (len(loss) >= 150 and mean.candidate < min(mean.price, mean.control)
              and paired.candidate.mean() < paired.v6.mean() and delta[1] < 0
              and len(settled) >= 100 and roi[0] > 0)
    return dict(prices=len(frame), graded=len(graded), ladders=len(per_curve), matches=len(loss),
                brier=mean.to_dict(), paired_interval=delta, anchor_brier=paired.mean().to_dict(),
                anchor_prices=len(anchors), bets=len(settled), roi_interval=roi,
                roi=settled.profit.mean() if len(settled) else None,
                official_closes=int(settled.clv.count()),
                mean_clv=settled.clv.mean() if settled.clv.count() else None,
                screen_passed=bool(passed))
