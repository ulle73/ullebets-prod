"""151. The goal odds explain first (138), team style in about 50 statistics (150) explains what is left.

    run.sh scripts/research/e151_odds_and_stats.py            DEV
    run.sh scripts/research/e151_odds_and_stats.py --leak     replace everything after a date and compare
    run.sh scripts/research/e151_odds_and_stats.py --test     forecasts for all jobs, one look at TEST
"""
import sys

import numpy as np
import pandas as pd

from ullebets_v2.ev_model.research import bench, odds_style as od, ratings as R, ratings_odds as RO, stack
from ullebets_v2.ev_model.research.core import STATS

HALF_LIFE, GAMES, RIDGE, OWN_RIDGE = 90, 1., 60000., 10000.


def run(jobs):
    field = RO.Field(jobs)
    use = np.array([i for i, k in enumerate(field.names) if k not in R.RARE])
    learn, now = RO.styles(field, HALF_LIFE, GAMES)
    out, weights = [], {}
    for stat in STATS:
        eta, rows, beta = RO.counts(field, stat, learn, now, RIDGE, use, own_ridge=OWN_RIDGE)
        out.append(rows.frame(eta))
        weights[stat] = pd.Series(beta[2:], ["egna mål", "deras mål", *[f"{x}_{field.names[i]}" for x in ("own", "opp") for i in use]])
    return pd.concat(out, ignore_index=True), weights


def fill(f):
    """Matches between two teams outside the leagues have no odds: keep 150 there."""
    rest = pd.read_parquet(bench.DATA / "forecasts/150_stat_ratings.parquet")
    return pd.concat([f, rest]).drop_duplicates(bench.KEYS)


def spoil(date):
    """Everything known after the date is replaced by nonsense, in every table the model reads."""
    m, s, e = (bench.load(k) for k in ("matches", "stats", "incidents"))
    late = m.start >= date
    counts = [c for c in m if c.endswith(("_ALL", "_1ST", "_2ND"))]
    m[counts] = m[counts].where(~late, 60)
    m.loc[late, ["home_score", "away_score"]] = 9.
    keys = set(m.match_key[late])
    rng, hit = np.random.default_rng(1), s.match_key.isin(keys)
    for c in ("home", "away", "home_total", "away_total"):
        s.loc[hit, c] = rng.uniform(0, 60, hit.sum())
    e.loc[e.match_key.isin(keys), ["home_score", "away_score"]] = 7.
    R.REPLACED.update(matches=m, stats=s, incidents=e)
    t, _, pairs = od.tables()
    late = t.start >= date
    for c in [c for c in t if c.endswith(("_ALL", "_xg"))]:
        t.loc[late, c] = 60
    t.loc[late, ["h_close", "a_close"]] = 3.
    pairs.loc[pairs.start >= date, ["h_late", "a_late"]] = 3.


def leak(run, date=bench.stamp(2026, 3, 15)):
    j = bench.load("jobs")
    jobs = j[(j.day > date - 45 * 86400) & (j.day <= date + 30 * 86400)].reset_index(drop=True)
    before = run(jobs)[0]
    spoil(date)
    after = run(jobs)[0]
    change = np.abs(before[["h", "a"]].to_numpy() - after[["h", "a"]].to_numpy()).max(1)
    print("läckprov: till och med datumet", int((before.day <= date).sum()), "prognoser, största ändring", change[before.day <= date].max(),
          "| efter datumet (ska ändras)", int((before.day > date).sum()), change[before.day > date].max())


if __name__ == "__main__":
    j = bench.load("jobs")
    if "--leak" in sys.argv:
        leak(run)
    elif "--test" in sys.argv:
        f, weights = run(j)
        f = fill(f)
        stack.save(f, 151, "odds_and_stats")
        for stat, w in weights.items():
            style = w.iloc[2:]
            print(stat, w.iloc[:2].round(3).to_dict(), "tyngst stil:", ", ".join(f"{k} {v:+.3f}" for k, v in style.reindex(style.abs().sort_values(ascending=False).index).head(8).items()))
        bench.count_report(f, 151, "odds och många värden", window="test", leagues=True)
        for which in ("last", "first"):
            bench.price_report(f, 151, "odds och många värden", which=which)
    else:
        f = fill(run(j[j.day < bench.DEV[1]].reset_index(drop=True))[0])
        bench.count_report(f, 151, "odds och många värden")
        for name in ("138_odds_partner", "146_odds_in_filter"):
            bench.count_report(pd.read_parquet(bench.DATA / f"forecasts/{name}.parquet"), 151, "jämförelse " + name[:3])
