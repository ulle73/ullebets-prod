"""100. Price-only transfer from historical early-to-close movements."""
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from threadpoolctl import threadpool_limits

from ullebets_v2.ev_model.next_quote import calibration
from ullebets_v2.ev_model.price_coherence import (
    DAY, compare_closes, evaluate, interval, probabilities, select, settle,
)

TARGETS = (("totalShots", "ALL"), ("shotsOnGoal", "ALL"), ("cornerKicks", "ALL"),
           ("cornerKicks", "1ST"), ("cornerKicks", "2ND"))
IDENTITY = ["match_key", "home", "away", "start", "stat", "period"]


def archive_prices(rows, counts):
    """Match both corner sides at the same instant without requiring a future price."""
    rows = rows.rename(columns={"stat_key": "stat", "line_value": "line"})
    keys = IDENTITY + ["event_id", "scope", "line"]
    if (rows.duplicated(keys + ["direction"]).any() or not (rows.observed < rows.start - 900).all()
            or not rows.direction.isin(["over", "under"]).all()
            or not rows.closing_time.isna().equals(rows.closing_odds.isna())
            or not (rows.start - rows.closing_time).dropna().between(300, 900).all()):
        raise ValueError("Invalid archive receipts")
    other = rows[rows.direction == "under"].rename(columns={
        "odds": "under", "closing_time": "under_time", "closing_odds": "close_under"})
    prices = rows[rows.direction == "over"].merge(
        other[keys + ["observed", "under", "under_time", "close_under"]],
        on=keys + ["observed"], how="left", validate="one_to_one")
    corner = prices.stat == "cornerKicks"
    prices = prices[~corner | prices.under.notna()].copy()
    prices["scope"] = prices.scope.replace({"total": "all"})
    # Missing/inconsistent later quotes only remove movement labels.
    prices["close_under"] = prices.close_under.where(prices.under_time == prices.closing_time)
    prices["target"] = closing_probability(prices, prices.closing_odds, prices.close_under)
    prices = prices.merge(counts, on=IDENTITY, how="left", validate="many_to_one")
    if prices[["h", "a", "available"]].isna().any().any():
        raise ValueError("Unverified archive label")
    actual = prices.h.where(prices.scope != "away", 0) + prices.a.where(prices.scope != "home", 0)
    return prices.assign(y=(actual > prices.line).astype(int))


def closing_probability(rows, over, under):
    p = 1 / over.where((over > 1) & np.isfinite(over))
    other = 1 / under.where((under > 1) & np.isfinite(under))
    return p.where(rows.stat != "cornerKicks", p / (p + other))


def design(frame):
    price = logit(frame.price.to_numpy())
    lead = np.log1p((frame.start - frame.observed) / 3600)
    line = np.log(frame.line)
    return np.column_stack([price, price ** 2, frame.scope == "home", frame.scope == "all",
                            line, lead, price * lead, price * line])


def movement(paired, batch):
    x = design(paired)
    w = 1 / paired.groupby("match_key").line.transform("size").to_numpy()
    center = np.average(x, axis=0, weights=w)
    sd = np.sqrt(np.average((x - center) ** 2, axis=0, weights=w))
    sd[sd < 1e-8] = 1.
    x = (x - center) / sd
    y = (logit(paired.target) - logit(paired.price)).to_numpy()
    mean = np.average(y, weights=w)
    xtw = x.T * w
    slope = np.linalg.solve(xtw @ x + np.eye(x.shape[1]), xtw @ (y - mean))
    return mean + (design(batch) - center) / sd @ slope


def forecast(history, quotes):
    """Produce predictions before any access to V2 outcomes or closing prices."""
    fields = ["stat", "period"]
    universe = pd.concat([history[fields], quotes[fields]]).drop_duplicates()
    if (len(universe) != 1 or quotes.empty or history.empty or quotes.key.duplicated().any()
            or set(history.match_key) & set(quotes.match_key)
            or not (history.available >= history.start + 10800).all()
            or not history.available.max() < quotes.observed.min()
            or not ((quotes.observed <= quotes.created) & (quotes.created < quotes.start)).all()):
        raise ValueError("Invalid transfer boundary")
    history = history.assign(price=probabilities(history))
    batch = quotes[quotes.created < quotes.start - 900].copy()
    # A single-sided JSON batch has an all-null object column, even after slicing.
    batch["under"] = pd.to_numeric(batch.under, errors="raise")
    batch["price"] = probabilities(batch)
    paired = history.dropna(subset=["target"])
    if paired.match_key.nunique() < 50:
        raise ValueError("Insufficient independent historical pairs")
    with threadpool_limits(limits=1):
        change = movement(paired, batch)
        beta = calibration(history)
    z = logit(batch.price)
    bias = np.where(batch.scope == "all", beta[1], beta[0])
    if not np.isfinite(change).all():
        raise ValueError("Invalid transfer")
    return batch.assign(day=batch.observed // DAY * DAY, decision=batch.created,
                        train_end=history.available.max(), shifted=expit(z + change),
                        control=expit(bias + (1 + beta[2]) * z),
                        candidate=expit(bias + (1 + beta[2]) * (z + change)))


def assess(frame, closes, until):
    picks = select(frame)
    graded = settle(picks, closes, until)
    priced = compare_closes(picks, closes, until)
    result = evaluate(frame, graded, until, comparisons=len(TARGETS))
    rows = compare_closes(frame.assign(side="over", taken=frame.odds), closes, until)
    rows["target"] = closing_probability(rows, rows.close_over, rows.close_under).where(rows.clv.notna())
    valid = rows[rows.target.notna()]
    losses = valid[["price", "shifted"]].sub(valid.target, axis=0).pow(2).groupby(valid.match_key).mean()
    ci = interval(losses.shifted - losses.price, .05 / len(TARGETS))
    result.update(picks=len(priced), price_only_closes=int(priced.clv.count()),
                  price_only_mean=priced.clv.mean() if priced.clv.count() else None,
                  pairs=len(valid), paired_matches=len(losses), mse=losses.mean().to_dict() if len(losses) else {},
                  mse_interval=ci,
                  screen_passed=bool(result["screen_passed"] and len(losses) >= 150 and ci[1] < 0))
    return result, rows, priced, graded
