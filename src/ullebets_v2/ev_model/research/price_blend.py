"""One model for Unibet's price and our count forecast, learned on counts day by day (experiments 216-221).

    count of a row = price without margin ^ (1 - w) * forecast ^ w * (1 + level of the match's day + scope)

prices(which)       the bench rows with the price read through a fixed add-on (191) and the whole ladder. Uses no results.
walk(...)           Bayesian regression refitted every price day on results known before it. All three statistics together.
score(...)          loss against the control, 135, the price and the price models 170, 171 and 191, per statistic and per match
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ullebets_v2.ev_model.research import bench, core, shape
from ullebets_v2.ev_model.research.core import DAY, RELEASE, SCOPES, STATS

KEY = ["match_key", "stat", "scope"]
FOLDER = bench.DATA / "tmp/216"
CUT = bench.stamp(2026, 4, 1)  # settings are chosen on matches before this day and confirmed from it on
W0, W_SD = .5, .25  # before any result the price and the forecast count the same


def inside(stat, scope) -> np.ndarray:
    """The spread Unibet's own ladder is built with (191)."""
    return np.array([shape.UNIBET_SPREAD.get((s, "all" if c == "all" else "team"), bench.spread(s, c)) for s, c in zip(stat, scope)])


def prices(which="last", refresh=False) -> pd.DataFrame:
    """fair: mean count of the whole ladder without margin, near: the same from the bench line only."""
    path = FOLDER / f"prices_{which}.parquet"
    if path.exists() and not refresh:
        return pd.read_parquet(path)
    r, adds, lines = bench.load(f"rows_{which}"), shape.add_ons(which), shape.ladders(which)
    r["fair_price"] = shape.fair(r, adds)
    r["near"] = core.implied_mean(r.line, r.fair_price, r.spread)
    lines["q"], lines["inner"] = shape.fair(lines, adds), inside(lines.stat, lines.scope)
    m = shape.quick_mean(lines.line, lines.q, lines.inner)
    slope = (core.over(lines.line, m * 1.01, lines.inner) - core.over(lines.line, m, lines.inner)) / (.01 * m)
    lines["w"], lines["wm"] = slope ** 2 + 1e-12, (slope ** 2 + 1e-12) * m
    total = lines.groupby(KEY)[["w", "wm"]].sum()
    r = r.join((total.wm / total.w).rename("fair"), on=KEY)
    r["fair"] = r.fair.fillna(r.near)
    teams = bench.load("matches").set_index("match_key")
    r["league"] = r.match_key.map(teams.league.where(teams.named, "cup"))
    r["hours"] = (r.start - r.observed) / 3600
    r = r.sort_values(["day", "start", "match_key", "stat", "scope"], ignore_index=True)
    FOLDER.mkdir(parents=True, exist_ok=True)
    r.to_parquet(path, index=False)
    return r


def by_scope(r, forecasts) -> np.ndarray:
    """Forecast of each row's own count made on the day of the price. 135 where it is missing."""
    f = forecasts if isinstance(forecasts, pd.DataFrame) else pd.read_parquet(bench.DATA / f"forecasts/{forecasts}.parquet")
    m = r[["match_key", "day", "stat", "scope"]].merge(f[["match_key", "day", "stat", "h", "a"]], on=["match_key", "day", "stat"], how="left")
    value = np.select([m.scope == "home", m.scope == "away"], [m.h, m.a], m.h + m.a)
    return np.where(np.isfinite(value), value, r["mean"])


# --- Noise: the rows of one match are not separate results --------------------------------------------------------------

def result_correlation() -> tuple[np.ndarray, np.ndarray]:
    """Correlation between statistics of what 135 missed, same team and other team, on matches before the first price."""
    b = bench.load("baseline")
    b = b[b.games >= 5].merge(bench.load("jobs").query("kickoff and named"), on=["match_key", "day"])
    b = b[b.start < bench.TEST[0]]
    table, z = bench.load("matches").set_index("match_key"), {}
    for stat in STATS:
        x = b[b.stat == stat].set_index("match_key")
        for side in "ha":
            z[stat, side] = (table[f"{side}_{stat}_ALL"].reindex(x.index) - x[side]) / np.sqrt(x[side])
    c = pd.DataFrame(z).corr().to_numpy()  # order: statistic, side
    same = (c[0::2, 0::2] + c[1::2, 1::2]) / 2
    other = (c[0::2, 1::2] + c[1::2, 0::2]) / 2
    return same, (other + other.T) / 2


def noise(r: pd.DataFrame, offset: np.ndarray, nugget=.07) -> list:
    """Per match: its rows and the inverse covariance of count / offset. `nugget`: error of a single row's mean."""
    same, other = result_correlation()
    team, total = (np.array([bench.spread(s, k) for s in STATS]) for k in ("home", "all"))
    s, c = r.stat.map({k: i for i, k in enumerate(STATS)}).to_numpy(), np.searchsorted(SCOPES, r.scope)
    out = []
    for index in r.groupby("match_key", sort=False).indices.values():
        have = {(s[i], c[i]): offset[i] for i in index}
        mean = np.ones(6)
        for k in {s[i] for i in index}:
            both, a, h = (have.get((k, j)) for j in range(3))  # all, away, home
            if h is None and a is None:
                h, a = .55 * both, .45 * both
            elif h is None:
                h = max(both - a, a / 2) if both else a
            elif a is None:
                a = max(both - h, h / 2) if both else h
            mean[2 * k:2 * k + 2] = h, a
        sd = np.sqrt(np.repeat(team, 2) * mean)
        cor = np.empty((6, 6))
        cor[0::2, 0::2] = cor[1::2, 1::2] = same
        cor[0::2, 1::2] = other
        cor[1::2, 0::2] = other.T
        for k in range(3):
            cor[2 * k, 2 * k + 1] = cor[2 * k + 1, 2 * k] = (total[k] - team[k]) * (mean[2 * k] + mean[2 * k + 1]) / (2 * sd[2 * k] * sd[2 * k + 1])
        J = np.zeros((len(index), 6))
        for row, i in enumerate(index):
            if c[i] != 1:
                J[row, 2 * s[i]] = 1 / offset[i]
            if c[i] != 2:
                J[row, 2 * s[i] + 1] = 1 / offset[i]
        J = J * sd
        out.append((index, np.linalg.inv(J @ cor @ J.T + nugget ** 2 * np.eye(len(index)))))
    return out


# --- The regression ---------------------------------------------------------------------------------------------------

def one(index, size):
    return np.eye(size)[index]


def walk(r, offset, columns: dict, step=.003, start_sd=.03, scope_sd=.01, nugget=.07, actual=None) -> pd.DataFrame:
    """count / offset = 1 + level + scope + columns. Solved again every price day on results known before it. Returns mean and probability of over.

    columns: name -> (one value per row, prior sd). Every column gets its own coefficient per statistic.
    level: one per statistic, `start_sd` uncertain at the start, moves with steps of sd `step` a week. Training rows stand in the week of kickoff, predictions in the week of the price.
    """
    offset, s = np.asarray(offset, float), r.stat.map({k: i for i, k in enumerate(STATS)}).to_numpy()
    own, week = one(s, 3), lambda at: (np.asarray(at) // (7 * DAY)).astype(int) - int(r.day.min() // (7 * DAY))
    weeks = int(week(r.start).max())
    moved = lambda at: ((week(at)[:, None, None] >= np.arange(1, weeks + 1)[None, :, None]) * own[:, None, :]).reshape(len(r), -1).astype(float)
    fixed = [own, one(s * 3 + np.searchsorted(SCOPES, r.scope), 9), *(own * np.asarray(v, float)[:, None] for v, _ in columns.values())]
    X, T = np.column_stack([*fixed, moved(r.start)]), np.column_stack([*fixed, moved(r.day)])
    sd = np.concatenate([np.full(3, start_sd), np.full(9, scope_sd), *(np.full(3, v) for _, v in columns.values()), np.full(3 * weeks, step)])
    y = (r.actual.to_numpy(float) if actual is None else np.asarray(actual, float)) / offset - 1
    start = r.start.to_numpy()
    blocks = sorted(noise(r, offset, nugget), key=lambda block: start[block[0][0]])
    kickoff = np.array([start[index[0]] for index, _ in blocks])
    A, b, used, shift = np.diag(sd ** -2.), np.zeros(len(sd)), 0, np.zeros(len(r))
    for day, batch in sorted(r.groupby("day").indices.items()):
        n = np.searchsorted(kickoff, day - RELEASE)
        for index, W in blocks[used:n]:
            A += X[index].T @ W @ X[index]
            b += X[index].T @ (W @ y[index])
        used = n
        shift[batch] = T[batch] @ np.linalg.solve(A, b)
    mean = offset * np.clip(1 + shift, .5, 2)
    out = r[[*KEY, "day", "start", "line", "spread"]].assign(offset=offset, mean=mean, probability=over(r, mean))
    beta, error = np.linalg.solve(A, b), np.sqrt(np.diag(np.linalg.inv(A)))
    out.attrs["last"] = {name: [f"{beta[i]:+.3f}±{error[i]:.3f}" for i in range(12 + 3 * k, 15 + 3 * k)] for k, name in enumerate(columns)}
    return out


def over(r, mean):
    return core.over(r.line, mean, r.spread).clip(core.CLIP, 1 - core.CLIP)


def model(r, forecasts: dict, price="fair", weight=W0, extra=None, **options) -> pd.DataFrame:
    """forecasts: {name: file name, frame or values per row}. `weight` is shared equally between them before any result."""
    base = np.log(r[price].to_numpy(float))
    gaps = {f"vikt {name}": np.log(f if isinstance(f, np.ndarray) else by_scope(r, f)) - base for name, f in forecasts.items()}
    offset = np.exp(base + weight / max(len(gaps), 1) * sum(gaps.values())) if gaps else np.exp(base)
    columns = {**{name: (gap, W_SD) for name, gap in gaps.items()}, **(extra or {})}
    return walk(r, offset, columns, **options)


def level_gap(r, gap, half_life=14, matches=10) -> np.ndarray:
    """Mean gap per statistic in matches priced before the day, recent ones most, shrunk towards none. Uses no results."""
    m = r[["match_key", "stat", "day"]].assign(gap=gap).groupby(["stat", "day", "match_key"], as_index=False).gap.mean()
    out = np.zeros(len(r))
    for stat, x in m.groupby("stat"):
        day, value = x.day.to_numpy(), x.gap.to_numpy()
        now = np.unique(day)
        w = np.where(day[None] < now[:, None], np.exp2((day[None] - now[:, None]) / (half_life * DAY)), 0)
        i = (r.stat == stat).to_numpy()
        out[i] = ((w @ value) / (w.sum(1) + matches))[np.searchsorted(now, r.day[i])]
    return out


# --- Judging ----------------------------------------------------------------------------------------------------------

def references(which) -> pd.DataFrame:
    """The bench rows with the control, 135 and the price models made before this track."""
    r = bench.load(f"rows_{which}").dropna(subset=["blend"])
    old = pd.read_parquet(bench.DATA / f"tmp/168/joint_{which}.parquet")[[*KEY, "ny", "ny_mean", "s137", "s137_mean"]]
    new = pd.read_parquet(bench.DATA / "tmp/191/fair_means.parquet").query("which == @which")[[*KEY, "p_new", "mean_new"]]
    return r.merge(old, on=KEY, how="left").merge(new, on=KEY, how="left")


NAMES = {"kontroll": "control", "135": "blend", "pris": "price", "170": "ny", "171": "s137", "191": "p_new"}
MEANS = {"kontroll": "control_mean", "135": "blend_mean", "170": "ny_mean", "171": "s137_mean", "191": "mean_new"}


def losses(p, which) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Loss per bench row on the line and on the count, for `p` (match_key, stat, scope, start, probability, mean) and every reference."""
    r = references(which)
    r = r[r.start <= p.start.max()].merge(p[[*KEY, "probability", "mean"]].rename(columns=dict(mean="my_mean")), on=KEY, how="left")
    if r.probability.isna().any():
        raise ValueError("Every bench row needs a probability")
    keep = r[["match_key", "stat", "start"]]
    line = keep.assign(ny=core.binary_loss(r.y, r.probability), **{k: core.binary_loss(r.y, r[c]) for k, c in NAMES.items()})
    count = keep.assign(ny=core.log_loss(r.actual, r.my_mean, r.spread), **{k: core.log_loss(r.actual, r[c], r.spread) for k, c in MEANS.items()})
    return line, count


def per_match(d, column, against, stat=None) -> pd.Series:
    """Mean over the match's rows of the difference in loss. All statistics together when stat is None."""
    d = d if stat is None else d[d.stat == stat]
    return (d[column] - d[against]).groupby(d.match_key).mean()


def text(difference) -> str:
    v = np.asarray(difference, float)
    v = v[np.isfinite(v)]
    return f"{v.mean():+.5f} (z {v.mean() / (v.std(ddof=1) / np.sqrt(len(v))):+.2f})"


def score(p, which, name="", part="val", against=("kontroll", "170", "171"), counts=True):
    """part: val (before April 2026), test (from April), all."""
    line, count = losses(p, which)
    for d in (line, count):
        d["use"] = {"val": d.start < CUT, "test": d.start >= CUT, "all": d.start > 0}[part]
    line, count = line[line.use], count[count.use]
    for stat in (*STATS, None):
        a = line if stat is None else line[line.stat == stat]
        level = a.groupby("match_key")[["ny"]].mean().ny.mean()
        print(f"  {name} {which} {part} {'ALLA TRE' if stat is None else bench.SHORT[stat]} ({a.match_key.nunique()}): {level:.5f} | " + " | ".join(
            f"mot {k} {text(per_match(line, 'ny', k, stat))}" + (f", antal {text(per_match(count, 'ny', k, stat))}" if counts and k in MEANS else "") for k in against), flush=True)
