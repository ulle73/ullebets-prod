"""Price movement measured as the mean count implied by Unibet's price, for every match with two captures.

paths()      one row per match, statistic and scope with the first and the last capture
gap()        log(forecast / price) for any forecast in the bench format
cluster()    weighted least squares with match-clustered errors
report()     how far the price moves towards a forecast: a much quieter judge than match results
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ullebets_v2.ev_model.research import bench, core
from ullebets_v2.ev_model.research.core import DAY, SCOPES, STATS

KEYS = ["match_key", "stat", "scope"]
HOUR = 3600


def captures(period="ALL") -> pd.DataFrame:
    """Every capture in time order. A match stored by both the app and V2 is one path."""
    c = bench.load("captures")
    c = c[c.period == period].sort_values([*KEYS, "observed", "source"]).drop_duplicates([*KEYS, "observed"])
    return c.assign(hours=(c.start - c.observed) / HOUR, day=c.observed // DAY * DAY)


def paths(minimum_gap=1., c=None) -> pd.DataFrame:
    """First and last capture. p, q: log market mean first and last. pl, ql: the same from the whole ladder."""
    c = captures() if c is None else c
    keep = ["observed", "hours", "day", "source", "line", "over", "under", "price", "market_mean", "ladder_mean", "margin"]
    g = c.groupby(KEYS)[keep]
    out = g.first().join(g.last(), rsuffix="_last").join(c.groupby(KEYS)[["start", "actual", "spread"]].first()).join(c.groupby(KEYS).size().rename("captures")).reset_index()
    out = out[out.hours - out.hours_last >= minimum_gap].reset_index(drop=True)
    out["p"], out["q"], out["pl"], out["ql"] = (np.log(out[k]) for k in ("market_mean", "market_mean_last", "ladder_mean", "ladder_mean_last"))
    out["gap_hours"] = out.hours - out.hours_last
    m = bench.load("matches").set_index("match_key")
    out["league"], out["named"] = out.match_key.map(m.league), out.match_key.map(m.named)
    out["origin"] = np.where(out.source == out.source_last, out.source, "both")
    return out


def by_scope(rows, h, a):
    return np.select([rows.scope == "home", rows.scope == "away"], [h, a], h + a)


def attach(rows, forecasts, name, h="h", a="a", day="day") -> pd.DataFrame:
    """Adds column `name`: log of the forecast mean for the scope, made on the day of the first capture."""
    f = forecasts[["match_key", "day", "stat", h, a]].rename(columns={h: "_h", a: "_a", "day": day})
    r = rows.merge(f, on=["match_key", day, "stat"], how="left", validate="many_to_one")
    r[name] = np.log(by_scope(r, r["_h"], r["_a"]))
    return r.drop(columns=["_h", "_a"])


def standard(rows) -> pd.DataFrame:
    """Forecasts of 134, 135, 137 and the league mean, plus the fewest earlier games of the two teams."""
    base = bench.load("baseline")
    r = attach(rows, base, "m135")
    r = attach(r, base, "m134", "h_134", "a_134")
    r = attach(r, base, "league_mean", "h_league", "a_league")
    r = attach(r, pd.read_parquet(bench.DATA / "forecasts/137_goal_odds.parquet"), "m137")
    r = r.merge(base[["match_key", "day", "stat", "games"]], on=["match_key", "day", "stat"], how="left")
    return r[r.games >= 5].reset_index(drop=True)


def weights(rows) -> np.ndarray:
    return (1 / rows.groupby(["match_key", "stat"])["scope"].transform("size")).to_numpy()


def cluster(x, y, group, w):
    """Weighted least squares. Returns coefficients and match-clustered standard errors."""
    x, y, w = np.asarray(x, float), np.asarray(y, float), np.asarray(w, float)
    bread = np.linalg.pinv(x.T @ (w[:, None] * x))
    beta = bread @ (x.T @ (w * y))
    score = pd.DataFrame(x * (w * (y - x @ beta))[:, None]).groupby(np.asarray(group)).sum().to_numpy()
    n = len(score)
    return beta, np.sqrt(np.diag(bread @ (score.T @ score) @ bread) * n / max(n - 1, 1))


def scope_dummies(rows) -> np.ndarray:
    return np.column_stack([(rows.scope == s) for s in SCOPES]).astype(float)


def slope(rows, model, start="p", move=None, extra=("league_mean",)):
    """Share of the distance to the forecast that the price travels, with the pull to the league mean held apart."""
    y = rows.q - rows.p if move is None else move
    x = np.column_stack([scope_dummies(rows), rows[model] - rows[start], *(rows[e] - rows[start] for e in extra)])
    beta, error = cluster(x, y, rows.match_key, weights(rows))
    return beta[3], error[3], beta[4:]


def report(forecasts, number, name, rows=None, quiet=False) -> dict:
    """Judge a forecast by the price movement after the first capture. Needs every `at_first` pair in the bench format.

    alone: slope with the league mean held apart. beyond: slope when 135 is in the regression too.
    """
    r = standard(paths()) if rows is None else rows
    r = attach(r.drop(columns=["mine"], errors="ignore"), forecasts, "mine").dropna(subset=["mine"])
    out = {}
    for stat in [s for s in STATS if s in set(forecasts.stat)]:
        d = r[r.stat == stat]
        alone, beyond, old = slope(d, "mine"), slope(d, "mine", extra=("league_mean", "m135")), slope(d, "m135")
        out[stat] = dict(matches=d.match_key.nunique(), alone=alone[0], z=alone[0] / alone[1], beyond=beyond[0], z_beyond=beyond[0] / beyond[1], old=old[0], z_old=old[0] / old[1])
        if not quiet:
            o = out[stat]
            print(f"[{number} {name}] rörelse {bench.SHORT[stat]}: {o['matches']} matcher, b {o['alone']:+.3f} (z {o['z']:+.1f}), utöver 135 {o['beyond']:+.3f} (z {o['z_beyond']:+.1f}) | 135 ensam {o['old']:+.3f} (z {o['z_old']:+.1f})", flush=True)
    return out


def blended(forecasts, which="first") -> pd.DataFrame:
    """The 135 price rows with `mine` and `mine_mean`: the same daily refits as bench.price_report, for any forecast."""
    rows, out = bench.load(f"rows_{which}"), []
    for stat in [s for s in STATS if s in set(forecasts.stat)]:
        r = rows[rows.stat == stat].merge(forecasts[["match_key", "day", "stat", "h", "a"]].rename(columns=dict(h="fh", a="fa")), on=["match_key", "day", "stat"], how="left")
        r["new"] = pd.Series(by_scope(r, r.fh, r.fa), r.index).fillna(r["mean"])
        done = core.walk_forward_counts(r.drop(columns=["control", "blend", "weight", "control_mean", "blend_mean"]), column="new")
        mine = done.set_index(["match_key", "scope"])[["blend", "blend_mean", "weight"]].rename(columns=dict(blend="mine", blend_mean="mine_mean", weight="mine_weight"))
        out.append(r.drop(columns=["fh", "fa"]).join(mine, on=["match_key", "scope"]))
    return pd.concat(out, ignore_index=True)


def sides(rows, probability="mine") -> pd.DataFrame:
    """Both sides of every row with odds, chance, expected value and result. Shots only have the over side."""
    over = rows.assign(side="over", odds=rows.over, chance=rows[probability], win=rows.y)
    under = rows.assign(side="under", odds=rows.under, chance=1 - rows[probability], win=1 - rows.y)
    s = pd.concat([over, under], ignore_index=True).dropna(subset=["odds", "chance"])
    return s.assign(ev=s.chance * s.odds - 1)


def best(s, threshold=0.) -> pd.DataFrame:
    """The best bet per match and statistic above the threshold."""
    return s[s.ev > threshold].sort_values("ev", ascending=False).drop_duplicates(["match_key", "stat"])


def closing(rows) -> pd.DataFrame:
    """The last price moved to the line of the first: `last_mean` with the margin inside for shots, `last_fair` without margin."""
    last = bench.load("rows_last")
    last = last.assign(level=last.control_mean / last.market_mean, last_observed=last.observed, last_mean=last.market_mean, last_margin=1 / last.over + 1 / last.under - 1)
    r = rows.merge(last[[*KEYS, "last_observed", "last_mean", "last_margin", "level"]], on=KEYS, how="left")
    r["last_fair_mean"] = np.where(r.stat == "cornerKicks", r.last_mean, r.last_mean * r.level)
    ok = r.last_mean.notna()
    r.loc[ok, "last_over"] = core.over(r.line[ok], r.last_mean[ok], r.spread[ok])
    ok = r.last_fair_mean.notna()
    r.loc[ok, "fair_over"] = core.over(r.line[ok], r.last_fair_mean[ok], r.spread[ok])
    r["wait_hours"], r["hours"] = (r.last_observed - r.observed) / HOUR, (r.start - r.observed) / HOUR
    return r


def value(bets) -> pd.DataFrame:
    """clv: our odds over the last odds at the same line. value: our odds times the last chance without margin, minus one."""
    chance = np.where(bets.side == "over", bets.last_over, 1 - bets.last_over)
    fair = np.where(bets.side == "over", bets.fair_over, 1 - bets.fair_over)
    margin = np.where(bets.stat == "cornerKicks", bets.last_margin, 0.)
    return bets.assign(clv=bets.odds * chance * (1 + margin) - 1, value=bets.odds * fair - 1, profit=bets.win * bets.odds - 1)


def versus(forecasts, other, window="test", since=None) -> dict:
    """Team count log loss of one forecast against another on the same matches as bench.count_report."""
    jobs, table, base = bench.load("jobs"), bench.load("matches").set_index("match_key"), bench.load("baseline")
    low, high = bench.DEV if window == "dev" else bench.TEST
    low = low if since is None else since
    keys = ["match_key", "day", "stat"]
    t = jobs[jobs.kickoff & jobs.named & (jobs.start >= low) & (jobs.start < high)][["match_key", "day", "start"]]
    t = t.merge(base[base.games >= 5][keys], on=["match_key", "day"]).merge(forecasts[[*keys, "h", "a"]], on=keys).merge(other[[*keys, "h", "a"]], on=keys, suffixes=("", "_o"))
    out = {}
    for stat, r in t.groupby("stat"):
        y = {s: r.match_key.map(table[f"{s}_{stat}_ALL"]).to_numpy(float) for s in "ha"}
        loss = lambda e: sum(core.log_loss(y[s], r[s + e], bench.spread(stat)) for s in "ha") / 2
        out[stat] = bench.compare(loss("") - loss("_o"))
    return out


def poisson(x, y, offset, group, w):
    """Weighted Poisson regression with match-clustered errors. Offset is the log mean."""
    beta = np.zeros(x.shape[1])
    for _ in range(40):
        rate = np.exp(offset + x @ beta)
        step = np.linalg.solve(x.T @ ((w * rate)[:, None] * x), x.T @ (w * (y - rate)))
        beta += step
        if np.abs(step).max() < 1e-10:
            break
    rate = np.exp(offset + x @ beta)
    bread = np.linalg.inv(x.T @ ((w * rate)[:, None] * x))
    score = pd.DataFrame(x * (w * (y - rate))[:, None]).groupby(np.asarray(group)).sum().to_numpy()
    return beta, np.sqrt(np.diag(bread @ (score.T @ score) @ bread))


def encompass(rows, columns, price="market_mean"):
    """Does the result depend on `columns` (logs, e.g. log(forecast / price)) once the price is known? Returns coefficients and z.

    Zero: the price already holds everything. One for a single log(forecast / price): only the forecast counts.
    """
    d = rows.dropna(subset=[price, "actual", *columns])
    x = np.column_stack([scope_dummies(d), d[columns]])
    w = (1 / d.groupby("match_key").scope.transform("size") / d.spread).to_numpy()
    beta, error = poisson(x, d.actual.to_numpy(float), np.log(d[price].to_numpy(float)), d.match_key, w)
    return beta[3:], beta[3:] / error[3:], d.match_key.nunique()
