"""A better price-only control (experiment 170). Uses prices and results of priced matches, never team knowledge.

rows(which)         the bench rows with a price mean where the margin is removed and the whole ladder is used
level(rows)         135's own level correction (30 days, 20 matches) applied to the price
dynamic(rows)       mixed model on the relative error of the price: level over time, scope, league, slopes. Sizes by marginal likelihood
judge(...)          what count forecasts add on top of any control, with the same daily refits as the bench
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from ullebets_v2.ev_model.research import bench, core, ladder
from ullebets_v2.ev_model.research.core import DAY, RELEASE, SCOPES, STATS

HALF_MARGIN = .0445  # half of the 8.9 % corners carry, see 169
KEY = ["match_key", "stat", "scope"]


def clean_price(over, under):
    """Additive (= Shin) removal of the margin. One-sided prices get the margin corners have."""
    raw = 1 / over
    return np.clip(np.where(np.isnan(under), raw - HALF_MARGIN, raw - (raw + 1 / under - 1) / 2), .004, .996)


def rows(which="last") -> pd.DataFrame:
    """Every 135 row (also those before its first prediction) with near_mean and ladder_mean on clean prices, and the first mean of the match."""
    base = bench.load(f"rows_{which}")
    q = ladder.quotes()
    q = q[q.period == "ALL"].copy()
    q["clean"] = clean_price(q.over.to_numpy(), q.under.to_numpy())
    q["clean_mean"] = ladder._implied(q.line, q.clean, q.spread)
    weight = q.clean * (1 - q.clean)
    capture = [*KEY, "observed", "source"]
    group = [q[k] for k in capture]
    means = ((q.clean_mean * weight).groupby(group).sum() / weight.groupby(group).sum()).rename("clean_ladder").reset_index()
    first = means.sort_values("observed").drop_duplicates(KEY).set_index(KEY).clean_ladder.rename("first_ladder")
    r = base.merge(means, on=capture, how="left", validate="one_to_one").join(first, on=KEY)
    r["clean"] = clean_price(r.over.to_numpy(), r.under.to_numpy())
    r["near_mean"] = core.implied_mean(r.line, r.clean, r.spread)
    r["clean_ladder"] = r.clean_ladder.fillna(r.near_mean)
    r["first_ladder"] = r.first_ladder.fillna(r.clean_ladder)
    teams = bench.load("matches").set_index("match_key")
    r["league"] = r.match_key.map(teams.league.where(teams.named, "cup"))
    return r.sort_values(["day", "match_key", "scope"], ignore_index=True)


def level(r: pd.DataFrame, column="near_mean", half_life=30, matches=20) -> pd.Series:
    """Recent actual over price-implied total, shrunk towards one with `matches` typical matches."""
    out = pd.Series(1., r.index)
    for stat, part in r.groupby("stat"):
        total = part[part.scope == "all"].sort_values("start")
        start, made, real = total.start.to_numpy(), total[column].to_numpy(), total.actual.to_numpy(float)
        for day, index in part.groupby("day").groups.items():
            n = np.searchsorted(start, day - RELEASE)
            if n:
                w = np.exp2((start[:n] - day) / (half_life * DAY))
                prior = matches * made[:n].mean()
                out.loc[index] = (w @ real[:n] + prior) / (w @ made[:n] + prior)
    return out


def leveled(r: pd.DataFrame, column="near_mean", **options) -> pd.DataFrame:
    """Price mean times level, then the bench's own constant per scope. Adds new_mean and new."""
    out = r.copy()
    out["market_mean"] = r[column] * level(r, column, **options)
    parts = []
    for stat, part in out.groupby("stat"):
        done = core.walk_forward_counts(part.drop(columns=["control", "blend", "weight", "control_mean", "blend_mean"]))
        parts.append(done.set_index(KEY)[["control_mean", "control"]].rename(columns=dict(control_mean="new_mean", control="new")))
    return r.join(pd.concat(parts), on=KEY)


# The dynamic model. Each group of columns shares one prior standard deviation; time groups are AR(1) over weeks.
class Design:
    def __init__(self, r: pd.DataFrame, slow_weeks=4):
        week = (r.day // (7 * DAY)).to_numpy()
        self.first = int(min(week.min(), (r.start // (7 * DAY)).min()))
        self.weeks = int(week.max()) - self.first + 1
        self.leagues = sorted(r.league.unique())
        self.slow = slow_weeks
        self.blocks = self.weeks // slow_weeks + 1
        early = r[r.match_key.isin(r.drop_duplicates("match_key").match_key[:60])]  # before the first prediction
        self.centre = early.assign(l=np.log(early.near_mean)).groupby("scope").l.median()

    def columns(self, r: pd.DataFrame, at: np.ndarray):
        """`at`: the time the level belongs to: kickoff of a training match, price day of a prediction."""
        week = np.clip((at // (7 * DAY)).astype(int) - self.first, 0, self.weeks - 1)
        one = lambda index, size: np.eye(size)[index]
        league = np.searchsorted(self.leagues, r.league)
        slope = (np.log(r.near_mean) - r.scope.map(self.centre)).to_numpy()
        return dict(
            level=one(week, self.weeks), scope=one(np.searchsorted(SCOPES, r.scope), 3), league=one(league, len(self.leagues)),
            league_time=one(league * self.blocks + week // self.slow, len(self.leagues) * self.blocks),
            slope=slope[:, None], price=((r.clean - .5) / .05).to_numpy()[:, None], hours=((np.log1p(r.start - r.observed) - 11.5) / 1.5).to_numpy()[:, None],
            shape=(np.log(r.clean_ladder / r.near_mean) / .02).to_numpy()[:, None], moved=(np.log(r.clean_ladder / r.first_ladder) / .05).to_numpy()[:, None])


GROUPS = ("level", "scope", "league", "league_time", "slope", "price", "hours", "shape", "moved")
START = dict(level=.05, scope=.03, league=.03, league_time=.03, slope=.1, price=.01, hours=.01, shape=.01, moved=.01)


def precision(theta, sizes, groups, blocks):
    """Prior precision of all coefficients and its log determinant. theta: log sd per group, then the logit of the weekly and monthly memory."""
    p = sum(sizes)
    out, logdet, at = np.zeros((p, p)), 0., 0
    memory = dict(level=1 / (1 + np.exp(-theta[len(groups)])), league_time=1 / (1 + np.exp(-theta[len(groups) + 1])))
    for g, size, t in zip(groups, sizes, theta):
        prior = np.exp(-2 * t)
        if g in memory:
            phi, length = memory[g], size if g == "level" else blocks
            d = np.full(length, 1 + phi ** 2)
            d[0] = d[-1] = 1.
            one = (np.diag(d) - phi * (np.eye(length, k=1) + np.eye(length, k=-1))) / (1 - phi ** 2)
            for k in range(size // length):
                out[at + k * length:at + (k + 1) * length, at + k * length:at + (k + 1) * length] = prior * one
            logdet += size * np.log(prior) - (size // length) * (length - 1) * np.log(1 - phi ** 2)
        else:
            out[np.arange(at, at + size), np.arange(at, at + size)] = prior
            logdet += size * np.log(prior)
        at += size
    return out, logdet


def noise_weights(r: pd.DataFrame, nugget=.02) -> list:
    """Inverse covariance of actual/price - 1 within each match. The total is the sum of the teams, so the three rows are not three results."""
    stat = r.stat.iloc[0]
    team, total = bench.spread(stat), bench.spread(stat, "all")
    out = []
    m = r.near_mean.to_numpy()
    scope = np.searchsorted(SCOPES, r.scope)
    for index in r.groupby("match_key", sort=False).indices.values():
        have = {scope[i]: m[i] for i in index}
        h, a = have.get(2, have.get(0, 0) * .55), have.get(1, have.get(0, 0) * .45)
        if not h:
            h = a
        if not a:
            a = h
        cross = (total - team) * (h + a) / 2
        full = np.array([[total * (h + a), team * a + cross, team * h + cross], [team * a + cross, team * a, cross], [team * h + cross, cross, team * h]])
        s = scope[index]
        out.append((index, np.linalg.inv(full[np.ix_(s, s)] / np.outer(m[index], m[index]) + nugget ** 2 * np.eye(len(index)))))
    return out


def dynamic(r: pd.DataFrame, groups=GROUPS, extra=(), plain=(), minimum=60, every=28, verbose=False) -> pd.DataFrame:
    """Daily posterior mean of the price's relative error for one statistic. Prior sizes are refitted every `every` days on the past.

    `extra`: names of columns with other forecasts of the same count. Each enters as log(forecast / price mean) with its own weight.
    `plain`: names of columns that enter as they are. Centre them on something known beforehand.
    """
    r = r.reset_index(drop=True)
    design = Design(r)
    training, target = design.columns(r, r.start.to_numpy()), design.columns(r, r.day.to_numpy())
    for name in extra:
        training[name] = target[name] = np.log(r[name] / r.near_mean).to_numpy()[:, None]
    for name in plain:
        training[name] = target[name] = r[name].to_numpy(float)[:, None]
    groups = [*groups, *extra, *plain]
    X, T = np.column_stack([training[g] for g in groups]), np.column_stack([target[g] for g in groups])
    sizes = [training[g].shape[1] for g in groups]
    y = (r.actual / r.near_mean - 1).to_numpy(float)
    p = X.shape[1]
    XtX, Xty = np.zeros((p, p)), np.zeros(p)
    blocks = sorted(noise_weights(r), key=lambda b: r.start.iloc[b[0][0]])
    start = np.array([r.start.iloc[i[0]] for i, _ in blocks])
    prior0 = np.array([np.log(START.get(g, .1 if g in plain else .3)) for g in groups] + [2., 1.5])
    theta, fitted, used = prior0.copy(), -np.inf, 0
    out, trace = np.full(len(r), np.nan), []

    def objective(t):
        P, logdet = precision(t, sizes, groups, design.blocks)
        A = np.linalg.cholesky(P + XtX)
        b = np.linalg.solve(A, Xty)
        return -(logdet / 2 - np.log(np.diag(A)).sum() + b @ b / 2) + ((t - prior0) ** 2 / 2).sum()

    for day, batch in r.groupby("day").groups.items():
        n = np.searchsorted(start, day - RELEASE)
        for index, W in blocks[used:n]:
            x = X[index]
            XtX += x.T @ W @ x
            Xty += x.T @ (W @ y[index])
        used = max(used, n)
        if used < minimum:
            continue
        if day - fitted >= every * DAY:
            theta, fitted = minimize(objective, theta, method="L-BFGS-B", bounds=[(-7, 0)] * len(groups) + [(-2, 6)] * 2, options=dict(maxiter=40)).x, day
            trace.append((day, theta))
        beta = np.linalg.solve(precision(theta, sizes, groups, design.blocks)[0] + XtX, Xty)
        out[batch] = T[batch] @ beta
    if verbose:
        day, t = trace[-1]
        half = lambda phi, days: days * np.log(.5) / np.log(phi)
        phi = 1 / (1 + np.exp(-t[-2:]))
        print("   sd:", {g: round(float(np.exp(v)), 3) for g, v in zip(groups, t)}, f"halveringstid nivå {half(phi[0], 7):.0f} dagar, liga {half(phi[1], 28):.0f}", flush=True)
        sd = np.sqrt(np.diag(np.linalg.inv(precision(theta, sizes, groups, design.blocks)[0] + XtX)))
        at, text = 0, []
        for g, size in zip(groups, sizes):
            if g not in ("level", "league_time"):
                labels = dict(scope=SCOPES, league=design.leagues).get(g, [g])
                text.append(", ".join(f"{k} {100 * beta[at + i]:+.1f}±{100 * sd[at + i]:.1f}" for i, k in enumerate(labels)))
            at += size
        print("   sista skattningen i procent:", " | ".join(text), flush=True)
    mean = r.near_mean * np.clip(1 + out, .5, 2)
    return r.assign(new_mean=mean, new=np.where(np.isfinite(mean), core.over(r.line, mean.fillna(1), r.spread), np.nan).clip(core.CLIP, 1 - core.CLIP))


def judge(forecasts: pd.DataFrame, control: pd.DataFrame, which="last", stats=STATS) -> pd.DataFrame:
    """Blend count forecasts (match_key, day, stat, h, a) with another control (match_key, stat, scope, new_mean) exactly as the bench does with its own.

    Returns the evaluated bench rows with new_control, new_blend and the weight. new_control is the given control itself, not refitted.
    """
    f = forecasts[["match_key", "day", "stat", "h", "a"]].rename(columns=dict(h="fh", a="fa"))
    base = bench.load(f"rows_{which}").merge(f, on=bench.KEYS, how="left").merge(control[[*KEY, "new_mean"]], on=KEY, how="inner").dropna(subset=["new_mean"])
    base["forecast"] = np.select([base.scope == "home", base.scope == "away"], [base.fh, base.fa], base.fh + base.fa)
    base["forecast"] = base.forecast.fillna(base["mean"])
    parts = []
    for stat in stats:
        r = base[base.stat == stat]
        done = core.walk_forward_counts(r.drop(columns=["control", "blend", "weight", "control_mean", "blend_mean"]).assign(market_mean=r.new_mean), minimum=50, column="forecast")
        done = done.set_index(KEY)[["blend", "blend_mean", "weight", "control"]].rename(columns=dict(blend="new_blend", blend_mean="new_blend_mean", weight="new_weight", control="refit_control"))
        parts.append(r.join(done, on=KEY))
    out = pd.concat(parts)
    out["new_control"] = core.over(out.line, out.new_mean, out.spread).clip(core.CLIP, 1 - core.CLIP)
    return out.dropna(subset=["blend", "new_blend"])
