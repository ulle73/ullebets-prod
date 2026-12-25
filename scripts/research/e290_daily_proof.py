"""290. A proof you may look at every day: one crown bet against Unibet's price on every match.

    run.sh scripts/research/e290_daily_proof.py
"""
import numpy as np
import pandas as pd

from ullebets_v2.ev_model.research import bench, core, mix, price_blend as pb

SHOTS, LIMIT, TRIES = ["shotsOnGoal", "totalShots"], 20., 100


def factors(r, model, control) -> pd.DataFrame:
    """How much more likely the count was with the forecast than with the price alone. One row per match, one column per statistic and team."""
    ratio = np.exp(core.log_loss(r.actual.to_numpy(), control, r.spread.to_numpy()) - core.log_loss(r.actual.to_numpy(), model, r.spread.to_numpy()))
    d = r[["match_key", "stat", "scope", "start"]].assign(ratio=ratio)
    d = d[d.stat.isin(SHOTS) & (d.scope != "all")]
    start = d.groupby("match_key").start.first()
    return d.pivot(index="match_key", columns=["stat", "scope"], values="ratio").loc[start.sort_values(kind="stable").index], start.sort_values(kind="stable")


def careful(w):
    return w.mean(axis=1)


def usual(w):
    return pd.concat([w[s].prod(axis=1, min_count=1) for s in SHOTS if s in w.columns.get_level_values(0)], axis=1).mean(axis=1)


def reach(growth, limit=LIMIT):
    """Matches needed from every start (one per 25 matches) until the sum of logs passes the limit, inf if it never does."""
    g, out = np.asarray(growth), []
    for i in range(0, len(g) - 200, 25):
        path = np.cumsum(g[i:])
        hit = np.flatnonzero(path >= np.log(limit))
        out.append(hit[0] + 1 if len(hit) else np.inf)
    return np.array(out)


if __name__ == "__main__":
    r = pb.prices("first")
    f = mix.read("218").reset_index()
    gap = np.log(pb.by_scope(r, f) / r.fair.to_numpy())
    control = pb.model(r, {})["mean"].to_numpy()
    model = pb.model(r, {"218": f})["mean"].to_numpy()
    level = pb.model(r, {"nivå": np.exp(pb.level_gap(r, gap)) * r.fair.to_numpy()})["mean"].to_numpy()  # the price with the level of our forecasts so far, but nothing about the match
    w, start = factors(r, model, control)
    only, _ = factors(r, model, level)
    for name, rule, w in (("A försiktig", careful, w), ("B vanlig", usual, w), ("A mot pris med vår nivå", careful, only), ("B mot pris med vår nivå", usual, only)):
        g = np.log(rule(w))
        path = g.cumsum()
        at = {n: round(float(np.exp(path.iloc[n - 1])), 1) for n in (100, 200, 300, 500, 700, 1000, 1300) if n <= len(path)}
        n = reach(g)
        old, new = (g[(start < bench.SHIFT) == flag] for flag in (True, False))
        print(f"{name}: {len(g)} matcher, växer {g.mean():+.4f} per match (före juli {old.mean():+.4f}, från juli {new.mean():+.4f}), belopp efter antal matcher {at}")
        print(f"   når 20 från olika starter: i mitten {np.median(n):.0f} matcher, kvartiler {np.quantile(n, .25, method='nearest'):.0f}-{np.quantile(n, .75, method='nearest'):.0f}, aldrig {np.isinf(n).mean():.0%} av {len(n)} starter")
    month = pd.to_datetime(r.start, unit="s").dt.strftime("%Y%m")
    wide = r[["match_key", "stat", "scope"]].assign(gap=gap, month=month)
    centred = gap - wide.groupby(["month", "stat", "scope"]).gap.transform("mean").to_numpy()
    for label, value in (("nivån kvar", gap), ("utan nivå", centred)):  # with the level the forecasts still know something true
        rng, hits, ends = np.random.default_rng(290), {"A": [], "B": []}, {"A": [], "B": []}
        other = wide.assign(gap=value).set_index(["match_key", "stat", "scope"]).gap
        for _ in range(TRIES):
            swap = {}
            for _, keys in wide.groupby("month").match_key:
                keys = keys.unique()
                swap.update(zip(keys, rng.permutation(keys)))
            fake = other.reindex(pd.MultiIndex.from_arrays([r.match_key.map(swap), r.stat, r.scope])).to_numpy()
            fake = np.where(np.isfinite(fake), fake, 0.)
            m = pb.model(r, {"218": np.exp(fake) * r.fair.to_numpy()})["mean"].to_numpy()
            v, _ = factors(r, m, control)
            for name, rule in (("A", careful), ("B", usual)):
                path = np.log(rule(v)).cumsum()
                hits[name].append(path.max() >= np.log(LIMIT))
                ends[name].append(path.iloc[-1])
        print(f"placebo, prognoser bytta inom månaden, {label} (100 försök): når 20 någon gång A {np.mean(hits['A']):.0%}, B {np.mean(hits['B']):.0%}, slutbelopp i mitten A {np.exp(np.median(ends['A'])):.2f}, B {np.exp(np.median(ends['B'])):.2f}")
