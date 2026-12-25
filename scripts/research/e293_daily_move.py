"""293. The quick proof from 259 (Unibet's price moves towards the forecast) in a form that may be read every day.

    run.sh scripts/research/e293_daily_move.py
"""
import numpy as np
import pandas as pd
from scipy.stats import norm

import e259_quick_proof as e259
from ullebets_v2.ev_model.research import bench, mix, price_blend as pb
from ullebets_v2.ev_model.research.core import DAY

SHOTS, LIMIT, RHO, WARM = ["shotsOnGoal", "totalShots"], 20., .4, 50


def past_mean(v, half=100):
    """Mean of the earlier matches, column by column, recent ones weigh more. The match itself is never in it."""
    return v.ewm(halflife=half, ignore_na=True).mean().shift(1).ffill()


def parts(r, name="218"):
    """Our distance to the first price and the move of the price, both without what was usual before. One row per match in time order.

    Matches first read less than a day before kickoff are left out: the move towards us comes earlier than that."""
    wide = r[r.stat.isin(SHOTS) & (r.start - r["observed"] >= DAY)].pivot(index="match_key", columns=["stat", "scope"], values=["gap_" + name, "move"])
    start = r.groupby("match_key").start.first().reindex(wide.index).sort_values(kind="stable")
    wide = wide.loc[start.index]
    return wide["gap_" + name] - past_mean(wide["gap_" + name]), wide["move"] - past_mean(wide["move"]), start


def score(gap, move, start, unit="match"):
    s = pd.Series(np.nanmean(gap.to_numpy() * move.to_numpy(), axis=1), gap.index)
    s = (s / np.sqrt(past_mean((s ** 2).to_frame())[0])).iloc[WARM:]
    return s if unit == "match" else s.groupby((start.reindex(s.index) // DAY).to_numpy()).sum()


def amount(s):
    """What one crown has become after every unit. Fair as long as every s is as likely to be plus as minus."""
    t, v = np.cumsum(s), np.cumsum(np.square(s))
    k = np.sqrt(1 + RHO ** 2 * v)
    return 2 / k * np.exp((RHO * t / k) ** 2 / 2) * norm.cdf(RHO * t / k)


def reach(s, step=10):
    """Matches until the limit from every start, inf if the limit is never passed."""
    out = []
    for i in range(0, len(s) - 100, step):
        a = amount(s.to_numpy()[i:])
        hit = np.flatnonzero(a >= LIMIT)
        out.append(hit[0] + 1 if len(hit) else np.inf)
    return np.array(out)


def reach_days(s, start, step=10):
    out, days = [], (start.reindex(s.index) // DAY).to_numpy()
    for i in range(0, len(s) - 100, step):
        d = pd.Series(s.to_numpy()[i:]).groupby(days[i:])
        a, n = amount(d.sum().to_numpy()), d.size().cumsum().to_numpy()
        hit = np.flatnonzero(a >= LIMIT)
        out.append(n[hit[0]] if len(hit) else np.inf)
    return np.array(out)


if __name__ == "__main__":
    r = e259.rows(pb.prices("first"), pb.prices("last"), {"218": mix.read("218").reset_index()})
    gap, move, start = parts(r)
    s = score(gap, move, start)
    print(f"{len(s)} matcher, {len(np.unique(start.reindex(s.index) // DAY))} speldagar")
    normal = start.reindex(s.index) < bench.SHIFT
    for label, keep in (("alla", normal | ~normal), ("vanliga månader", normal), ("från juli", ~normal)):
        d = s[keep]
        for unit, n in (("matchen", reach(d)), ("speldagen", reach_days(d, start))):
            print(f"{label}, enhet {unit}: S i snitt {d.mean():+.2f} ({d.gt(0).mean():.0%} plus), når 20 i mitten efter {np.median(n):.0f} matcher, 90 % av starterna inom {np.quantile(n, .9, method='higher'):.0f}, inom 200 i {np.mean(n <= 200):.0%}, aldrig i {np.isinf(n).mean():.0%} av {len(n)} starter")
    low = {k: min(amount(s.to_numpy()[i:i + k])[-1] for i in range(0, len(s) - k, 10)) for k in (20, 40, 60, 100)}
    print("lägsta belopp efter så många matcher, alla starter:", {k: round(float(v), 2) for k, v in low.items()})
    hits, soon = {"matchen": [], "speldagen": []}, []
    shifts = range(30, len(gap) - 30, 2)
    for k in shifts:
        fake = pd.DataFrame(np.roll(gap.to_numpy(), k, axis=0), gap.index, gap.columns)
        for unit, name in (("matchen", "match"), ("speldagen", "day")):
            a = amount(score(fake, move, start, name).dropna().to_numpy())
            hits[unit].append(a.max() >= LIMIT)
            soon += [a[:300].max() >= LIMIT] if name == "match" else []
    print(f"placebo, avvikelserna skjutna 30 matcher eller mer, {len(shifts)} skjutningar:", ", ".join(f"enhet {u}: når 20 någon gång i {np.mean(h):.1%}" for u, h in hits.items()), f"| enhet matchen inom 300 matcher: {np.mean(soon):.1%}")
