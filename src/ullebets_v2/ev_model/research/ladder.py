"""Every line and every capture of Unibet's price ladder as one table. Used by experiments 168-173.

A quote is one line in one capture. Quotes of one match are not independent: average within the match first.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.special import expit

from ullebets_v2.ev_model.research import bench, core
from ullebets_v2.ev_model.research.core import DAY

FOLDER = bench.DATA / "tmp/168"
SPLIT = bench.SHIFT  # season break: choose before, confirm after
MARKET = ["match_key", "stat", "period", "scope"]
CAPTURE = [*MARKET, "observed", "source"]
NAMES = {("cornerKicks", "ALL"): "hörnor", ("cornerKicks", "1ST"): "hörnor 1:a", ("cornerKicks", "2ND"): "hörnor 2:a", ("shotsOnGoal", "ALL"): "skott på mål", ("totalShots", "ALL"): "skott"}


def _implied(line, price, spread):
    """implied_mean on the distinct combinations only, prices repeat a lot."""
    frame = pd.DataFrame(dict(line=line, price=np.round(price, 7), spread=spread))
    one = frame.drop_duplicates()
    one = one.assign(mean=core.implied_mean(one.line, one.price, one.spread))
    return frame.merge(one, on=["line", "price", "spread"], how="left")["mean"].to_numpy()


def quotes(refresh=False) -> pd.DataFrame:
    """All usable quotes with the features that were known when the price was taken, and the result y."""
    path = FOLDER / "quotes.parquet"
    if path.exists() and not refresh:
        return pd.read_parquet(path)
    p = bench.load_prices()
    p = p[p.ladder_ok & (p.observed <= p.start - 300) & p.over.gt(1)]
    p = p[(p.stat != "cornerKicks") | p.under.gt(1)].reset_index(drop=True)
    p["market"] = [NAMES[k] for k in zip(p.stat, p.period)]
    p["price"] = core.fair_over(p.over.to_numpy(), p.under.to_numpy())
    p["margin"] = 1 / p.over + 1 / p.under - 1
    p["spread"] = np.where(p.scope == "all", p.stat.map(lambda s: bench.spread(s, "all")), p.stat.map(lambda s: bench.spread(s)))
    p["line_mean"] = _implied(p.line, p.price, p.spread)
    captures = bench.load("captures")
    p = p.merge(captures[[*CAPTURE, "market_mean", "ladder_mean", "lines"]], on=CAPTURE, how="left", validate="many_to_one")
    p["distance"] = (p.line - p.market_mean) / np.sqrt(p.spread * p.market_mean)
    p["hours"] = p.minutes_before / 60
    group = p.groupby(MARKET)["observed"]
    p["is_first"], p["is_last"] = p.observed == group.transform("min"), p.observed == group.transform("max")
    p["day"] = p.observed // DAY * DAY
    matches = bench.load("matches")
    p = p.merge(matches[["match_key", "league", "named"]], on="match_key", how="left")
    goals = bench.load("goals_jobs")[["match_key", "day", "gh", "ga"]].dropna().sort_values("day")
    p = pd.merge_asof(p.sort_values("day", kind="stable"), goals, on="day", by="match_key").reset_index(drop=True)
    p["y"] = (p.actual > p.line).astype(float)
    p["late"] = p.start >= SPLIT
    FOLDER.mkdir(parents=True, exist_ok=True)
    p.to_parquet(path, index=False)
    return p


def capture_means(refresh=False) -> pd.DataFrame:
    """One row per capture: `mean` from the whole ladder on clean prices (additive margin), `near` from the line nearest even odds."""
    path = FOLDER / "ladder_means.parquet"
    if path.exists() and not refresh:
        return pd.read_parquet(path)
    from ullebets_v2.ev_model.research.price_control import clean_price
    q = quotes()
    q["clean"] = clean_price(q.over.to_numpy(), q.under.to_numpy())
    q["line_clean"], q["w"], q["gap"] = _implied(q.line, q.clean, q.spread), q.clean * (1 - q.clean), (q.clean - .5).abs()
    group = [q[k] for k in CAPTURE]
    out = ((q.line_clean * q.w).groupby(group).sum() / q.w.groupby(group).sum()).rename("mean").reset_index()
    near = q.sort_values([*CAPTURE, "gap", "line"]).drop_duplicates(CAPTURE).rename(columns=dict(line_clean="near"))
    out = out.merge(near[[*CAPTURE, "near", "market_mean", "start", "actual", "spread", "hours"]], on=CAPTURE)
    out.to_parquet(path, index=False)
    return out


def zscore(per_match) -> tuple[float, float, int]:
    """Mean, z and number of matches for one value per match."""
    v = np.asarray(per_match, float)
    v = v[np.isfinite(v)]
    n = len(v)
    if n < 2 or v.std() == 0:
        return (float(v.mean()) if n else np.nan), 0., n
    return float(v.mean()), float(v.mean() / (v.std(ddof=1) / np.sqrt(n))), n


def fit_logistic(x, y, offset, weight, ridge):
    """logit p = offset + x beta, Newton steps."""
    beta = np.zeros(x.shape[1])
    ridge = np.broadcast_to(np.asarray(ridge, float), beta.shape)
    for _ in range(50):
        p = expit(offset + x @ beta)
        gradient = x.T @ (weight * (p - y)) + ridge * beta
        step = np.linalg.solve((x * (weight * p * (1 - p))[:, None]).T @ x + np.diag(ridge + 1e-9), gradient)
        beta -= step
        if np.abs(step).max() < 1e-8:
            break
    return beta


def weekly(q: pd.DataFrame, model, minimum=100, step=7) -> np.ndarray:
    """model(train, batch, cutoff) -> prediction per row of batch. Training rows: matches whose result was known before the week of the price."""
    order = np.argsort(q.start.to_numpy(), kind="stable")
    train, start = q.iloc[order], q.start.to_numpy()[order]
    first_match = np.cumsum(~train.match_key.duplicated())
    out = np.full(len(q), np.nan)
    block = (q.observed // (step * DAY)).to_numpy()
    for b in np.unique(block):
        cutoff = b * step * DAY
        n = np.searchsorted(start, cutoff - core.RELEASE)
        if n and first_match[n - 1] >= minimum:
            here = np.flatnonzero(block == b)
            out[here] = model(train.iloc[:n], q.iloc[here], cutoff)
    return out


def decay(train, cutoff, half_life=None):
    """Weight per row: every match counts once, older matches less."""
    w = 1 / train.groupby("match_key").line.transform("size").to_numpy()
    return w if half_life is None else w * np.exp2((train.start.to_numpy() - cutoff) / (half_life * DAY))
