"""Does a team that has shot a lot in the last ten minutes score, or shoot, more in the next ten? Read only.

Written before the numbers were seen.
  Moments  minute 15, 25, 35, 55, 65 and 75, for each team. Last: the ten minutes up to it. Next: the ten after it. No window goes over half-time.
           Added time counts as minute 45. Matches with a red card, a broken shot map or goals that do not add up are left out.
  Expected a Poisson count from the minute, the score (two down to two up) and both teams' strength before the match (goals and xG so far, and shots
           so far for the shots). Fitted on matches before 2026-09-15 with a number per shot in the last ten minutes, own and against, on top.
  Test     matches from 2026-09-15. Log score with the last ten minutes against without them, z by match. A second pair also holds the shots the
           team took earlier in the match, so that a team that is simply better today is not mistaken for a spell.
             TRUE  z >= 3 and the number has the expected sign
             NO    z < 3 and real over expected after three shots or more lies within 0.8 and 1.25 with its whole 95 % interval
             OPEN  anything else
  Shown    share that scored and shots taken in the next ten minutes after 0, 1, 2 and 3 or more shots, beside what was expected without them.
Not tested against live odds: they are not saved.
Usage: python scripts/offline_v2/test_pressure_spells.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_live_goals import RED, before  # noqa: E402
from test_team_habits import SPLIT, goals_of, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import MIN_MATCH_SHOTS  # noqa: E402

MOMENTS, MIX, TRUST = (15, 25, 35, 55, 65, 75), 0.8, 6
RNG = np.random.default_rng(1)


def fit(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    w = np.zeros(x.shape[1])
    w[0] = np.log(y.mean())
    for _ in range(40):
        mu = np.exp(np.clip(x @ w, -8, 4))
        w += np.linalg.solve((x * mu[:, None]).T @ x + 1e-3 * np.eye(len(w)), x.T @ (y - mu))
    return w


def score(mu: np.ndarray, y: np.ndarray) -> np.ndarray:
    return y * np.log(mu) - mu


def main() -> None:
    shots, incidents, results, _ = load(get_database(V2Config.from_env(ROOT)))
    results = {k: r for k, r in results.items() if r.get("home_score") is not None and r.get("away_score") is not None}
    order = sorted(results, key=lambda k: results[k]["start_time"])
    rates = before(order, results, shots, MIX, TRUST)
    cut = SPLIT.replace(tzinfo=None) if results[order[0]]["start_time"].tzinfo is None else SPLIT
    taken, allowed = defaultdict(list), defaultdict(list)
    rows = []
    for n, key in enumerate(order):
        r, found = results[key], shots.get(key, [])
        teams = (r["home_team_key"], r["away_team_key"])
        times = [sorted(min(int(s["time"]), 90) for s in found if s.get("isHome") is side) for side in (True, False)]
        if len(found) < MIN_MATCH_SHOTS:
            continue
        goals = goals_of(incidents.get(key, []))
        whole = (sum(h for _, h in goals), sum(not h for _, h in goals)) == (r["home_score"], r["away_score"])
        if whole and key in rates and not any(i.get("incidentClass") in RED for i in incidents[key]) and min(len(taken[t]) for t in teams) >= 5:
            for i in (0, 1):
                strength = [np.log(rates[key][0][i]), np.log(rates[key][0][1 - i]), np.log((np.mean(taken[teams[i]]) + np.mean(allowed[teams[1 - i]])) / 2)]
                for at, moment in enumerate(MOMENTS):
                    own = lambda low, high, side=i: sum(low < t <= high for t in times[side])  # noqa: E731
                    lead = max(-2, min(2, sum((1 if home == (i == 0) else -1) for t, home in goals if t <= moment)))
                    rows.append([n, r["start_time"] >= cut, own(moment, moment + 10), sum(moment < t <= moment + 10 and home == (i == 0) for t, home in goals),
                                 own(moment - 10, moment), own(moment - 10, moment, 1 - i), own(0, moment - 10) / (moment - 10) * 10,
                                 *strength, *[at == a for a in range(1, len(MOMENTS))], *[lead == v for v in (-2, -1, 1, 2)]])
        for i in (0, 1):
            taken[teams[i]].append(len(times[i]))
            allowed[teams[1 - i]].append(len(times[i]))
    d = np.array(rows, float)
    late, match = d[:, 1] == 1, d[:, 0]
    print(len(set(match[~late])), "earlier matches,", len(set(match[late])), "later")
    base = np.c_[np.ones(len(d)), d[:, 7:]]
    recent, earlier = np.minimum(d[:, 4:6], 5), d[:, 6:7]
    for name, y in (("goals", d[:, 3]), ("shots", d[:, 2])):
        said = {}
        for what, plain in (("over the match before", base), ("over the shots earlier too", np.c_[base, earlier])):
            full = np.c_[plain, recent]
            w0, w1 = fit(plain[~late], y[~late]), fit(full[~late], y[~late])
            mu0, mu1 = np.exp(plain @ w0), np.exp(full @ w1)
            gain = score(mu1, y) - score(mu0, y)
            each = np.array([gain[late & (match == m)].sum() for m in np.unique(match[late])])
            z = each.mean() / each.std(ddof=1) * np.sqrt(len(each))
            said[what] = mu0
            print(f"{name} {what}: per own shot x{np.exp(w1[-2]):.3f}, per shot against x{np.exp(w1[-1]):.3f}, later z {z:+.2f}")
        for period, use in (("earlier", ~late), ("later", late)):
            for low in range(4):
                i = use & ((d[:, 4] == low) if low < 3 else (d[:, 4] >= 3))
                keys, mu = np.unique(match[i]), said["over the match before"]
                sums = np.array([[y[i & (match == m)].sum(), mu[i & (match == m)].sum()] for m in keys])
                drawn = np.array([(lambda s: s[0] / s[1])(sums[RNG.integers(0, len(sums), len(sums))].sum(axis=0)) for _ in range(2000)])
                lo, hi = np.percentile(drawn, [2.5, 97.5])
                shown = f"{100 * (y[i] > 0).mean():.1f} % scored, expected {100 * (1 - np.exp(-mu[i])).mean():.1f} %" if name == "goals" else f"{y[i].mean():.2f} shots, expected {mu[i].mean():.2f}"
                print(f"  {period} after {low}{'+' if low == 3 else ' '} shots: {shown}, ratio {sums[:, 0].sum() / sums[:, 1].sum():.2f} [{lo:.2f}, {hi:.2f}], {i.sum()} moments")


if __name__ == "__main__":
    main()
