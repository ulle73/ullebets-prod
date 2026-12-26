"""Do Unibet's team lines miss what a clear favourite gets more and less of? Read only.

Written before the numbers were seen. That favourites get more shots and corners and fewer cards is known (measure_favourite_counts.py).
  Matches  one team expected to score at least 0.69 more goals than the other, from earlier matches only, the same as on the site.
  Line     the last price before kickoff nearest an even chance, per team (load in test_team_lines.py). Both teams must have one.
  Miss     over (1) or under (0) minus the chance in the price without margin; for shots, shots on target and offsides there is no under price and one
           margin per statistic, from all matches, makes price and result equal on average.
  Gap      the miss for the favourite less the miss for its opponent, one number per match.
  Blind    the same gap had Unibet set every line to the league's middle count at that venue and called it even: what there was to know.
  MISSED      z >= 3 and the same sign before and after the middle match
  PRICED IN   not missed, the blind gap has z >= 3, and the 95 % interval of the gap leaves out half of the blind gap
  OPEN        anything else
Beside it the return of 100 kr on the side the favourite pattern points to, each team once. A profit is claimed only with z >= 3 and plus in both halves.
Usage: python scripts/offline_v2/test_favourite_lines.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from measure_favourite_counts import LIMIT  # noqa: E402
from test_live_goals import before  # noqa: E402
from test_team_habits import load as load_shots  # noqa: E402
from test_team_lines import load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

# the side the pattern points to: the favourite over (+1) or under (-1), the opponent the other way
POINTS = {"totalShots": 1, "shotsOnGoal": 1, "cornerKicks": 1, "yellowCards": -1, "offsides": 1}


def z(x: np.ndarray) -> tuple[float, float]:
    return float(x.mean()), float(x.std(ddof=1) / np.sqrt(len(x)))


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    shots, _, results, _ = load_shots(database)
    results = {k: r for k, r in results.items() if r.get("home_score") is not None and r.get("away_score") is not None}
    strength = before(sorted(results, key=lambda k: results[k]["start_time"]), results, shots, 0.8, 6)
    rows = [r for r in load(database) if r["match"] in results]
    middle = defaultdict(list)
    for r in rows:
        r["home"] = r["team"] == results[r["match"]]["home_team_key"]
        r["place"] = results[r["match"]]["league_key"], r["stat"], r["home"]
        middle[r["place"]].append(r["actual"])
    print(len({r["match"] for r in rows}), "matches with a line,", rows[0]["start"], "to", rows[-1]["start"])
    for stat, sign in POINTS.items():
        use = [r for r in rows if r["stat"] == stat]
        margin = 1 if stat in ("cornerKicks", "yellowCards") else sum(r["hit"] for r in use) / sum(r["over"] for r in use)
        pairs = defaultdict(dict)
        for r in use:
            if r["match"] in strength:
                gap = strength[r["match"]][0][0] - strength[r["match"]][0][1]
                if abs(gap) >= LIMIT:
                    pairs[r["match"]]["favourite" if (gap > 0) == r["home"] else "other"] = r
        both = sorted((p for p in pairs.values() if len(p) == 2), key=lambda p: p["favourite"]["start"])
        if len(both) < 60:
            print(f"{stat}: {len(both)} matches with both lines, fewer than 60: OPEN")
            continue
        miss = np.array([[p[t]["hit"] - p[t]["over"] * margin for t in ("favourite", "other")] for p in both])
        blind = np.array([sum(d * float(np.mean(np.array(middle[p[t]["place"]]) < p[t]["actual"]) + np.mean(np.array(middle[p[t]["place"]]) == p[t]["actual"]) / 2)
                              for t, d in (("favourite", 1), ("other", -1))) for p in both])
        gap = miss[:, 0] - miss[:, 1]
        (m, se), (known, known_se) = z(gap), z(blind)
        half = len(gap) // 2
        halves = gap[:half].mean(), gap[half:].mean()
        low, high = m - 1.96 * se, m + 1.96 * se
        out = low > known / 2 or high < known / 2
        verdict = "MISSED" if abs(m) >= 3 * se and halves[0] * halves[1] > 0 else "PRICED IN" if abs(known) >= 3 * known_se and out else "OPEN"
        lines = [np.mean([p[t]["over"] * margin for p in both]) for t in ("favourite", "other")]
        print(f"{stat}: {len(both)} matches; gap {100 * m:+.1f} points [{100 * low:+.1f}, {100 * high:+.1f}], z {m / se:+.2f}, halves {100 * halves[0]:+.1f} {100 * halves[1]:+.1f}; "
              f"blind {100 * known:+.1f} (z {known / known_se:+.1f}); favourite {100 * miss[:, 0].mean():+.1f}, other {100 * miss[:, 1].mean():+.1f}; "
              f"priced over {100 * lines[0]:.0f} / {100 * lines[1]:.0f} % -> {verdict}")
        print("   Unibet's line, and what it was:", *(f"{t} {np.mean([p[t]['line'] for p in both]):.1f} / {np.mean([p[t]['actual'] for p in both]):.1f}" for t in ("favourite", "other")))
        for t, side in (("favourite", sign), ("other", -sign)):
            back = [(p[t]["odds"][0] * p[t]["hit"] if side > 0 else p[t]["odds"][1] * (not p[t]["hit"])) for p in both if p[t]["odds"][0 if side > 0 else 1]]
            if len(back) < 60:
                print(f"   {t} {'over' if side > 0 else 'under'}: Unibet sells none")
                continue
            back = 100 * np.array(back)
            (r, rse), cut = z(back), len(back) // 2
            parts = back[:cut].mean(), back[cut:].mean()
            print(f"   {t} {'over' if side > 0 else 'under'}: back of 100 kr {r:.1f} [{r - 1.96 * rse:.0f}, {r + 1.96 * rse:.0f}], halves {parts[0]:.0f} {parts[1]:.0f}, {len(back)} bets ->",
                  "PROFIT" if r - 100 >= 3 * rse and min(parts) > 100 else "no profit shown")


if __name__ == "__main__":
    main()
