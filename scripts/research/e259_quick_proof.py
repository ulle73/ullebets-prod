"""259. How soon does the move of Unibet's price towards the forecast show that a candidate knows something? And which of 218 and 257 does it move to?

    run.sh scripts/research/e259_quick_proof.py
"""
import numpy as np
import pandas as pd

from ullebets_v2.ev_model.research import bench, mix, movement as mv, price_blend as pb
from ullebets_v2.ev_model.research.core import DAY, STATS

SHOTS = ["shotsOnGoal", "totalShots"]


def rows(first, last, forecasts: dict) -> pd.DataFrame:
    """One row per match, statistic and scope with both prices without margin. move: log change, gap_x: log distance from the first price to forecast x made that day."""
    a, b = first, last[[*pb.KEY, "fair", "observed"]]
    r = a.merge(b, on=pb.KEY, suffixes=("", "_last"))
    r = r[r.observed_last - r.observed >= 3600].reset_index(drop=True)
    r["move"] = np.log(r.fair_last / r.fair)
    for name, f in forecasts.items():
        r["gap_" + name] = np.log(pb.by_scope(r, f) / r.fair)
    return r


def share(r, *names, unit=None):
    """How much of the way to each forecast the price goes, all in one regression, one level per statistic and scope. Days as the unit unless another is given."""
    x = np.column_stack([*(r["gap_" + n] for n in names), pd.get_dummies(r.stat + r.scope).to_numpy(float)])
    b, e = mv.cluster(x, r.move, r.start // DAY if unit is None else r[unit], (1 / r.groupby("match_key").stat.transform("size")).to_numpy())
    return [(b[i], e[i]) for i in range(len(names))]


if __name__ == "__main__":
    f = {"218": mix.read("218").reset_index(), "257": pd.read_parquet(bench.ROOT / "data/v2/research_257/forecasts/257_candidate.parquet"), "135": bench.load("baseline")}
    r = rows(pb.prices("first"), pb.prices("last"), f)
    show = lambda q, *n: ", ".join(f"{k} {b:+.3f} ± {e:.3f} (z {b / e:+.1f})" for k, (b, e) in zip(n, share(q, *n)))
    for label, q in (("alla", r), ("vanliga månader", r[r.start < bench.SHIFT]), ("från juli", r[r.start >= bench.SHIFT])):
        for name, d in (("alla tre", q), *((bench.SHORT[s], q[q.stat == s]) for s in STATS)):
            print(f"{label}, {name} ({d.match_key.nunique()} matcher): 218 ensam {show(d, '218')} | 257 ensam {show(d, '257')} | båda {show(d, '218', '257')} | med 135 {show(d, '257', '135')}")
    q = r[(r.start < bench.SHIFT) & r.stat.isin(SHOTS)]
    keys, rng = q.match_key.unique(), np.random.default_rng(259)
    groups = {k: x for k, x in q.groupby("match_key")}
    for size in (50, 100, 200, 300):
        z = []
        for _ in range(200):
            d = pd.concat([groups[k] for k in rng.choice(keys, size, replace=False)])
            b, e = share(d, "218")[0]
            z.append(b / e)
        print(f"{size} matcher: z i mitten {np.median(z):+.1f}, över 3 i {np.mean(np.array(z) > 3):.0%}, över 2 i {np.mean(np.array(z) > 2):.0%}")


def blocks(q, size, shuffle=False, seed=259):
    """z of 218 in every run of `size` matches in a row, half a run apart. shuffle: every match gets the gaps of another match of the run."""
    order, rng, z = q.drop_duplicates("match_key").sort_values("start").match_key.to_numpy(), np.random.default_rng(seed), []
    for i in range(0, len(order) - size + 1, size // 2):
        d = q[q.match_key.isin(order[i:i + size])]
        if shuffle:
            wide = d.pivot_table(index="match_key", columns=["stat", "scope"], values="gap_218")
            wide = wide.fillna(wide.mean())
            mixed = pd.DataFrame(wide.to_numpy()[rng.permutation(len(wide))], wide.index, wide.columns).stack([0, 1], future_stack=True).rename("gap_218").reset_index()
            d = d.drop(columns="gap_218").merge(mixed, on=pb.KEY)
        b, e = share(d, "218", unit="match_key")[0]
        z.append(b / e)
    return np.array(z)


if __name__ == "__main__":
    print("sammanhängande perioder, skott och skott på mål, matchen som enhet")
    d = r[r.stat.isin(SHOTS)]
    for label, q in (("vanliga månader", d[d.start < bench.SHIFT]), ("alla", d)):
        for size in (50, 100, 200):
            z = blocks(q, size)
            fake = np.concatenate([blocks(q, size, True, seed) for seed in range(20)])
            print(f"{label}, {size} i rad ({len(z)} perioder): z lägst {z.min():+.1f}, i mitten {np.median(z):+.1f}, över 3 i {np.mean(z > 3):.0%} | placebo över 3 i {np.mean(fake > 3):.1%}, över 2 i {np.mean(fake > 2):.1%}, spridning {fake.std():.2f}")
