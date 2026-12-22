"""Offline 081. Test same-stat coherence of simultaneous Unibet team and total prices."""
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, gammaincinv, logit
from threadpoolctl import threadpool_limits

from ullebets_v2.ev_model.team_strength import DAY, STATS

GROUP = ["match_key", "stat", "start", "observed"]
SCOPES = ["home", "away", "all"]


def probabilities(prices: pd.DataFrame) -> pd.Series:
    if (not prices.scope.isin(SCOPES).all() or not prices.stat.isin(STATS).all()
            or not (prices.observed < prices.start).all()
            or not ((prices.line > 0) & (prices.line % 1 == .5)).all()
            or not ((prices.odds > 1) & np.isfinite(prices.odds)).all()
            or prices.duplicated(GROUP + ["scope", "line"]).any()):
        raise ValueError("Invalid or conflicting price")
    corner = prices.stat == "cornerKicks"
    # An all-null, one-sided shot batch can arrive with an object column.
    under = pd.to_numeric(prices.under, errors="raise")
    if (not (prices.under.notna() == corner).all()
            or not ((under[corner] > 1) & np.isfinite(under[corner])).all()):
        raise ValueError("Unexpected under odds")
    p = 1 / prices.odds
    p = p.where(~corner, p / (p + 1 / under))
    if "price" in prices and not np.allclose(p, prices.price, atol=1e-10, rtol=0):
        raise ValueError("Mismatched market probability")
    return p


def balanced(prices: pd.DataFrame) -> pd.DataFrame:
    """Choose one balanced line per scope without using the final result."""
    p = probabilities(prices)
    return (prices.assign(price=p, distance=(p - .5).abs())
            .sort_values(["distance", "line"]).drop_duplicates(GROUP + ["scope"]))


def triples(prices: pd.DataFrame) -> pd.DataFrame:
    frame = balanced(prices)
    complete = frame.groupby(GROUP).scope.transform("size") == 3
    frame = frame[complete].copy()
    # Invert the Poisson tail only as a common scale for quoted half-lines.
    frame["rate"] = gammaincinv(np.floor(frame.line) + 1, frame.price)
    sign = np.where(frame.scope == "all", -1, 1)
    gap = (frame.rate * sign).groupby([frame[k] for k in GROUP]).transform("sum")
    frame["gap"] = -sign * gap / np.sqrt(frame.rate)
    return frame.sort_values(["observed", "match_key", "scope"]).reset_index(drop=True)


def _design(frame):
    return np.column_stack([*(frame.scope == s for s in SCOPES), logit(frame.price), frame.gap])


def fit(train, cutoff, *, with_gap):
    if (train.empty or train.stat.nunique() != 1 or not (train.available < cutoff).all()
            or not (train.available >= train.start + 10800).all()
            or not train.y.isin([0, 1]).all()):
        raise ValueError("Invalid training window")
    x = _design(train)
    offset = logit(train.price.to_numpy())
    y = train.y.to_numpy()
    weights = 1 / train.groupby("match_key").scope.transform("size").to_numpy()

    def loss(beta):
        z = offset + x @ beta
        value = weights @ (np.logaddexp(0., z) - y * z) + beta @ beta / 2
        return value, x.T @ (weights * (expit(z) - y)) + beta

    opt = minimize(loss, np.zeros(5), jac=True, method="L-BFGS-B",
                   bounds=[(None, None)] * 4 + [(0, None if with_gap else 0)])
    if not opt.success or not np.isfinite(opt.x).all():
        raise ValueError(f"Coherence fit failed: {opt.message}")
    return opt.x


def replay(archive, quotes, counts):
    pairs = counts[["h", "a"]].to_numpy(dtype=float)
    if (not np.isfinite(pairs).all() or (pairs < 0).any() or (pairs % 1 != 0).any()
            or counts.duplicated(["match_key", "stat"]).any()
            or not (counts.available >= counts.start + 10800).all()):
        raise ValueError("Invalid live counts")
    if (quotes.key.duplicated().any() or not quotes.v6.between(0, 1).all()
            or not ((quotes.observed <= quotes.created) & (quotes.created < quotes.start)).all()
            or set(quotes.match_key) & set(archive.match_key)):
        raise ValueError("Invalid comparison universe")
    frame = triples(quotes)
    # A decision needs all three scores, including the last one created.
    frame["decision"] = frame.groupby(GROUP).created.transform("max")
    frame["day"] = frame.observed // DAY * DAY
    frame = frame.merge(counts, on=["match_key", "stat", "home", "away", "start"],
                        how="left", validate="many_to_one")
    actual = np.select([frame.scope == "home", frame.scope == "away"],
                       [frame.h, frame.a], default=frame.h + frame.a)
    frame["y"] = np.where(np.isfinite(actual), (actual > frame.line).astype(float), np.nan)
    past = pd.concat([archive, frame], ignore_index=True)
    with threadpool_limits(limits=1):
        for (stat, day), batch in frame.groupby(["stat", "day"]):
            train = past[(past.stat == stat) & (past.available < day)]
            frame.loc[batch.index, "train_end"] = train.available.max()
            for name in ("control", "candidate"):
                beta = fit(train, day, with_gap=name == "candidate")
                frame.loc[batch.index, name] = expit(logit(batch.price) + _design(batch) @ beta)
            frame.loc[batch.index, "gap_weight"] = beta[-1]
    return frame


def select(frame):
    """First positive decision per stat and fixture, including pending matches."""
    over = frame.odds * frame.candidate - 1
    under = frame.under * (1 - frame.candidate) - 1
    under_wins = under > over
    best = frame.assign(ev=over.where(~under_wins, under),
                        side=np.where(under_wins, "under", "over"),
                        taken=frame.odds.where(~under_wins, frame.under))
    return (best[best.ev > 0].sort_values(["decision", "ev", "key"], ascending=[True, False, True])
            .drop_duplicates(["stat", "match_key"]))


def compare_closes(selections, closes, until):
    """Compare exact later official quotes independently of grade availability."""
    priced = selections.merge(closes, how="left", validate="many_to_one",
                          on=["offer", "match_key", "stat", "line", "scope", "start"])
    last = priced.close_over.where(priced.side == "over", priced.close_under)
    valid = ((priced.decision < priced.close_time) & (priced.close_time < priced.start)
             & (priced.close_time < until) & priced.side.isin(["over", "under"])
             & (last > 1) & np.isfinite(last))
    priced["clv"] = (priced.taken / last - 1).where(valid)
    return priced


def settle(selections, closes, until):
    graded = compare_closes(selections[selections.available < until], closes, until)
    graded["profit"] = graded.taken * np.where(graded.side == "over", graded.y, 1 - graded.y) - 1
    return graded


def interval(sample, alpha=.05):
    if len(sample) < 2:
        return None
    samples = np.random.default_rng(81).choice(sample, size=(10000, len(sample)))
    return np.quantile(samples.mean(axis=1), [alpha / 2, 1 - alpha / 2]).tolist()


def evaluate(frame, settled, until, *, comparisons=len(STATS)):
    if not (frame.train_end < frame.day).all():
        raise ValueError("Late training data")
    graded = frame[frame.available < until]
    if graded.empty or frame.stat.nunique() != 1 or not settled.stat.isin(frame.stat).all():
        raise ValueError("Expected one graded statistic")
    columns = ["candidate", "price", "control", "v6"]
    loss = graded[columns].sub(graded.y, axis=0).pow(2).groupby(graded.match_key).mean()
    mean = loss.mean()
    delta = interval(loss.candidate - loss.control, .05 / comparisons)
    roi = interval(settled.profit)
    passed = (len(loss) >= 150 and mean.candidate < mean.drop("candidate").min()
              and delta[1] < 0 and len(settled) >= 100 and roi[0] > 0)
    return dict(prices=len(frame), graded=len(graded), matches=len(loss), brier=mean.to_dict(),
                paired_interval=delta, bets=len(settled), roi_interval=roi,
                roi=settled.profit.mean() if len(settled) else None,
                official_closes=int(settled.clv.count()),
                mean_clv=settled.clv.mean() if settled.clv.count() else None,
                screen_passed=bool(passed))
