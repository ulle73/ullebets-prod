"""323. The quick proof from 293 without the pull of the first price itself, which a forecast that knows nothing also gets paid for.

    run.sh scripts/research/e323_proof_without_pull.py
"""
import numpy as np
import pandas as pd

import e259_quick_proof as e259
import e293_daily_move as e293
from ullebets_v2.ev_model.research import bench, mix, movement as mv, price_blend as pb
from ullebets_v2.ev_model.research.core import DAY

HALF, PRIOR, WARM = 200, .0004, e293.WARM


def wide(rows, values) -> tuple[pd.DataFrame, pd.Series]:
    """One row per match in time order, one column per statistic and scope. Shots and shots on goal, first price at least a day before kickoff."""
    d = rows.assign(value=np.asarray(values, float))[rows.stat.isin(e293.SHOTS) & (rows.start - rows["observed"] >= DAY)]
    start = d.groupby("match_key").start.first().sort_values(kind="stable")
    return d.pivot(index="match_key", columns=["stat", "scope"], values="value").loc[start.index], start


def rest(v, known) -> pd.DataFrame:
    """v without what the columns in `known` say (first price, league mean), with the mean and the slopes of earlier matches only."""
    out = np.full(v.shape, np.nan)
    fade, ridge = .5 ** (1 / HALF), np.diag([1e-9, *[PRIOR] * len(known)])
    for c in range(v.shape[1]):
        y, x = v.iloc[:, c].to_numpy(), np.column_stack([np.ones(len(v)), *(k.iloc[:, c].to_numpy() for k in known)])
        x = x - np.r_[0., np.nanmean(x[:WARM], axis=0)[1:]]  # only keeps the numbers small, the mean is learned below
        a, b, n = np.zeros((x.shape[1],) * 2), np.zeros(x.shape[1]), 0.
        for i in np.flatnonzero(np.isfinite(y) & np.isfinite(x).all(axis=1)):
            if n > 2:
                mean = a[0] / n
                centred = a / n - np.outer(mean, mean)
                slope = np.linalg.solve(centred[1:, 1:] + ridge[1:, 1:], b[1:] / n - mean[1:] * b[0] / n)
                out[i, c] = y[i] - b[0] / n - slope @ (x[i, 1:] - mean[1:])
            a, b, n = fade * a + np.outer(x[i], x[i]), fade * b + x[i] * y[i], fade * n + 1
    return pd.DataFrame(out, v.index, v.columns)


def clean(rows, name="218", league=True) -> tuple[pd.Series, pd.Series]:
    """The number of 293 for every match: rest of the forecast times rest of the move. rows from `rows`."""
    price = np.log(rows.fair.to_numpy())
    p, start = wide(rows, price)
    known = [p, wide(rows, rows.gap_liga.to_numpy() + price)[0]] if league else [p]
    f, m = wide(rows, rows["gap_" + name].to_numpy() + price)[0], wide(rows, rows["move"])[0]
    s = pd.Series(np.nanmean(rest(f, known).to_numpy() * rest(m, known).to_numpy(), axis=1), p.index)
    return (s / np.sqrt(e293.past_mean((s ** 2).to_frame())[0])).iloc[WARM:], start


def rows(forecasts: dict) -> pd.DataFrame:
    """As e259.rows, with the league mean of 135 beside: a forecast that knows only the league and who plays at home."""
    base = bench.load("baseline")
    return e259.rows(pb.prices("first"), pb.prices("last"), {**forecasts, "liga": base[["match_key", "day", "stat"]].assign(h=base.h_league, a=base.a_league)})


def share(d, name="218"):
    """How much of the way to the forecast the price goes, first price held apart. Matches as the unit."""
    kind = pd.get_dummies(d.stat + d.scope).to_numpy(float)
    price = np.log(d.fair)
    own = kind * (price - price.groupby([d.stat, d.scope]).transform("mean")).to_numpy()[:, None]
    b, e = mv.cluster(np.column_stack([d["gap_" + name], kind, own]), d["move"], d.match_key, (1 / d.groupby("match_key").stat.transform("size")).to_numpy())
    return float(b[0]), float(e[0])


def swapped(rows, name, rng, level=True):
    """The forecast of another match in the same month, as a gap to this match's price. level False: the mean of the month is taken away too."""
    month = pd.to_datetime(rows.start, unit="s").dt.strftime("%Y%m")
    swap = {}
    for _, keys in rows.groupby(month).match_key:
        keys = keys.unique()
        swap.update(zip(keys, rng.permutation(keys)))
    price = np.log(rows.fair.to_numpy())
    f = pd.Series(rows["gap_" + name].to_numpy() + price, pd.MultiIndex.from_frame(rows[pb.KEY]))
    v = f.reindex(pd.MultiIndex.from_arrays([rows.match_key.map(swap), rows.stat, rows.scope])).to_numpy()
    v = np.where(np.isfinite(v), v, f.to_numpy())
    if not level:
        v = v - pd.Series(v).groupby([month.to_numpy(), rows.stat.to_numpy(), rows.scope.to_numpy()]).transform("mean").to_numpy()
    return v - price


def ever(s):
    a = e293.amount(s.to_numpy())
    return a.max() >= e293.LIMIT, a[:300].max() >= e293.LIMIT


def reached(label, s, start):
    normal = (start.reindex(s.index) < bench.SHIFT).to_numpy()
    for name, d in (("vanliga månader", s[normal]), ("alla", s)):
        n = e293.reach(d)
        print(f"{label}, {name}: S i snitt {d.mean():+.2f} ({d.gt(0).mean():.0%} plus), når 20 i mitten efter {np.median(n):.0f} matcher, 90 % inom {np.quantile(n, .9, method='higher'):.0f}, inom 100 i {np.mean(n <= 100):.0%}, aldrig i {np.isinf(n).mean():.0%} av {len(n)} starter")


if __name__ == "__main__":
    r = rows({"218": mix.read("218").reset_index()})
    r["gap_konstant"] = -np.log(r.fair)
    for name in ("konstant", "liga", "218"):
        gap, move, start = e293.parts(r, name)
        reached(f"som 293, {name}", e293.score(gap, move, start), start)
    for label, name, league in (("bara första priset borta", "liga", False), ("bara första priset borta", "218", False), ("första priset och ligans snitt borta", "218", True)):
        s, start = clean(r, name, league)
        reached(f"{label}, {name}", s, start)
        print("   når 20 från första matchen:", ever(s)[0], f"| lägst efter 60 matcher {min(e293.amount(s.to_numpy()[i:i + 60])[-1] for i in range(0, len(s) - 60, 10)):.2f}, efter 100 {min(e293.amount(s.to_numpy()[i:i + 100])[-1] for i in range(0, len(s) - 100, 10)):.2f}", flush=True)
    rng, tries = np.random.default_rng(323), {}
    for _ in range(150):
        for level in (True, False):
            q = r.assign(gap_x=swapped(r, "218", rng, level))
            for league in (False, True):
                tries.setdefault((level, league), []).append(ever(clean(q, "x", league)[0]))
        if len(tries.setdefault("som 293", [])) < 60:
            tries["som 293"].append(ever(e293.score(*e293.parts(q, "x"))))
    for k, v in tries.items():
        name = k if isinstance(k, str) else f"{'med' if k[0] else 'utan'} månadens nivå, {'pris och liga' if k[1] else 'bara pris'} borta"
        print(f"218 för en annan match, {name}: når 20 någon gång i {np.mean(v, 0)[0]:.1%}, inom 300 matcher i {np.mean(v, 0)[1]:.1%} av {len(v)}")
    d = r[r.stat.isin(e293.SHOTS)]
    for label, q in (("vanliga månader", d[d.start < bench.SHIFT]), ("från juli", d[d.start >= bench.SHIFT]), ("alla", d)):
        (b, e), (c, f) = e259.share(q, "218", unit="match_key")[0], share(q)
        print(f"andel av vägen, {label}: som 259 {b:+.2f} ± {e:.2f}, rättat {c:+.2f} ± {f:.2f} (z {c / f:+.1f})")
    order = d.drop_duplicates("match_key").sort_values("start").match_key.to_numpy()
    z = [np.divide(*share(d[d.match_key.isin(order[i:i + 100])])) for i in range(0, len(order) - 99, 50)]
    fake = []
    for _ in range(10):
        q = d.assign(gap_x=swapped(d, "218", rng))
        fake += [np.divide(*share(q[q.match_key.isin(order[i:i + 100])], "x")) for i in range(0, len(order) - 99, 50)]
    print(f"engångsprovet vid 100 matcher, rättat: z lägst {min(z):+.1f}, i mitten {np.median(z):+.1f}, över 3 i {np.mean(np.array(z) > 3):.0%}, över 2 i {np.mean(np.array(z) > 2):.0%} | annan match: över 3 i {np.mean(np.array(fake) > 3):.1%}, över 2 i {np.mean(np.array(fake) > 2):.1%}")
