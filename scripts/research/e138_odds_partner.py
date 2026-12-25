"""138. Count model where the goal odds explain first and team style explains what is left.

    run.sh scripts/research/e138_odds_partner.py            DEV
    run.sh scripts/research/e138_odds_partner.py --leak     replace everything after a date and compare
    run.sh scripts/research/e138_odds_partner.py --test     forecasts for all jobs, one look at TEST
"""
import sys

import numpy as np
import pandas as pd

from ullebets_v2.ev_model.research import bench, odds_style as od
from ullebets_v2.ev_model.research.core import STATS

CHOSEN = dict(cornerKicks=dict(attack=128, concede=64, league=50, walk=.01), shotsOnGoal=dict(attack=64, concede=64, league=50, walk=.02),
              totalShots=dict(attack=64, concede=24, league=50, walk=.03))


def run(jobs, step=1, **change):
    s = od.strengths(od.blocks(jobs.day, step))
    expected, _, weights = od.guess(jobs, s, step)
    out, beta = [], {}
    for stat in STATS:
        f, beta[stat] = od.style(stat, jobs, expected, s, step, **{**CHOSEN[stat], **change})
        out.append(od.forecast(jobs, stat, f))
    return pd.concat(out), beta, weights


def leak():
    """Results, xG and closing odds of every match from the date on are replaced by nonsense. Forecasts up to that day must not move."""
    m, j, pairs = od.tables()
    date = bench.stamp(2026, 8, 20)
    jobs = j[(j.day <= date + 40 * 86400) & (j.day > date - 60 * 86400)].reset_index(drop=True)
    before = run(jobs)[0]
    later = m.start >= date
    for c in [c for c in m if c.endswith(("_ALL", "_xg"))]:
        m.loc[later, c] = 60
    for c in ("h_close", "a_close"):
        m.loc[later, c] = 3.
    pairs.loc[pairs.start >= date, ["h_late", "a_late"]] = 3.
    after = run(jobs)[0]
    change = pd.Series(np.abs(before[["h", "a"]].to_numpy() - after[["h", "a"]].to_numpy()).max(1), index=before.index)
    for name, keep in (("till och med datumet", (before.day <= date) & (before.day > date - 60 * 86400)), ("efter datumet (ska ändras)", (before.day > date) & (before.day <= date + 40 * 86400))):
        print("läckprov", name, int(keep.sum()), "prognoser, största skillnad", float(change[keep.to_numpy()].max()))


if __name__ == "__main__":
    _, j, _ = od.tables()
    if "--leak" in sys.argv:
        leak()
    elif "--test" in sys.argv:
        f, beta, weights = run(j)
        print({k: v[-2:].round(3) for k, v in beta.items()}, weights)
        f.to_parquet(bench.DATA / "forecasts/138_odds_partner.parquet", index=False)
        bench.count_report(f, 138, "odds och stil", window="test", leagues=True)
        for which in ("last", "first"):
            bench.price_report(f, 138, "odds och stil", which=which)
    else:
        f, beta, weights = run(j[j.day < bench.DEV[1]].reset_index(drop=True), step=7)
        print({k: v[-2:].round(3) for k, v in beta.items()}, weights)
        bench.count_report(f[f.day < bench.DEV[1]], 138, "odds och stil")
