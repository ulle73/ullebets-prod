"""150. Counts from opponent-adjusted ratings in about 50 match statistics.

    run.sh scripts/research/e150_stat_ratings.py            DEV
    run.sh scripts/research/e150_stat_ratings.py --leak     replace everything after a date and compare
    run.sh scripts/research/e150_stat_ratings.py --test     forecasts and ratings for all jobs, one look at TEST
"""
import sys

import numpy as np
import pandas as pd

from ullebets_v2.ev_model.research import bench, ratings as R, stack
from ullebets_v2.ev_model.research.core import STATS

HALF_LIFE, GAMES, RIDGE, LEARN, SHARE = 90, 1., 30000., 365, .75
FOLDER = bench.DATA / "tmp/150"


def run(jobs, share=SHARE):
    m, y, names = R.clean_panel()
    d, K = R.Design(m), len(names)
    use = np.array([i for i, k in enumerate(names) if k not in R.RARE])
    past = R.history_rows(d, y, jobs, HALF_LIFE, GAMES)
    found = R.lookup(d, y, jobs, HALF_LIFE, GAMES)
    now, out, weights = R.own_deviation(found), [], {}
    for stat in STATS:
        rows = R.Rows(stat, jobs)
        eta, betas = R.multi(m, d, rows, past, now, RIDGE, HALF_LIFE, learn_half_life=LEARN, columns=np.r_[use, use + K])
        out.append(rows.frame(share * eta + (1 - share) * rows.offset))
        weights[stat] = pd.Series(betas[-1][1][2:], [f"{side}_{names[i]}" for side in ("own", "opp") for i in use])
    return pd.concat(out, ignore_index=True), found, now, names, weights


def table(jobs, found, now, names):
    """One row per (match_key, day, side): expected deviation from the league level in every statistic, own side and opponent."""
    parts = []
    for j, side in enumerate("ha"):
        parts.append(pd.concat([jobs[["match_key", "day"]].assign(side=side, weight=found["weight"][:, j], weight_opp=found["weight"][:, 1 - j]).reset_index(drop=True),
                                pd.DataFrame(np.concatenate([now[:, j], now[:, 1 - j]], 1).astype(np.float32), columns=[f"{x}_{k}" for x in ("own", "opp") for k in names])], axis=1))
    return pd.concat(parts, ignore_index=True)


def leak():
    date = bench.stamp(2026, 3, 15)
    j = bench.load("jobs")
    jobs = j[(j.day > date - 45 * 86400) & (j.day <= date + 30 * 86400)].reset_index(drop=True)
    before = run(jobs)[0]
    m, s, e = (bench.load(k) for k in ("matches", "stats", "incidents"))
    late = m.start >= date
    counts = [c for c in m if c.endswith(("_ALL", "_1ST", "_2ND"))]
    m[counts] = m[counts].where(~late, 60)
    m.loc[late, ["home_score", "away_score"]] = 9.
    rng, hit = np.random.default_rng(1), s.match_key.isin(set(m.match_key[late]))
    for c in ("home", "away", "home_total", "away_total"):
        s.loc[hit, c] = rng.uniform(0, 60, hit.sum())
    e.loc[e.match_key.isin(set(m.match_key[late])), ["home_score", "away_score"]] = 7.
    R.REPLACED.update(matches=m, stats=s, incidents=e)
    after = run(jobs)[0]
    change = np.abs(before[["h", "a"]].to_numpy() - after[["h", "a"]].to_numpy()).max(1)
    print("läckprov: till och med datumet", int((before.day <= date).sum()), "prognoser, största ändring", change[before.day <= date].max(),
          "| efter datumet (ska ändras)", int((before.day > date).sum()), change[before.day > date].max())


if __name__ == "__main__":
    j = bench.load("jobs")
    if "--leak" in sys.argv:
        leak()
    elif "--test" in sys.argv:
        f, found, now, names, weights = run(j)
        stack.save(f, 150, "stat_ratings")
        FOLDER.mkdir(parents=True, exist_ok=True)
        table(j, found, now, names).to_parquet(FOLDER / "ratings.parquet", index=False)
        for stat, w in weights.items():
            print(stat, "tyngst vikt:", ", ".join(f"{k} {v:+.3f}" for k, v in w.reindex(w.abs().sort_values(ascending=False).index).head(8).items()))
        bench.count_report(f, 150, "många statistikvärden", window="test", leagues=True)
        for which in ("last", "first"):
            bench.price_report(f, 150, "många statistikvärden", which=which)
    else:
        f = run(j[j.day < bench.DEV[1]].reset_index(drop=True))[0]
        bench.count_report(f, 150, "många statistikvärden")
