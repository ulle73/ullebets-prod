"""The shape of the count distribution: spread, the bookmaker's ladder and probabilities with a spread per match. Experiments 186-191."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ullebets_v2.ev_model.research import bench, core

LADDER = ["match_key", "stat", "period", "scope", "observed"]
GRID = np.round(np.arange(1., 2.6001, .05), 3)  # spreads tried for a ladder
CORNERS = core.STATS[0]


def ladders(which="last", period="ALL") -> pd.DataFrame:
    """Every quoted line of the last or first capture before kickoff, one ladder per match, statistic and scope.

    price: probability of over without margin (proportional), for the shot statistics 1/odds with the margin inside.
    """
    p = bench.load_prices()
    p = p[p.ladder_ok & (p.period == period) & (p["observed"] <= p.start - 300) & p.over.gt(1) & (p.line % 1 == .5)]
    p = p[(p.stat != CORNERS) | p.under.gt(1)]
    key = ["match_key", "stat", "scope"]
    pick = p.groupby(key)["observed"].transform("max" if which == "last" else "min")
    p = p[p["observed"] == pick].drop_duplicates([*key, "line"]).copy()
    p["price"] = core.fair_over(p.over.to_numpy(), p.under.to_numpy())
    p["y"] = (p.actual > p.line).astype(float)
    p["day"] = p["observed"] // core.DAY * core.DAY
    return p.sort_values([*key, "line"], ignore_index=True)


def quick_mean(line, probability, spread) -> np.ndarray:
    """core.implied_mean by table lookup: fast enough for whole ladders and many spreads."""
    line, probability, spread = (np.asarray(v, float) for v in np.broadcast_arrays(line, probability, spread))
    out, grid = np.empty(line.shape), np.exp(np.linspace(np.log(.05), np.log(90), 1500))
    code = pd.MultiIndex.from_arrays([line.ravel(), spread.ravel()]).factorize()
    flat, target = out.ravel(), probability.ravel()
    for i, (l, s) in enumerate(code[1]):
        where = code[0] == i
        flat[where] = np.interp(target[where], core.over(l, grid, s), grid)
    return flat.reshape(line.shape)


def ladder_spread(rows: pd.DataFrame, price="price", grid=GRID) -> pd.DataFrame:
    """Per ladder: the spread that makes every line point at the same mean, and that mean. Needs three lines or more."""
    key = ["match_key", "stat", "scope"]
    code, names = rows.groupby(key, sort=False).ngroup().to_numpy(), rows.drop_duplicates(key)[key]
    q = rows[price].to_numpy(float)
    line, n = rows.line.to_numpy(float), len(names)
    best = pd.DataFrame(dict(error=np.full(n, np.inf), spread=np.nan, mean=np.nan))
    lines = np.bincount(code, minlength=n)
    for s in grid:
        m = quick_mean(line, q, s)
        # A step in the mean moves the probability by the slope; errors are counted in probability.
        slope = (core.over(line, m * 1.01, s) - core.over(line, m, s)) / (.01 * m)
        w = slope ** 2 + 1e-12
        centre = np.bincount(code, w * m, n) / np.bincount(code, w, n)
        error = np.bincount(code, (core.over(line, centre[code], s) - q) ** 2, n) / lines
        better = error < best.error.to_numpy()
        best.loc[better, ["error", "spread", "mean"]] = np.column_stack([error, np.full(n, s), centre])[better]
    return names.reset_index(drop=True).assign(lines=lines, ladder_spread=best.spread, ladder_mean=best["mean"], rmse=np.sqrt(best.error)).query("lines >= 3")


# --- Spread per match -------------------------------------------------------------------------------------------------

def best_means() -> pd.DataFrame:
    """137, the best count forecast when this track started."""
    return pd.read_parquet(bench.DATA / "forecasts/137_goal_odds.parquet")


def matches(stat: str, forecasts: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per (match, day): forecast means h and a, results yh and ya, and what the spread may depend on."""
    f = best_means() if forecasts is None else forecasts
    b, g = bench.load("baseline"), bench.load("goals_jobs")
    x = f[f.stat == stat].merge(bench.load("jobs"), on=["match_key", "day"]).merge(
        b[b.stat == stat][["match_key", "day", "games", "h", "a", "h_league", "a_league"]].rename(columns=dict(h="h135", a="a135")), on=["match_key", "day"]).merge(
        g[["match_key", "day", "gh", "ga"]], on=["match_key", "day"], how="left")
    table = bench.load("matches").set_index("match_key")
    x["yh"], x["ya"] = (x.match_key.map(table[f"{side}_{stat}_ALL"]).astype(float) for side in "ha")
    x["goals"], x["edge"], x["priced"] = np.log((x.gh + x.ga) / 2.7).fillna(0.), (x.gh - x.ga).abs().sub(.9).fillna(0.), x.gh.notna().astype(float)
    x["few"] = 1 / x.games.clip(lower=3)
    return x.sort_values(["day", "match_key"], ignore_index=True)


def long(x: pd.DataFrame, scope: str) -> pd.DataFrame:
    """Rows to learn from: two per match for scope "team", one for "all"."""
    if scope == "all":
        return x.assign(side="all", mean=x.h + x.a, y=x.yh + x.ya, away=0., lm=np.log((x.h + x.a) / (x.h + x.a).mean()), gap=(np.log(x.h / x.a)).abs())
    parts = []
    for side, other, away in (("h", "a", 0.), ("a", "h", 1.)):
        lead = np.where(side == "h", 1, -1) * (x.gh - x.ga)
        parts.append(x.assign(side=side, mean=x[side], y=x["y" + side], away=away, lm=np.log(x[side] / x[side].mean()), gap=np.log(x[side] / x[other]), lead=lead.fillna(0.)))
    return pd.concat(parts, ignore_index=True)


def fit_spread_regression(X, y, mean, ridge) -> np.ndarray:
    """Negative binomial with variance (1 + exp(X beta)) times the mean. Maximum likelihood, ridge per column."""
    from scipy.special import digamma

    def loss(beta):
        extra = np.exp(np.clip(X @ beta, -9, 2))
        phi, size = 1 + extra, mean / extra
        value = core.log_loss(y, mean, phi).sum() + ridge @ beta ** 2 / 2
        d_phi = size / extra * (digamma(y + size) - digamma(size) - np.log(phi)) + size / phi - y / (phi * extra)
        return float(value), X.T @ (d_phi * extra) + ridge * beta

    start = np.zeros(X.shape[1])
    start[0] = -1.
    return core.optimize(loss, start)


def prequential_spread(rows: pd.DataFrame, columns: list[str], ridge=10., step=7, minimum=300, level=True) -> pd.Series:
    """Spread per row, refitted every `step` days on kickoff rows in the seven leagues with a result known before the block."""
    train = rows[rows.kickoff & rows.named & (rows.games >= 5) & rows.y.notna()].sort_values("start")
    start, out = train.start.to_numpy(), pd.Series(np.nan, rows.index)
    X, y, mean = np.column_stack([np.ones(len(train)), train[columns].to_numpy(float)]), train.y.to_numpy(float), train["mean"].to_numpy(float)
    for block, batch in rows.groupby(rows.day // (step * core.DAY)):
        n = np.searchsorted(start, block * step * core.DAY - core.RELEASE)
        if n < minimum:
            continue
        m = mean[:n] * (y[:n].sum() / mean[:n].sum() if level else 1.)
        centre, scale = X[:n].mean(0), X[:n].std(0) + 1e-9
        centre[0], scale[0] = 0., 1.
        beta = fit_spread_regression((X[:n] - centre) / scale, y[:n], m, np.r_[0., np.full(len(columns), float(ridge))])
        z = (np.column_stack([np.ones(len(batch)), batch[columns].to_numpy(float)]) - centre) / scale
        out[batch.index] = 1 + np.exp(np.clip(z @ beta, -9, 2))
    out.attrs["beta"] = dict(zip(["constant", *columns], beta.round(3)))
    return out


def spread_report(rows: pd.DataFrame, spreads: dict, stat: str, scope: str, window="dev", quiet=False) -> dict:
    """Count log loss per match with your own spreads against the fixed one in use. rows from `long`; one Series per name."""
    low, high = bench.DEV if window == "dev" else bench.TEST
    use = rows.kickoff & rows.named & (rows.games >= 5) & rows.y.notna() & (rows.start >= low) & (rows.start < high)
    r, out = rows[use], {}
    fixed = pd.Series(core.log_loss(r.y, r["mean"], bench.spread(stat, scope)), r.index)
    for name, s in spreads.items():
        d = (pd.Series(core.log_loss(r.y, r["mean"], s[use].fillna(bench.spread(stat, scope))), r.index) - fixed).groupby(r.match_key).mean()
        out[name] = bench.compare(d)
        late = r.groupby("match_key").start.first() >= bench.SHIFT
        out[name]["mean_spread"] = float(s[use].mean())
        if window != "dev":
            out[name]["before_july"], out[name]["since_july"] = float(d[~late].mean()), float(d[late].mean())
        if not quiet:
            c = out[name]
            print(f"  {bench.SHORT[stat]} {'totalt' if scope == 'all' else 'lag'} {name}: {c['diff']:+.5f} [{c['low']:+.5f}, {c['high']:+.5f}] z={c['z']:+.2f} n={c['n']} spridning {c['mean_spread']:.3f}"
                  + (f" | före juli {c['before_july']:+.5f}, efter {c['since_july']:+.5f}" if window != "dev" else ""), flush=True)
    return out


# --- Other distributions, all as tables over 0..TOP --------------------------------------------------------------------

TOP = 80
COUNT = np.arange(TOP + 1.)


def _normal(logp):
    p = np.exp(logp - logp.max(1, keepdims=True))
    return p / p.sum(1, keepdims=True)


def _fix_mean(make, mean, rounds=6):
    """Adjust the location parameter (one column) until the table has the wanted mean."""
    location = mean.copy()
    for _ in range(rounds):
        location = location * mean / np.maximum((make(location) @ COUNT)[:, None], 1e-9)
    return make(location)


def table(family: str, mean, spread) -> np.ndarray:
    """P(count = 0..TOP) per row for the wanted mean. `spread` is variance over mean (approximate for cmp and dp)."""
    from scipy.special import gammaln, xlogy
    m, phi = np.asarray(mean, float)[:, None], np.broadcast_to(np.asarray(spread, float), np.shape(mean))[:, None]
    y = COUNT[None, :]
    if family == "nb":
        phi = np.maximum(phi, 1 + 1e-6)
        r = m / (phi - 1)
        return _normal(gammaln(y + r) - gammaln(r) - gammaln(y + 1) - r * np.log(phi) + y * np.log1p(-1 / phi))
    if family == "gp":  # generalised Poisson, variance over mean = 1 / (1 - c) ** 2, also below one
        c = 1 - 1 / np.sqrt(phi)
        t = m * (1 - c)
        inside = np.maximum(t + c * y, 1e-12)
        return _normal(np.where(t + c * y > 0, np.log(t) + xlogy(y - 1, inside) - inside - gammaln(y + 1), -700.))
    if family == "cmp":
        nu = 1 / phi
        return _fix_mean(lambda a: _normal(nu * (y * np.log(a) - gammaln(y + 1))), m[:, 0][:, None])
    if family == "dp":
        base = xlogy(y, y) - y - gammaln(y + 1)
        return _fix_mean(lambda a: _normal(base - (xlogy(y, np.maximum(y, 1e-9) / a) - (y - a)) / phi), m[:, 0][:, None])
    if family == "mix":  # two match states with equal chance, Poisson inside each
        d = np.sqrt(np.maximum(phi - 1, 0) / m)
        parts = [_normal(y * np.log(m * k) - m * k - gammaln(y + 1)) for k in (np.maximum(1 - d, .02), np.minimum(1 + d, 1.98))]
        return (parts[0] + parts[1]) / 2
    if family == "normal":  # rounded normal
        from scipy.stats import norm
        sd = np.sqrt(np.maximum(phi * m - 1 / 12, .05))
        p = norm.cdf((y + .5 - m) / sd) - norm.cdf((y - .5 - m) / sd)
        p[:, 0] = norm.cdf((.5 - m[:, 0]) / sd[:, 0])
        return p / p.sum(1, keepdims=True)
    raise ValueError(family)


def table_loss(p, y):
    return -np.log(np.maximum(p[np.arange(len(y)), np.asarray(y, int)], 1e-12))


def ladder_loss(p, y, reference=None, low=.08, high=.92):
    """Mean log loss of over/under on every half line where the reference puts over between low and high."""
    above = 1 - np.cumsum(p, 1)[:, :-1]
    keep = above if reference is None else 1 - np.cumsum(reference, 1)[:, :-1]
    use = (keep > low) & (keep < high)
    won = np.asarray(y, float)[:, None] > COUNT[None, :-1] + .5
    q = np.clip(above, core.CLIP, 1 - core.CLIP)
    return (np.where(won, -np.log(q), -np.log1p(-q)) * use).sum(1) / use.sum(1)


# --- Probabilities on every quoted line --------------------------------------------------------------------------------

LADDER_SPREAD = {("cornerKicks", "all"): 1.5, ("cornerKicks", "home"): 1.85, ("cornerKicks", "away"): 1.8}  # inside Unibet's prices, 186
_PHI = np.round(np.arange(1., 2.41, .02), 2)


def own_mean(rows: pd.DataFrame, forecasts: pd.DataFrame, name="model") -> pd.DataFrame:
    """Adds the forecast mean of the scope for rows with match_key, day, stat and scope."""
    r = rows.merge(forecasts[["match_key", "day", "stat", "h", "a"]].rename(columns=dict(h="_h", a="_a")), on=["match_key", "day", "stat"], how="left")
    r[name] = np.select([r.scope == "home", r.scope == "away"], [r["_h"], r["_a"]], r["_h"] + r["_a"])
    return r.drop(columns=["_h", "_a"])


def price_means(stat: str, which="last", forecasts=None, ladder_shape=False) -> pd.DataFrame:
    """Walk-forward control mean (price, level corrected) and blend mean (price and forecast) per match and scope, as in 135."""
    r = own_mean(bench.load(f"rows_{which}").query("stat == @stat"), best_means() if forecasts is None else forecasts)
    r["model"] = r.model.fillna(r["mean"])
    if ladder_shape:
        inside = np.array([LADDER_SPREAD.get((stat, s), bench.spread(stat, s)) for s in r.scope])
        r["market_mean"] = quick_mean(r.line, r.price, inside)
    done = core.walk_forward_counts(r.drop(columns=["control", "blend", "weight", "control_mean", "blend_mean"]), column="model")
    return done[["match_key", "stat", "scope", "day", "start", "source", "actual", "market_mean", "model", "control_mean", "blend_mean", "weight"]]


def past_spread(means: pd.DataFrame, column="blend_mean") -> pd.Series:
    """Spread per row by maximum likelihood on all earlier matches: forecasts before the priced period plus earlier priced rows. One for teams, one for totals."""
    stat, out = means.stat.iloc[0], pd.Series(np.nan, means.index)
    x = matches(stat)
    x = x[x.kickoff & x.named & (x.games >= 5) & (x.start < bench.TEST[0])]
    for total in (False, True):
        r = means[(means.scope == "all") == total]
        old = long(x, "all" if total else "team").dropna(subset=["y"])
        level = old.y.sum() / old["mean"].sum()
        before = core.log_loss(old.y.to_numpy()[:, None], old["mean"].to_numpy()[:, None] * level, _PHI[None, :]).sum(0)
        r = r.sort_values("start")
        running = np.cumsum(np.vstack([before, core.log_loss(r.actual.to_numpy(float)[:, None], r[column].to_numpy()[:, None], _PHI[None, :])]), 0)
        known = np.searchsorted(r.start.to_numpy(), r.day.to_numpy() - core.RELEASE)
        out[r.index] = _PHI[running[known].argmin(1)]
    return out


def straighten(rows: pd.DataFrame, minimum=100) -> pd.Series:
    """The price ladder with a learned level and slope: logit p = a + b logit price per scope, refitted weekly on earlier matches."""
    from scipy.special import expit, logit
    out, z = pd.Series(np.nan, rows.index), logit(rows.price.clip(.001, .999)).to_numpy()
    week = rows.day // (7 * core.DAY)
    for scope, part_rows in rows.groupby("scope"):
        for block, batch in part_rows.groupby(week):
            train = part_rows[(part_rows.start + core.RELEASE < block * 7 * core.DAY)]
            if train.match_key.nunique() < minimum:
                continue
            i, j = rows.index.get_indexer(train.index), rows.index.get_indexer(batch.index)
            w, x, y = 1 / train.groupby("match_key").line.transform("size").to_numpy(), z[i], train.y.to_numpy()

            def loss(b):
                eta = b[0] + (1 + b[1]) * x
                p = expit(eta)
                return float(w @ (np.logaddexp(0, eta) - y * eta) + b @ b), np.array([w @ (p - y), w @ ((p - y) * x)]) + 2 * b

            b = core.optimize(loss, np.zeros(2))
            out[batch.index] = expit(b[0] + (1 + b[1]) * z[j])
    return out


def every_line(stat: str, which="last", forecasts=None) -> pd.DataFrame:
    """All quoted lines with the price and the probabilities compared in 190. Only matches 135 is judged on."""
    lines = ladders(which)
    lines = lines[lines.stat == stat].reset_index(drop=True)
    lines["straight"] = straighten(lines)
    key = ["match_key", "stat", "scope"]
    m = price_means(stat, which, forecasts)
    m["phi"] = past_spread(m)
    if stat == CORNERS:
        n = price_means(stat, which, forecasts, ladder_shape=True)
        n["phi_l"] = past_spread(n)
        m = m.merge(n[[*key, "blend_mean", "phi_l"]].rename(columns=dict(blend_mean="blend_mean_l")), on=key)
    r = lines.merge(m.drop(columns=["day", "start", "source", "actual"]), on=key).dropna(subset=["straight"])
    fixed = np.where(r.scope == "all", bench.spread(stat, "all"), bench.spread(stat))
    r["p_control"], r["p_fixed"], r["p_own"] = core.over(r.line, r.control_mean, fixed), core.over(r.line, r.blend_mean, fixed), core.over(r.line, r.blend_mean, r.phi)
    r["p_137"] = core.over(r.line, r.model, fixed)
    if stat == CORNERS:
        r["p_ladder"] = core.over(r.line, r.blend_mean_l, r.phi_l)
    return r


def compare_lines(r: pd.DataFrame, column: str, against: str, where=None) -> dict:
    """Difference in log loss per match over all lines (or the lines in `where`)."""
    use = r[(r.price > .05) & (r.price < .95) & (True if where is None else where)]
    d = pd.Series(core.binary_loss(use.y, use[column]) - core.binary_loss(use.y, use[against]), use.index).groupby(use.match_key).mean()
    return bench.compare(d, 1000)


# --- The margin is a fixed add-on: 1 / odds = probability + add-on (191) -------------------------------------------------

UNIBET_SPREAD = {("shotsOnGoal", "all"): 1.03, ("shotsOnGoal", "team"): 1.12, ("totalShots", "all"): 1.05, ("totalShots", "team"): 1.25}  # read from the ladders, no results
START_ADD = {"shotsOnGoal": .06, "totalShots": .12}
_ADD = np.round(np.arange(.02, .2001, .01), 2)


def add_ons(which="last", window=60, minimum=30) -> pd.DataFrame:
    """Unibet's add-on per day for the over-only statistics, from the ladders seen the last `window` days before it. Uses no results."""
    rows, out = ladders(which), []
    for stat, begin in START_ADD.items():
        x = rows[rows.stat == stat]
        x = x[x.groupby(["match_key", "scope"]).line.transform("size") >= 4]
        parts = []
        for total in (True, False):
            r = x[(x.scope == "all") == total]
            s, line, raw = UNIBET_SPREAD[stat, "all" if total else "team"], r.line.to_numpy(float), 1 / r.over.to_numpy(float)
            code = r.groupby(["match_key", "scope"], sort=False).ngroup().to_numpy()
            n = code.max() + 1
            error = np.empty((n, len(_ADD)))
            for j, c in enumerate(_ADD):
                q = np.clip(raw - c, .005, .995)
                m = quick_mean(line, q, s)
                slope = (core.over(line, m * 1.01, s) - core.over(line, m, s)) / (.01 * m)
                w = slope ** 2 + 1e-12
                centre = np.bincount(code, w * m, n) / np.bincount(code, w, n)
                error[:, j] = np.bincount(code, (core.over(line, centre[code], s) - q) ** 2, n) / np.bincount(code, minlength=n)
            parts.append(pd.DataFrame(error, columns=_ADD).assign(day=r.drop_duplicates(["match_key", "scope"]).day.to_numpy()))
        e = pd.concat(parts).sort_values("day")
        seen, total = e.day.to_numpy(), np.vstack([np.zeros(len(_ADD)), np.cumsum(e[_ADD].to_numpy(), 0)])
        for day in np.sort(rows.day.unique()):
            i, j = np.searchsorted(seen, day - window * core.DAY), np.searchsorted(seen, day)
            out.append(dict(stat=stat, day=day, add=float(_ADD[(total[j] - total[i]).argmin()]) if j - i >= minimum else begin, ladders=j - i))
    return pd.DataFrame(out)


def fair(rows: pd.DataFrame, adds: pd.DataFrame) -> np.ndarray:
    """Unibet's probability of over without the margin. rows: stat, day, over, under."""
    add = rows[["stat", "day"]].merge(adds, on=["stat", "day"], how="left")["add"].to_numpy(float)
    raw = 1 / rows.over.to_numpy(float)
    two = (raw + 1 / rows.under.to_numpy(float) - 1) / 2
    return np.clip(raw - np.where(np.isnan(two), add, two), .01, .99)


def follow_level(r: pd.DataFrame, column: str, half_life=60, prior=50) -> pd.Series:
    """Recent results over forecasts for the priced matches of the statistic, pulled towards one."""
    out = r[column].copy()
    for day, batch in r.groupby("day"):
        t = r[(r.start + core.RELEASE < day) & (r.day < day)]
        if len(t):
            w = np.exp2((t.start - day) / (half_life * core.DAY)).to_numpy()
            inert = prior * 3 * t[column].mean()
            out[batch.index] = batch[column] * (w @ t.actual.to_numpy(float) + inert) / (w @ t[column].to_numpy() + inert)
    return out


def fair_means(stat: str, which="last", forecasts=None, minimum=100) -> pd.DataFrame:
    """Per 135 row: Unibet's count without margin (`fair`), with the recent level (`fair_level`) and mixed with a forecast (`mean_new`). Only the weight is learned."""
    f = best_means() if forecasts is None else forecasts
    r = own_mean(bench.load(f"rows_{which}").query("stat == @stat"), f).reset_index(drop=True)
    r["model"] = r.model.fillna(r["mean"])
    r["fair_price"] = fair(r, add_ons(which))
    r["fair"] = core.implied_mean(r.line, r.fair_price, r.spread)
    r["fair_level"] = follow_level(r, "fair")
    r["mean_new"], r["weight_new"] = np.nan, np.nan
    gap = np.log(r.model / r.fair_level)
    for day, batch in r.groupby("day"):
        t = r[(r.start + core.RELEASE < day) & (r.day < day)]
        if t.match_key.nunique() < minimum:
            continue
        share, x, m, y = (1 / (t.groupby("match_key").line.transform("size") * t.spread)).to_numpy(), gap[t.index].to_numpy(), t.fair_level.to_numpy(), t.actual.to_numpy(float)

        def loss(b):
            rate = m * np.exp(b[0] * x)
            return float(share @ (rate - y * b[0] * x) + b[0] ** 2 / 2), np.array([share @ ((rate - y) * x) + b[0]])

        w = core.optimize(loss, np.zeros(1), [(0, None)])[0]
        r.loc[batch.index, "mean_new"], r.loc[batch.index, "weight_new"] = batch.fair_level * np.exp(w * gap[batch.index]), w
    r["p_new"] = core.over(r.line, r.mean_new, r.spread)
    return r
