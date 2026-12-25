"""Learn small corrections on top of an existing count forecast, always from results known before the day."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ullebets_v2.ev_model.research import bench, core
from ullebets_v2.ev_model.research.core import DAY, RELEASE


def sides(stat: str, base: pd.DataFrame | None = None) -> pd.DataFrame:
    """Two rows per (match, day): the home count and the away count with the 135 mean as `offset`.

    `y` is the result, `own` and `opp` are the 135 means of the team and its opponent.
    """
    base = bench.load("baseline") if base is None else base
    b = base[base.stat == stat].merge(bench.load("jobs"), on=["match_key", "day"])
    table = bench.load("matches").set_index("match_key")
    parts = []
    for side, other, venue in (("h", "a", 1.), ("a", "h", 0.)):
        parts.append(pd.DataFrame(dict(match_key=b.match_key, day=b.day, stat=stat, side=side, venue=venue, start=b.start, league=b.league, named=b.named, kickoff=b.kickoff,
                                       games=b.games if "games" in b else np.nan, team=b.home if side == "h" else b.away, rival=b.away if side == "h" else b.home,
                                       offset=b[side], opp=b[other], y=b.match_key.map(table[f"{side}_{stat}_ALL"]))))
    return pd.concat(parts, ignore_index=True)


def fit_poisson(x, y, offset, weight, ridge):
    """log mean = log offset + x beta. Ridge per column, none on a column with ridge 0."""
    base = np.log(offset)

    def loss(beta):
        eta = base + x @ beta
        rate = np.exp(eta)
        return float(weight @ (rate - y * eta) + ridge @ beta ** 2 / 2), x.T @ (weight * (rate - y)) + ridge * beta

    return core.optimize(loss, np.zeros(x.shape[1]))


def prequential(rows: pd.DataFrame, columns: list[str], ridge=50., step=7, minimum=300, half_life=None, train_named=True, begin=None) -> pd.DataFrame:
    """Refit every `step` days. Training: kickoff rows whose result was known before the block, with all columns present.

    Columns are standardised on the training rows. Two unpenalised intercepts (home, away). Rows that lack a column keep the offset.
    Returns match_key, day, stat, h, a and the last coefficients in .attrs.
    """
    done = rows.dropna(subset=columns)
    train = done[done.kickoff & (done.named | (not train_named)) & done.y.notna() & (done.games >= 5)]
    if begin is not None:
        train = train[train.start >= begin]
    train = train.sort_values("start")
    start, mean, last = train.start.to_numpy(), pd.Series(rows.offset, rows.index).astype(float).copy(), None
    X, Y, O = train[columns].to_numpy(float), train.y.to_numpy(float), train.offset.to_numpy(float)
    V = np.column_stack([train.venue == 1, train.venue == 0]).astype(float)
    for block, batch in done.groupby(done.day // (step * DAY)):
        cutoff = block * step * DAY
        n = np.searchsorted(start, cutoff - RELEASE)
        if n < 2 * minimum:
            continue
        centre, scale = X[:n].mean(0), X[:n].std(0) + 1e-9
        weight = np.ones(n) if half_life is None else np.exp2((start[:n] - cutoff) / (half_life * DAY))
        beta = fit_poisson(np.column_stack([V[:n], (X[:n] - centre) / scale]), Y[:n], O[:n], weight, np.r_[0., 0., np.full(len(columns), float(ridge))])
        z = np.column_stack([batch.venue == 1, batch.venue == 0, (batch[columns].to_numpy(float) - centre) / scale]).astype(float)
        mean[batch.index] = batch.offset * np.exp(z @ beta)
        last = dict(zip(["home", "away", *columns], beta.round(4)))
    wide = rows.assign(mean=mean).pivot(index=["match_key", "day", "stat"], columns="side", values="mean").reset_index()
    wide.columns.name = None
    wide.attrs["beta"] = last
    return wide[["match_key", "day", "stat", "h", "a"]]


def save(forecasts: pd.DataFrame, number, name: str):
    folder = bench.DATA / "forecasts"
    folder.mkdir(parents=True, exist_ok=True)
    forecasts[["match_key", "day", "stat", "h", "a"]].to_parquet(folder / f"{number}_{name}.parquet", index=False)
