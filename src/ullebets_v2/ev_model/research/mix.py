"""Combine saved count forecasts and compare many of them quickly on the same matches."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ullebets_v2.ev_model.research import bench, core
from ullebets_v2.ev_model.research.core import STATS

FOLDER = bench.DATA / "forecasts"


def find(number) -> str:
    """'138' -> '138_odds_partner'. A full name is returned as it is."""
    hits = sorted(FOLDER.glob(f"{number}*.parquet"))
    if not hits:
        raise FileNotFoundError(number)
    return hits[0].stem


def read(name) -> pd.DataFrame:
    return pd.read_parquet(FOLDER / f"{find(name)}.parquet").set_index(bench.KEYS)[["h", "a"]]


def mix(names, weights=None) -> pd.DataFrame:
    """Weighted geometric mean of the forecasts. A pair that some of them lack gets the mean of the others."""
    w = np.ones(len(names)) if weights is None else np.asarray(weights, float)
    parts = [np.log(read(n)) for n in names]
    index = parts[0].index
    for p in parts[1:]:
        index = index.union(p.index)
    total, seen = np.zeros((len(index), 2)), np.zeros((len(index), 2))
    for k, p in zip(w, parts):
        x = p.reindex(index).to_numpy()
        total, seen = total + k * np.nan_to_num(x), seen + k * np.isfinite(x)
    return pd.DataFrame(np.exp(total / seen), index, ["h", "a"]).reset_index()


def learned(names, looseness=.25, step=7, half_life=None, spread_scale=None):
    """Mixture whose weights are corrected every `step` days from all known kickoff results of the seven leagues.

    Start: equal weights. The deviation of each weight has prior standard deviation `looseness`. No intercepts: every
    forecast already follows the level. Returns the forecasts and the last weights per statistic.
    """
    from ullebets_v2.ev_model.research import stack
    from ullebets_v2.ev_model.research.core import DAY, RELEASE

    centre = mix(names)
    base = centre.merge(bench.load("baseline")[[*bench.KEYS, "games"]], on=bench.KEYS)
    logs = {n: np.log(read(n)) for n in names}
    out, last = [], {}
    for s in STATS:
        rows = stack.sides(s, base)
        index = pd.MultiIndex.from_frame(rows[bench.KEYS])
        home = (rows.side == "h").to_numpy()
        x = np.column_stack([np.where(home, logs[n].h.reindex(index), logs[n].a.reindex(index)) for n in names]) - np.log(rows.offset.to_numpy())[:, None]
        x = np.where(np.isfinite(x), x, 0.)
        use = (rows.kickoff & rows.named & rows.y.notna() & (rows.games >= 5)).to_numpy()
        start, y, offset, day = rows.start.to_numpy(), rows.y.to_numpy(float), rows.offset.to_numpy(float), rows.day.to_numpy()
        k = bench.spread(s) if spread_scale is None else spread_scale
        mean = offset.copy()
        for block in np.unique(day // (step * DAY)):
            now = day // (step * DAY) == block
            cutoff = block * step * DAY
            i = use & (start + RELEASE < cutoff)
            w = np.zeros(len(names))
            if i.sum() >= 100:
                share = (np.ones(i.sum()) if half_life is None else np.exp2((start[i] - cutoff) / (half_life * DAY))) / k
                w = stack.fit_poisson(x[i], y[i], offset[i], share, np.full(len(names), 1 / looseness ** 2))
            mean[now] = offset[now] * np.exp(x[now] @ w)
        last[s] = {n: round(float(1 / len(names) + v), 2) for n, v in zip(names, w)}
        wide = rows.assign(mean=mean).pivot(index=bench.KEYS, columns="side", values="mean").reset_index()
        wide.columns.name = None
        out.append(wide[[*bench.KEYS, "h", "a"]])
    return pd.concat(out, ignore_index=True), last


class Counts:
    """Team count losses per match at the kickoff day, for quick comparisons without printing. window: dev or test."""

    def __init__(self, window="dev"):
        jobs, table, base = bench.load("jobs"), bench.load("matches").set_index("match_key"), bench.load("baseline")
        low, high = bench.DEV if window == "dev" else bench.TEST
        t = jobs[jobs.kickoff & jobs.named & (jobs.start >= low) & (jobs.start < high)][["match_key", "day", "start", "league"]]
        t = t.merge(base[base.games >= 5], on=["match_key", "day"]).join(table[[f"{x}_{s}_ALL" for x in "ha" for s in STATS]], on="match_key")
        self.rows = {}
        for s in STATS:
            r = t[t.stat == s].rename(columns={f"h_{s}_ALL": "yh", f"a_{s}_ALL": "ya"}).set_index(bench.KEYS)
            self.rows[s] = r.assign(loss135=self._loss(r.yh, r.ya, r.h, r.a, s))

    @staticmethod
    def _loss(yh, ya, h, a, s):
        k = bench.spread(s)
        return (core.log_loss(np.asarray(yh, float), np.asarray(h, float), k) + core.log_loss(np.asarray(ya, float), np.asarray(a, float), k)) / 2

    def loss(self, f: pd.DataFrame, s) -> pd.Series:
        """f: indexed by match_key, day, stat with h, a. Missing pairs keep 135."""
        r = self.rows[s]
        g = f.reindex(r.index)
        h, a = g.h.fillna(r.h), g.a.fillna(r.a)
        return pd.Series(self._loss(r.yh, r.ya, h, a, s), r.index)

    def against(self, f, other=None) -> dict:
        """{stat: (mean difference, z)} against another forecast, or 135."""
        out = {}
        for s in STATS:
            d = self.loss(f, s) - (self.rows[s].loss135 if other is None else self.loss(other, s))
            out[s] = (float(d.mean()), float(d.mean() / (d.std(ddof=1) / np.sqrt(len(d)))) if d.std() > 0 else 0.)
        return out


def text(result: dict) -> str:
    """Ten-thousandths of log loss per team, z in brackets, and the mean over the three statistics."""
    return " ".join(f"{1e4 * result[s][0]:+6.0f} ({result[s][1]:+.1f})" for s in STATS) + f" | snitt {1e4 * np.mean([result[s][0] for s in STATS]):+6.1f}"
