"""231. Why is the expected value of corner bets not real? Slope of the result on our disagreement with the price, by direction and scope."""
import numpy as np
import pandas as pd

from ullebets_v2.ev_model.research import bench, core, ladder, mix, price_blend as pb

NAMES = ("138", "146", "151", "157")


def fit(x, y, w, week):
    """Weighted least squares with errors clustered on week."""
    A = x.T @ (x * w[:, None])
    b = np.linalg.solve(A, x.T @ (w * y))
    g = pd.DataFrame(x * (w * (y - x @ b))[:, None]).groupby(np.asarray(week)).sum().to_numpy()
    inv = np.linalg.inv(A)
    return b, inv @ (g.T @ g) @ inv


def slopes(stat, which):
    r = pb.prices(which)
    r = r[r.stat == stat].reset_index(drop=True)
    week, late = (r.start // (7 * 86400)).to_numpy(), (r.start >= bench.SHIFT).to_numpy()
    y, w = (r.actual / r.fair - 1).to_numpy(), (r.fair / r.spread).to_numpy()
    level = np.column_stack([*(r.scope == s for s in core.SCOPES), late]).astype(float)
    for name in NAMES:
        gap = np.log(pb.by_scope(r, mix.read(name).reset_index()) / r.fair.to_numpy())
        gap = gap - np.array([np.average(gap[(r.scope == s) & (late == l)], weights=w[(r.scope == s) & (late == l)]) for s, l in zip(r.scope, late)])
        up, down = np.maximum(gap, 0), np.minimum(gap, 0)
        b, v = fit(np.column_stack([gap, level]), y, w, week)
        c, u = fit(np.column_stack([up, down, level]), y, w, week)
        scopes = [fit(np.column_stack([gap, np.ones(len(r)), late])[k], y[k], w[k], week[k]) for k in ((r.scope == s).to_numpy() for s in core.SCOPES)]
        parts = [fit(np.column_stack([gap, level[:, :3]])[k], y[k], w[k], week[k]) for k in (~late, late)]
        diff = (c[0] - c[1]) / np.sqrt(u[0, 0] + u[1, 1] - 2 * u[0, 1])
        print(f"  {bench.SHORT[stat]} {which} {name}: lutning {b[0]:+.2f} ± {np.sqrt(v[0, 0]):.2f} (före juli {parts[0][0][0]:+.2f}, från {parts[1][0][0]:+.2f}) | prognos över priset {c[0]:+.2f}, under {c[1]:+.2f}, skillnad z {diff:+.1f} | "
              + ", ".join(f"{s} {q[0][0]:+.2f} ± {np.sqrt(q[1][0, 0]):.2f}" for s, q in zip(("total", "borta", "hemma"), scopes)), flush=True)


def sides():
    """Corner lines: how often over and under win against the price without margin, by distance from even odds."""
    q = ladder.quotes()
    q = q[(q.stat == "cornerKicks") & (q.period == "ALL") & q.is_first].copy()
    a, b = 1 / q.over, 1 / q.under
    q["fair"], q["add"] = a - (a + b - 1) / 2, (a + b - 1) / 2
    q["band"] = pd.cut(q.fair, [0, .25, .4, .5, .6, .75, 1])
    q["week"] = q.start // (7 * 86400)
    for scope in core.SCOPES:
        out = []
        for band, d in q[q.scope == scope].groupby("band", observed=True):
            m = (d.y - d.fair).groupby(d.match_key).mean()
            out.append(f"{band}: över {d.y.mean():.3f} mot {d.fair.mean():.3f} (z {m.mean() / (m.std() / np.sqrt(len(m))):+.1f}), spel över {(d.y * d.over - 1).mean():+.1%} under {((1 - d.y) * d.under - 1).mean():+.1%}")
        print(f"  {scope}: " + " | ".join(out), flush=True)


if __name__ == "__main__":
    for which in ("first", "last"):
        slopes("cornerKicks", which)
    print("som jämförelse, skott på mål och skott vid första priset:")
    slopes("shotsOnGoal", "first")
    slopes("totalShots", "first")
    print("hörnor, alla linor vid första priset, halva marginalen på varje sida:")
    sides()
