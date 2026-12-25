"""218. Average several count forecasts inside the price model 216.

    e218_average.py           choice on matches before April 2026
    e218_average.py --test    the chosen average on everything, saved in tmp/216
    e218_average.py --save    the average itself as forecasts/218_mean_138_146_151.parquet, and how good its counts are
"""
import sys

import numpy as np
import pandas as pd

from ullebets_v2.ev_model.research import bench, core
from ullebets_v2.ev_model.research import price_blend as pb

CHOSEN = ["138", "146", "151"]
F = {"138": "138_odds_partner", "146": "146_odds_in_filter", "151": "151_odds_and_stats", "156": "156_tree_blend", "166": "166_market_view_on_145"}


def average(r, names) -> np.ndarray:
    return np.exp(np.mean([np.log(pb.by_scope(r, F[n])) for n in names], axis=0))


def against(p, base, which, begin=0) -> str:
    """Loss per match, three statistics together, against another version of the model: on the line and on the count."""
    out = []
    for a, b in zip(pb.losses(p, which), pb.losses(base, which)):
        d = pd.DataFrame(dict(match_key=a.match_key, stat=a.stat, ny=a.ny, bas=b.ny))[a.start >= begin]
        out.append(pb.text(pb.per_match(d, "ny", "bas")) + " [" + ", ".join(f"{pb.per_match(d, 'ny', 'bas', s).mean():+.5f}" for s in core.STATS) + "]")
    return f"log loss {out[0]}, antal {out[1]}"


def variants(r):
    five = average(r, F)
    own = {n: np.log(pb.by_scope(r, F[n]) / five) for n in F}
    yield from ((n, {n: F[n]}, None) for n in ("138", "146", "151", "156", "166"))
    yield "138+146", {"snitt": average(r, ["138", "146"])}, None
    yield "138+146+151", {"snitt": average(r, ["138", "146", "151"])}, None
    yield "alla fem", {"snitt": five}, None
    yield "alla fem, egna vikter", F, None
    yield "alla fem, egna avvikelser", {"snitt": five}, {f"avvik {n}": (v, .1) for n, v in own.items()}


def save():
    """The average for every match, day and statistic, with its count loss against 135 and 137."""
    f = [pd.read_parquet(bench.DATA / f"forecasts/{F[n]}.parquet").set_index(bench.KEYS)[["h", "a"]] for n in CHOSEN]
    f = np.exp(pd.concat([np.log(x) for x in f], keys=CHOSEN).groupby(level=bench.KEYS).mean()).reset_index()
    f.to_parquet(bench.DATA / "forecasts/218_mean_138_146_151.parquet", index=False)
    for window in ("dev", "test"):
        bench.count_report(f, 218, "snitt av 138, 146 och 151", window=window)
    jobs, table = bench.load("jobs").query("kickoff and named"), bench.load("matches").set_index("match_key")
    d = f.merge(pd.read_parquet(bench.DATA / "forecasts/137_goal_odds.parquet")[[*bench.KEYS, "h", "a"]], on=bench.KEYS, suffixes=("", "_137")).merge(jobs[["match_key", "day", "start"]], on=["match_key", "day"])
    d = d.merge(bench.load("baseline").query("games >= 5")[bench.KEYS], on=bench.KEYS)
    for stat in core.STATS:
        x = d[(d.stat == stat) & (d.start >= bench.TEST[0])]
        y = [x.match_key.map(table[f"{side}_{stat}_ALL"]) for side in "ha"]
        loss = lambda h, a: (core.log_loss(y[0], h, bench.spread(stat)) + core.log_loss(y[1], a, bench.spread(stat))) / 2
        print(f"TEST mot 137 {bench.SHORT[stat]} ({len(x)}): {pb.text(loss(x.h, x.a) - loss(x.h_137, x.a_137))}")


if __name__ == "__main__":
    if "--save" in sys.argv:
        save()
        raise SystemExit
    if "--test" in sys.argv:
        for which in ("last", "first"):
            r = pb.prices(which)
            p = pb.model(r, {"snitt": average(r, CHOSEN)})
            p.to_parquet(pb.FOLDER / f"218_mean3_{which}.parquet", index=False)
            for n in ("138", "146"):
                old = pd.read_parquet(pb.FOLDER / f"216_{n}_{which}.parquet")
                print(f"{which} mot 216 med {n}: från april {against(p, old, which, pb.CUT)}\n      allt {against(p, old, which)}")
            for part in ("test", "all"):
                pb.score(p, which, "218", part, against=("kontroll", "135", "pris", "170", "171", "191"))
            bench.prob_report(p, 218, "snitt av tre i 216", which=which, quiet=True)
            print("  vikter", p.attrs["last"])
        print("prövade modeller", bench.looks())
        raise SystemExit
    for which in ("last", "first"):
        r = pb.prices(which)
        r = r[r.start < pb.CUT].reset_index(drop=True)
        done = {name: pb.model(r, f, extra=e) for name, f, e in variants(r)}
        for name, p in done.items():
            print(f"{which} {name}: mot 138 {against(p, done['138'], which)} | mot 146 {against(p, done['146'], which)}", flush=True)
        pb.score(done["alla fem"], which, "alla fem", "val", against=("kontroll", "170", "171", "191"))
