"""Does a first half with unusually many shots, corners or cards say anything about the second? Read only.

Written before the numbers were seen. One row is a match, both teams added. What is normal for the match comes from the other matches of the two
teams, before and after it, fitted within the league: half ~ league + a x home team's level + b x away team's level. So a first half is "many" when it
is many for these two teams, and what is left is the match itself.
  slope   how many more in the second half than normal for each one more than normal in the first
  FOLLOWS slope above 0, z 3 or more, and above 0 both before and after 2026-09-15
  BACK    the same below 0
  NO      the whole 95 % interval between -0.10 and +0.10
  OPEN    anything else
Nine numbers are looked at, hence z 3. z comes from drawing matches again.
Also printed: the fifth of the matches with most and with fewest in the first half against normal, and what the second half gave against normal.
Teams with 10 other matches or more. A missing half is the whole match minus the other half; a number the source leaves out altogether in a match with
shots is 0 for cards and offsides, and the match is dropped for the rest. Matches with a red card are kept: whoever watches does not know of one to come.
Descriptive: the odds during the match are not stored, so nothing here says that a bet pays.
Usage: python scripts/offline_v2/measure_half_carry.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src")]

from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

RNG = np.random.default_rng(1)
SPLIT = "2026-09-15"
STATS = ("totalShots", "shotsOnGoal", "cornerKicks", "goalKicks", "throwIns", "fouls", "totalTackle", "offsides", "yellowCards")
MAY_BE_ZERO = {"offsides", "yellowCards"}


def halves(counts: dict, stat: str) -> tuple[float, float] | None:
    out = [0.0, 0.0]
    for side in ("home", "away"):
        first, second, whole = (counts.get((stat, period, side)) for period in ("1ST", "2ND", "ALL"))
        if first is None and second is None and whole is None and stat in MAY_BE_ZERO:
            first = second = 0
        if first is None and None not in (second, whole):
            first = whole - second
        if second is None and None not in (first, whole):
            second = whole - first
        if first is None or second is None or min(first, second) < 0:
            return None
        out[0] += first
        out[1] += second
    return out[0], out[1]


def left_over(y: np.ndarray, league: np.ndarray, levels: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    x = np.column_stack([league == key for key in np.unique(league)] + [levels]).astype(float)
    normal = x @ np.linalg.lstsq(x, y, rcond=None)[0]
    return y - normal, normal


def slope(first: np.ndarray, second: np.ndarray) -> float:
    return float(first @ second / (first @ first))


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    matches = {r["match_key"]: r for r in database.fixtures_canonical.find({}, {"_id": 0, "match_key": 1, "league_key": 1, "home_team_key": 1,
                                                                                  "away_team_key": 1, "start_time": 1})}
    counts: dict[str, dict] = defaultdict(dict)
    for r in database.match_stats_canonical.find({"stat_key": {"$in": list(STATS)}, "scope": {"$in": ["home", "away"]}},
                                                 {"_id": 0, "match_key": 1, "stat_key": 1, "period": 1, "scope": 1, "actual_value": 1}):
        if isinstance(r["actual_value"], (int, float)):
            counts[r["match_key"]][r["stat_key"], r["period"], r["scope"]] = r["actual_value"]
    for stat in STATS:
        rows, dropped = [], 0
        for key, c in counts.items():
            m = matches.get(key)
            if not m or not m.get("home_team_key") or not m.get("away_team_key") or ("totalShots", "1ST", "home") not in c:
                continue
            pair = halves(c, stat)
            if pair is None:
                dropped += 1
                continue
            rows.append((m["league_key"], m["home_team_key"], m["away_team_key"], str(m["start_time"])[:10], *pair))
        total: dict[str, np.ndarray] = defaultdict(lambda: np.zeros(3))
        for _, home, away, _, first, second in rows:
            for team in (home, away):
                total[team] += (first, second, 1)
        keep = [r for r in rows if total[r[1]][2] > 10 and total[r[2]][2] > 10]
        league = np.array([r[0] for r in keep])
        day = np.array([r[3] for r in keep])
        got = np.array([r[4:] for r in keep], float)
        rest = []
        for half in (0, 1):
            levels = np.array([[(total[team][half] - r[4 + half]) / (total[team][2] - 1) for team in r[1:3]] for r in keep])
            rest.append(left_over(got[:, half], league, levels))
        (first, first_normal), (second, second_normal) = rest
        s = slope(first, second)
        drawn = np.array([slope(first[i], second[i]) for i in (RNG.integers(0, len(first), len(first)) for _ in range(2000))])
        low, high = np.percentile(drawn, [2.5, 97.5])
        z = s / drawn.std()
        early, late = slope(first[day < SPLIT], second[day < SPLIT]), slope(first[day >= SPLIT], second[day >= SPLIT])
        verdict = ("FOLLOWS" if z >= 3 and min(early, late) > 0 else "BACK" if z <= -3 and max(early, late) < 0
                   else "NO" if low > -0.10 and high < 0.10 else "OPEN")
        print(f"\n{stat}: {len(keep)} matches, {dropped} dropped, {len(set(league))} leagues | slope {s:+.3f} [{low:+.3f},{high:+.3f}] z {z:.1f} "
              f"| before {early:+.3f} after {late:+.3f} | {verdict}")
        edges = np.quantile(first, [0.2, 0.8])
        for name, picked in (("most", first >= edges[1]), ("fewest", first <= edges[0])):
            print(f"  {name:6} {picked.sum()} matches | first {got[picked, 0].mean():.2f}, normal {first_normal[picked].mean():.2f} "
                  f"| second {got[picked, 1].mean():.2f}, normal {second_normal[picked].mean():.2f}")
    print(Counter(league))


if __name__ == "__main__":
    main()
