"""318. An alarm that says when to stop: the price no longer moves towards the forecast.

    run.sh scripts/research/e318_stop_alarm.py
"""
import numpy as np
import pandas as pd

import e279_stakes as e279
import e290_daily_proof as e290
import e323_proof_without_pull as e323
from ullebets_v2.ev_model.research import bench, mix, price_blend as pb

FALSE_AFTER, BLOCK = 1000, 20
USUAL, LIMIT = .432, 6.0  # what this script found: mean in normal months and the alarm limit (with the number corrected in 323)


def deficit(s, middle):
    """The alarm's own number after every match: what is missing compared with half of what a working model gives."""
    c, out = 0., np.empty(len(s))
    for i, x in enumerate(np.asarray(s, float)):
        c = out[i] = max(0., c + middle / 2 - x)
    return out


def runs(pool, middle, limit, rng, tries=500, longest=6000):
    """Matches until the alarm, in series drawn as blocks of matches in a row. pool: list of series."""
    c, done, t = np.zeros(tries), np.full(tries, np.inf), 0
    while t < longest and np.isinf(done).any():
        part = np.empty((tries, BLOCK))
        for i in range(tries):
            s = pool[rng.integers(len(pool))]
            j = rng.integers(len(s) - BLOCK + 1)
            part[i] = s[j:j + BLOCK]
        for x in part.T:
            t += 1
            c = np.maximum(0, c + middle / 2 - x)
            done[np.isinf(done) & (c > limit)] = t
    return done


def limit_for(pool, middle, seed=318):
    low, high = 0., 60 * float(np.std(pool[0]))
    for _ in range(14):
        x = (low + high) / 2
        r = runs(pool, middle, x, np.random.default_rng(seed), tries=300, longest=5 * FALSE_AFTER)
        mean = np.minimum(r, 5 * FALSE_AFTER).sum() / max(np.isfinite(r).sum(), 1)  # matches per alarm, censored runs counted
        low, high = (x, high) if mean < FALSE_AFTER else (low, x)
    return high


def describe(name, s, start, broken):
    normal = (start.reindex(s.index) < bench.SHIFT).to_numpy()
    pool, middle = [s.to_numpy()[normal]], float(s[normal].mean())
    limit = limit_for(pool, middle)
    print(f"{name}: snitt {middle:+.3f} i {normal.sum()} matcher i vanliga månader, gräns {limit:.3f}")
    c = deficit(s.to_numpy(), middle)
    print(f"   den riktiga serien: högst {c[normal].max():.3f} i vanliga månader, {c[~normal].max():.3f} från juli ({(~normal).sum()} matcher)")
    for label, fakes in broken.items():
        r = runs([f.to_numpy() for f in fakes], middle, limit, np.random.default_rng(1318))
        print(f"   {label}: larm i mitten efter {np.median(r):.0f} matcher, 90 % inom {np.quantile(r, .9, method='higher'):.0f}, inom 60 i {np.mean(r <= 60):.0%}")
    return middle, limit


if __name__ == "__main__":
    f = mix.read("218").reset_index()
    first = pb.prices("first")
    r = e323.rows({"218": f})  # the corrected number from 323: a dead model gives zero, not the pull of the first price
    s, start = e323.clean(r)
    rng = np.random.default_rng(318)
    keep = start.reindex(s.index) < bench.SHIFT
    dead, half = [], []
    for _ in range(40):
        q = r.assign(gap_x=e323.swapped(r, "218", rng, level=False))
        q["gap_half"] = (q.gap_218 + q.gap_x) / 2
        dead.append(e323.clean(q, "x")[0].reindex(s.index)[keep].dropna())
        half.append(e323.clean(q, "half")[0].reindex(s.index)[keep].dropna())
    describe("prisets rörelse", s, start, {"död modell": dead, "halvdöd modell": half})

    control = pb.model(first, {})["mean"].to_numpy()
    w, begin = e290.factors(first, pb.model(first, {"218": f})["mean"].to_numpy(), control)
    g = np.log(e290.careful(w))
    distance = pd.Series(np.log(pb.by_scope(first, f) / first.fair.to_numpy()), pd.MultiIndex.from_frame(first[["match_key", "stat", "scope"]]))
    keys, rng, dead = first.match_key.unique(), np.random.default_rng(2318), []
    for _ in range(6):
        swap = dict(zip(keys, np.roll(keys, rng.integers(30, len(keys) - 30))))
        fake = distance.reindex(pd.MultiIndex.from_arrays([first.match_key.map(swap), first.stat, first.scope])).to_numpy()
        w, _ = e290.factors(first, pb.model(first, {"218": np.exp(np.where(np.isfinite(fake), fake, 0.)) * first.fair.to_numpy()})["mean"].to_numpy(), control)
        x = np.log(e290.careful(w))
        dead.append(x[begin.reindex(x.index) < bench.SHIFT])
    describe("resultaten (vadet i 290)", g, begin, {"död modell": dead})

    b = e279.bets()
    rng, same = np.random.default_rng(3318), max(e279.together(b), .3)
    worlds = {n: e279.draw(b, rng, real, same=same) * b.odds.to_numpy() - 1 for n, real in (("allt sant", 1.), ("3/4 sant", .75), ("inget värde", 0.))}
    print("kassan, en enhet per spel:")
    for n in (25, 50, 100, 200):
        at = rng.integers(0, len(b) - n + 1, e279.DRAWS)
        total = {k: np.array([v[i, j:j + n].sum() for i, j in enumerate(at)]) for k, v in worlds.items()}
        line = np.quantile(total["3/4 sant"], .01)
        print(f"   efter {n} spel: i mitten {np.median(total['3/4 sant']):+.0f}, var tjugonde gång under {np.quantile(total['3/4 sant'], .05):+.0f}, var hundrade under {line:+.0f} (3/4 av värdet sant). Utan värde hamnar {np.mean(total['inget värde'] < line):.0%} under den gränsen")
