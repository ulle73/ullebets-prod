"""134. `--choose` picks settings before prices exist. `--test` uses them unchanged.

135. `--follow` adds the current level and learns the price correction from counts.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from scipy.special import logit
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from ullebets_v2.ev_model import count_model as cm
from ullebets_v2.ev_model.team_strength import DAY, STATS

SOURCE = ROOT / "data/v2/training"
FOLDER = ROOT / "data/v2/count_model"
FIRST, SPLIT, PRICES = (datetime(*d, tzinfo=UTC).timestamp() for d in ((2024, 12, 2), (2025, 6, 1), (2025, 11, 28)))
GRID = [(h, r) for h in (90, 180, 365, 730) for r in (4, 8, 16, 32)]
NAMED = ("a-league-men", "brasileirao-serie-a", "bundesliga", "la-liga", "ligue-1", "premier-league", "serie-a")


def load_counts():
    report = json.loads((SOURCE / "report.json").read_text(encoding="utf-8"))
    for name in ("counts", "prices"):
        if sha256((SOURCE / f"{name}.parquet").read_bytes()).hexdigest() != report["files"][name]["sha256"]:
            raise ValueError("Training archive does not match its report")
    counts = pd.read_parquet(SOURCE / "counts.parquet")
    return cm.add_league(counts[counts.period == "ALL"]).sort_values(["start", "match_key"], ignore_index=True)


def task(job):
    counts, fixtures, step, half_life, games = job
    with threadpool_limits(limits=1):
        return cm.replay(counts, fixtures, step, half_life, games)


def team_loss(rows, h, a):
    y, mean = np.r_[rows.h, rows.a], np.r_[h, a]
    return cm.log_loss(y, mean, cm.fit_spread(y, mean))


def own_beta(stat):
    return np.r_[0., np.eye(len(STATS))[STATS.index(stat)]]


def learn_blend(rows, forecasts, stat, keep):
    f = {s: forecasts[s][keep] for s in STATS}
    return cm.fit_blend(np.r_[rows.h[keep], rows.a[keep]].astype(float), np.r_[f[stat].h_base, f[stat].a_base],
                        np.vstack([cm.deviations(f, "h"), cm.deviations(f, "a")]), STATS.index(stat))


def choose(pool):
    counts = load_counts()
    counts = counts[counts.start < PRICES].reset_index(drop=True)
    data = {s: counts[counts.stat == s].reset_index(drop=True) for s in STATS}
    rows = {s: d[(d.start >= FIRST) & d.league.isin(NAMED)] for s, d in data.items()}
    jobs = [(s, g) for s in STATS for g in GRID]
    runs = dict(zip(jobs, pool.map(task, [(data[s], rows[s], 7, *g) for s, g in jobs])))
    ready = runs[jobs[0]].games.to_numpy() >= 5
    chosen, best = {}, {}
    for s in STATS:
        r = rows[s][ready]
        losses = {g: float(team_loss(r, *cm.blend_means({t: runs[t, g][ready] for t in STATS}, s, own_beta(s))).mean()) for g in GRID}
        g = min(losses, key=losses.get)
        best[s] = runs[s, g][ready].reset_index(drop=True)
        f = best[s]
        chosen[s] = dict(half_life=g[0], games=g[1], loss=losses[g], league_loss=float(team_loss(r, np.exp(f.h_base), np.exp(f.a_base)).mean()),
                         grid={f"{h}/{q}": round(v, 5) for (h, q), v in losses.items()})
    for s in STATS:
        r = rows[s][ready].reset_index(drop=True)
        early = (r.start < SPLIT).to_numpy()
        late = {t: best[t][~early] for t in STATS}
        beta = learn_blend(r, best, s, early)
        own, mixed = (team_loss(r[~early], *cm.blend_means(late, s, b)).mean() for b in (own_beta(s), beta))
        beta = learn_blend(r, best, s, np.ones(len(r), bool)) if mixed < own else own_beta(s)
        h, a = cm.blend_means(best, s, beta)
        chosen[s].update(matches=len(r), later_matches=int((~early).sum()), later_own=float(own), later_mixed=float(mixed),
                         blend_kept=bool(mixed < own), beta=beta.tolist(),
                         team_spread=cm.fit_spread(np.r_[r.h, r.a], np.r_[h, a]), total_spread=cm.fit_spread((r.h + r.a).to_numpy(), h + a))
    return chosen


def load_prices(first=False):
    """One near-even half line per match, statistic and scope from one capture."""
    return cm.near_even(pd.read_parquet(SOURCE / "prices.parquet"), first)


def price_forecasts(pool, counts, prices, settings):
    """Daily refits. The forecast uses results released before the UTC day of the price."""
    teams = counts.drop_duplicates("match_key").set_index("match_key")[["league", "home", "away"]]
    keys = prices.assign(day=prices.observed // DAY * DAY)[["match_key", "day"]].drop_duplicates()
    fixtures = keys.join(teams, on="match_key").assign(start=keys.day).sort_values(["day", "match_key"], ignore_index=True)
    parts = [fixtures[fixtures.day.isin(d)] for d in np.array_split(fixtures.day.unique(), 10)]
    out = {}
    for s in STATS:
        data = counts[counts.stat == s].reset_index(drop=True)
        jobs = [(data, part, 1, settings[s]["half_life"], settings[s]["games"]) for part in parts]
        out[s] = pd.concat(pool.map(task, jobs))
    result = []
    for s in STATS:
        h, a = cm.blend_means(out, s, np.array(settings[s]["beta"]))
        f = out[s]
        result.append(fixtures[["match_key", "day"]].assign(stat=s, mh=h, ma=a, lh=np.exp(f.h_base), la=np.exp(f.a_base),
                                                            games=f.games, latest=f.latest))
    return pd.concat(result, ignore_index=True)


def attach(prices, forecasts, settings):
    rows = prices.assign(day=prices.observed // DAY * DAY).merge(forecasts, on=["match_key", "stat", "day"], validate="many_to_one")
    if not (rows.latest + cm.RELEASE < rows.day).all() or len(rows) != len(prices):
        raise ValueError("Late or missing forecast")
    rows["mean"], rows["league_mean"] = cm.by_scope(rows, rows.mh, rows.ma), cm.by_scope(rows, rows.lh, rows.la)
    rows["spread"] = [settings[s]["total_spread" if scope == "all" else "team_spread"] for s, scope in zip(rows.stat, rows.scope)]
    rows["model"] = np.nan
    for spread, part in rows.groupby("spread"):
        rows.loc[part.index, "model"] = cm.over(part.line.to_numpy(), part["mean"].to_numpy(), spread).clip(cm.CLIP, 1 - cm.CLIP)
        rows.loc[part.index, "market_mean"] = cm.implied_mean(part.line.to_numpy(), part.price.to_numpy(), spread)
    rows["y"] = (rows.actual > rows.line).astype(float)
    return rows[rows.games >= 5].reset_index(drop=True)


def interval(difference, level=.95):
    draws = np.random.default_rng(134).choice(np.asarray(difference), size=(10000, len(difference))).mean(axis=1)
    return [float(x) for x in np.quantile(draws, [(1 - level) / 2, (1 + level) / 2])]


def binary_loss(y, p):
    return -(y * np.log(p) + (1 - y) * np.log1p(-p))


def choices(rows):
    """Best positive expected value per match. Shots can only be backed over."""
    sides = [rows.assign(side="over", win=rows.y, odds=rows.over, ev=rows.blend * rows.over - 1),
             rows.assign(side="under", win=1 - rows.y, odds=rows.under, ev=(1 - rows.blend) * rows.under - 1)]
    both = pd.concat(sides).dropna(subset=["odds"])
    return both[both.ev > 0].sort_values(["ev", "scope"], ascending=[False, True]).drop_duplicates("match_key")


def returns(picked):
    profit = picked.win * picked.odds - 1
    return dict(choices=len(picked), wins=int(picked.win.sum()), expected=float(picked.ev.mean()) if len(picked) else None,
                roi=float(profit.mean()) if len(picked) else None, roi_95=interval(profit) if len(picked) > 1 else None)


def test(pool):
    settings_file = FOLDER / "settings.json"
    settings = json.loads(settings_file.read_text(encoding="utf-8"))
    counts = load_counts()
    result = dict(settings_sha256=sha256(settings_file.read_bytes()).hexdigest())
    last, first = load_prices(), load_prices(first=True)
    if last.start.min() < PRICES:
        raise ValueError("Prices overlap the period used for settings")
    forecasts = price_forecasts(pool, counts, pd.concat([last, first]), settings)
    rows, early = attach(last, forecasts, settings), attach(first, forecasts, settings)
    saved, closing = [], pd.read_parquet(SOURCE / "prices.parquet")
    closing = closing[(closing.period == "ALL") & closing.ladder_ok & closing.last_price]
    closing = closing[["match_key", "stat", "scope", "line", "observed", "over", "under"]].drop_duplicates(["match_key", "stat", "scope", "line"])
    for s in STATS:
        r = rows[rows.stat == s]
        games = r.drop_duplicates("match_key").merge(counts.loc[counts.stat == s, ["match_key", "h", "a"]], on="match_key")
        spread = settings[s]["team_spread"]
        y = np.r_[games.h, games.a]
        ours, league = (cm.log_loss(y, np.r_[games[x], games[z]], spread).reshape(2, -1).mean(axis=0) for x, z in (("mh", "ma"), ("lh", "la")))
        gain = r["mean"] - r.market_mean
        error = r.actual - r.market_mean
        scale = np.sqrt(r.market_mean)
        keep = r.match_key.to_numpy()
        slope = lambda d: float(np.polyfit(d.gain, d.error, 1)[0])
        frame = pd.DataFrame(dict(gain=gain / scale, error=error / scale, match=keep))
        blocks = [g for _, g in frame.groupby("match")]
        rng = np.random.default_rng(134)
        boot = [slope(pd.concat([blocks[i] for i in rng.integers(len(blocks), size=len(blocks))])) for _ in range(300)]
        w = cm.walk_forward(r)
        loss = pd.DataFrame({k: binary_loss(w.y, w[k]) for k in ("price", "control", "model", "blend")}).groupby(w.match_key).mean()
        brier = {k: float(((w[k] - w.y) ** 2).groupby(w.match_key).mean().mean()) for k in loss}
        against = {k: interval(loss.blend - loss[k], 1 - .05 / 3) for k in ("price", "control")}
        mean = loss.mean()
        group = pd.qcut(r.model, 10, labels=False)
        e = cm.walk_forward(early[early.stat == s])
        picked = choices(e).merge(closing, on=["match_key", "stat", "scope", "line"], how="left", suffixes=("", "_close"))
        picked = picked[picked.observed_close > picked.observed]
        base = e.merge(closing, on=["match_key", "stat", "scope", "line"], suffixes=("", "_close"))
        base = base[base.observed_close > base.observed]
        change = picked.odds / np.where(picked.side == "over", picked.over_close, picked.under_close) - 1
        result[s] = dict(
            count_forecast=dict(matches=len(games), model=float(ours.mean()), league=float(league.mean()), difference_95=interval(ours - league)),
            calibration=[[round(float(v), 3) for v in x] for x in r.groupby(group)[["model", "y"]].mean().to_numpy()],
            count_error=dict(rows=len(r), **{k: float(np.sqrt((((r.actual - r[c]) / scale) ** 2).mean())) for k, c in
                             (("market", "market_mean"), ("model", "mean"), ("league", "league_mean"))},
                             market_bias=float((error / scale).mean()), slope=slope(frame), slope_95=[float(q) for q in np.quantile(boot, [.025, .975])]),
            price_test=dict(rows=len(w), matches=len(loss), log_loss=mean.to_dict(), brier=brier, blend_minus=against, final_weight=float(w.weight.iloc[-1]),
                            passed=bool(mean.blend < min(mean.price, mean.control) and against["control"][1] < 0)),
            returns=returns(choices(w)),
            blind_over=float((w.y * w.over - 1).groupby(w.match_key).mean().mean()),
            early_choices=dict(**returns(choices(e)), closing_pairs=len(change), clv=float(change.mean()) if len(change) else None,
                               clv_95=interval(change) if len(change) > 1 else None, all_over_clv=float((base.over / base.over_close - 1).mean()), all_pairs=len(base)))
        saved.append(w)
    pd.concat(saved).to_parquet(FOLDER / "predictions.parquet", index=False)
    return result


def weekly_levels(pool, counts, settings):
    """135. Actual and forecast totals per match since September 2025, for model and league mean."""
    start = datetime(2025, 9, 1, tzinfo=UTC).timestamp()
    data = {s: counts[counts.stat == s].reset_index(drop=True) for s in STATS}
    rows = {s: d[(d.start >= start) & d.league.isin(NAMED)] for s, d in data.items()}
    jobs = [(data[s], part, 7, settings[s]["half_life"], settings[s]["games"]) for s in STATS
            for part in np.array_split(rows[s], np.flatnonzero(np.diff(rows[s].start // (7 * DAY)))[9::10] + 1)]
    done = list(pool.map(task, jobs))
    out = {s: pd.concat([f for f, j in zip(done, jobs) if j[0] is data[s]]).loc[rows[s].index] for s in STATS}
    result = {}
    for s in STATS:
        h, a = cm.blend_means(out, s, np.array(settings[s]["beta"]))
        base = rows[s].assign(actual=rows[s].h + rows[s].a)[["start", "actual"]]
        result[s] = dict(model=base.assign(forecast=h + a), league=base.assign(forecast=np.exp(out[s].h_base) + np.exp(out[s].a_base)))
    return result


def corrected(forecasts, levels):
    out = forecasts.copy()
    for (day, s), part in out.groupby(["day", "stat"]):
        for columns, name in ((["mh", "ma"], "model"), (["lh", "la"], "league")):
            factor = cm.level(levels[s][name], day)
            out.loc[part.index, columns] = part[columns] * factor
            out.loc[part.index, name + "_level"] = factor
    return out


def follow(pool):
    settings_file = FOLDER / "settings.json"
    settings = json.loads(settings_file.read_text(encoding="utf-8"))
    counts = load_counts()
    last, first = load_prices(), load_prices(first=True)
    old = price_forecasts(pool, counts, pd.concat([last, first]), settings)
    new = corrected(old, weekly_levels(pool, counts, settings))
    before, rows, early = attach(last, old, settings), attach(last, new, settings), attach(first, new, settings)
    prices = pd.read_parquet(SOURCE / "prices.parquet")
    close = prices[(prices.period == "ALL") & prices.ladder_ok & prices.last_price]
    close = close[["match_key", "stat", "scope", "line", "observed", "over", "under"]].drop_duplicates(["match_key", "stat", "scope", "line"])
    result, saved = dict(settings_sha256=sha256(settings_file.read_bytes()).hexdigest()), []
    for s in STATS:
        r = rows[rows.stat == s]
        actual = counts.loc[counts.stat == s, ["match_key", "h", "a"]]
        spread = settings[s]["team_spread"]
        losses = {}
        for name, frame, x, z in (("model", r, "mh", "ma"), ("before", before[before.stat == s], "mh", "ma"), ("league", r, "lh", "la")):
            g = frame.drop_duplicates("match_key").merge(actual, on="match_key").sort_values("match_key")
            losses[name] = cm.log_loss(np.r_[g.h, g.a], np.r_[g[x], g[z]], spread).reshape(2, -1).mean(axis=0)
        w = cm.walk_forward_counts(r)
        loss = pd.DataFrame({k: binary_loss(w.y, w[k]) for k in ("price", "control", "model", "blend")}).groupby(w.match_key).mean()
        for name in ("control", "blend"):
            w[name + "_count_loss"] = np.nan
            for value, part in w.groupby("spread"):
                w.loc[part.index, name + "_count_loss"] = cm.log_loss(part.actual.to_numpy(float), part[name + "_mean"].to_numpy(), value)
        size = (w.blend_count_loss - w.control_count_loss).groupby(w.match_key).mean()
        mean = loss.mean()
        against = {k: interval(loss.blend - loss[k], 1 - .05 / 3) for k in ("price", "control")}
        source = w.groupby("match_key").source.first()
        e = cm.walk_forward_counts(early[early.stat == s])
        picked = choices(e).merge(close, on=["match_key", "stat", "scope", "line"], how="left", suffixes=("", "_close"))
        picked = picked[picked.observed_close > picked.observed]
        change = picked.odds / np.where(picked.side == "over", picked.over_close, picked.under_close) - 1
        result[s] = dict(
            count_forecast={**{k: float(v.mean()) for k, v in losses.items()}, "model_minus_league": interval(losses["model"] - losses["league"]),
                            "model_minus_before": interval(losses["model"] - losses["before"])},
            last_level=float(r.sort_values("day").model_level.iloc[-1]),
            price_test=dict(rows=len(w), matches=len(loss), log_loss=mean.to_dict(), blend_minus=against, final_weight=float(w.weight.iloc[-1]),
                            count_loss_blend_minus_control=[float(size.mean()), *interval(size, 1 - .05 / 3)],
                            passed=bool(mean.blend < min(mean.price, mean.control) and against["control"][1] < 0)),
            by_source={k: dict(matches=int((source == k).sum()), blend_minus_control=float((loss.blend - loss.control)[source == k].mean()),
                               blend_minus_price=float((loss.blend - loss.price)[source == k].mean()), returns=returns(choices(w[w.source == k])),
                               blind_over=float((w.y * w.over - 1)[w.source == k].mean())) for k in ("app", "v2")},
            returns=returns(choices(w)),
            early_choices=dict(**returns(choices(e)), closing_pairs=len(change), clv=float(change.mean()) if len(change) else None))
        saved.append(w)
    pd.concat(saved).to_parquet(FOLDER / "predictions_follow.parquet", index=False)
    return result


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--choose", action="store_true")
    group.add_argument("--test", action="store_true")
    group.add_argument("--follow", action="store_true")
    args = parser.parse_args()
    FOLDER.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(10) as pool:
        name, result = ("settings", choose(pool)) if args.choose else ("result", test(pool)) if args.test else ("follow", follow(pool))
    text = json.dumps(result, indent=2, allow_nan=False)
    (FOLDER / f"{name}.json").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
