"""230. Is the expected value real? Best line on the ladder at the first price, one bet per match and statistic.

    run.sh scripts/research/e230_value.py 216_146      a price model saved as data/v2/research/tmp/216/<name>_first.parquet
"""
import sys

import numpy as np
import pandas as pd

from ullebets_v2.ev_model.research import bench, core, ladder, price_blend as pb
from ullebets_v2.ev_model.research.core import STATS

ODDS, LIMITS = (1.5, 4.), (0., .03, .06)


def quotes(which="first"):
    """Every line of the full-match ladders in the first (or last) capture, with the bench's spread and the result."""
    q = ladder.quotes()
    q = q[(q.period == "ALL") & q[f"is_{which}"]]
    return q[["match_key", "stat", "scope", "line", "over", "under", "spread", "actual", "start", "hours", "league", "late"]]


def priced(q, model):
    """model: match_key, stat, scope, mean. Two rows per quote, over and under."""
    r = q.merge(model[["match_key", "stat", "scope", "mean"]], on=["match_key", "stat", "scope"])
    p = core.over(r.line, r["mean"], r.spread)
    sides = [r.assign(side="over", odds=r.over, p=p, win=(r.actual > r.line) * 1.), r.assign(side="under", odds=r.under, p=1 - p, win=(r.actual < r.line) * 1.)]
    out = pd.concat(sides, ignore_index=True).dropna(subset=["odds"])
    out["ev"], out["profit"] = out.p * out.odds - 1, out.win * out.odds - 1
    return out[out.odds.between(*ODDS)]


def best(bets):
    return bets.sort_values(["ev", "scope", "line"], ascending=[False, True, True]).drop_duplicates(["match_key", "stat"])


def interval(value, match, draws=4000):
    """Mean with a 95% bootstrap interval over matches."""
    g = pd.DataFrame(dict(v=np.asarray(value), m=np.asarray(match))).groupby("m").v.agg(["sum", "size"]).to_numpy(float)
    if len(g) < 5:
        return "för få"
    rng = np.random.default_rng(230)
    i = rng.integers(len(g), size=(draws, len(g)))
    d = g[i, 0].sum(1) / g[i, 1].sum(1)
    return f"{g[:, 0].sum() / g[:, 1].sum():+.1%} [{np.quantile(d, .025):+.1%}, {np.quantile(d, .975):+.1%}]"


def slope(d):
    """Profit on expected value with one level per statistic, clustered on match."""
    x = d.ev - d.groupby("stat").ev.transform("mean")
    y = d.profit - d.groupby("stat").profit.transform("mean")
    b = (x * y).sum() / (x ** 2).sum()
    e = (x * (y - b * x)).groupby(d.match_key).sum()
    return b, np.sqrt((e ** 2).sum()) / (x ** 2).sum()


def main(name):
    model = pd.read_parquet(pb.FOLDER / f"{name}_first.parquet")
    last = pd.read_parquet(pb.FOLDER / f"{name}_last.parquet")
    final = pb.prices("last")[["match_key", "stat", "scope", "fair"]]
    chosen = best(priced(quotes(), model)).merge(final, on=["match_key", "stat", "scope"], how="left").merge(
        last[["match_key", "stat", "scope", "mean"]].rename(columns=dict(mean="late_mean")), on=["match_key", "stat", "scope"], how="left")
    for k, column in (("end", "fair"), ("both", "late_mean")):
        over = core.over(chosen.line, chosen[column], chosen.spread)
        chosen[k] = np.where(chosen.side == "over", over, 1 - over) * chosen.odds - 1
    print(f"{name}: {len(chosen)} matcher gånger statistik. Bästa lina per match, första priset.")
    for s in (*STATS, None):
        d = chosen if s is None else chosen[chosen.stat == s]
        for label, part in (("före juli", d[~d.late]), ("från juli", d[d.late])):
            for limit in LIMITS:
                b = part[part.ev > limit]
                if len(b):
                    print(f"{'alla' if s is None else bench.SHORT[s]:13} {label} värde>{limit:.0%}: {len(b):4} spel av {len(part)}, över {(b.side == 'over').mean():.0%}, odds {b.odds.median():.2f} | väntat {b.ev.mean():+.1%} | utfall {interval(b.profit, b.match_key)}"
                          f" | enligt sista priset {interval(b.end.dropna(), b.match_key[b.end.notna()])} | enligt modellen vid sista priset {b.both.mean():+.1%}", flush=True)
    for label, d in (("alla", chosen), ("före juli", chosen[~chosen.late]), ("från juli", chosen[chosen.late])):
        b, e = slope(d)
        g = d.groupby(pd.qcut(d.ev, 5, labels=False))[["ev", "profit", "both"]].mean()
        print(f"lutning {label}: {b:+.2f} ± {e:.2f} | femtedelar väntat {[f'{v:+.0%}' for v in g.ev]} utfall {[f'{v:+.0%}' for v in g.profit]} modellen vid sista priset {[f'{v:+.0%}' for v in g.both]}")
    months(chosen, quotes(), model)
    return chosen


def months(chosen, q, model):
    """The state per month, against backing over blindly on the line nearest even odds."""
    blind = q[(q.scope != "all") & q.over.gt(1)].assign(gap=(1 / q.over - .5).abs()).sort_values("gap").drop_duplicates(["match_key", "stat", "scope"])
    blind = blind.assign(profit=(blind.actual > blind.line) * blind.over - 1).merge(model[["match_key", "stat", "scope", "mean"]], on=["match_key", "stat", "scope"])
    blind["ev"] = core.over(blind.line, blind["mean"], blind.spread) * blind.over - 1
    for s in STATS:
        print(f"{bench.SHORT[s]}, per månad: spel med värde över 0 av matcherna, väntat / utfall | blint över på lagen, väntat / utfall")
        d, w = chosen[(chosen.stat == s)], blind[blind.stat == s]
        for month, part in d.groupby(pd.to_datetime(d.start, unit="s").dt.to_period("M")):
            b, a = part[part.ev > 0], w[pd.to_datetime(w.start, unit="s").dt.to_period("M") == month]
            print(f"   {month} {len(b):3} av {len(part):3} {b.ev.mean():+6.1%} / {b.profit.mean():+6.1%} | {len(a):3} {a.ev.mean():+6.1%} / {a.profit.mean():+6.1%}", flush=True)


if __name__ == "__main__":
    for name in sys.argv[1:] or ["216_146"]:
        main(name)
