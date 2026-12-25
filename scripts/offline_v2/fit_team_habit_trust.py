"""How many matches does it take before a team's own mean weighs as much as the league? Read-only.

For the statistics that passed test_more_team_habits.py. The number is chosen on matches before 2026-09-15 and checked on
later ones: the pulled mean must beat the league mean at the venue with z >= 3, and be at least as good as the raw mean.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import UTC
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_team_habits import SPLIT  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

STATS = ("totalShots", "shotsOnGoal", "expectedGoals", "bigChanceCreated", "cornerKicks", "ballPossession")
CHOICES = (2, 3, 5, 7, 10, 14, 20, 30, 45, 70)


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    results = sorted((r for r in database.match_results_canonical.find({}, {"_id": 0}) if r.get("home_team_key") and r.get("start_time")),
                     key=lambda r: r["start_time"])
    values = {(r["match_key"], r["stat_key"], r["scope"]): float(r["actual_value"]) for r in database.match_stats_canonical.find(
        {"stat_key": {"$in": list(STATS)}, "period": "ALL", "scope": {"$in": ["home", "away"]}},
        {"_id": 0, "match_key": 1, "stat_key": 1, "scope": 1, "actual_value": 1}) if r["actual_value"] is not None}
    for stat in STATS:
        for whose in ("for", "against"):
            league, team, data = defaultdict(lambda: [0.0, 0]), defaultdict(lambda: [0.0, 0]), []
            for r in results:
                pair = [values.get((r["match_key"], stat, side)) for side in ("home", "away")]
                if None in pair:
                    continue
                start = r["start_time"] if r["start_time"].tzinfo else r["start_time"].replace(tzinfo=UTC)
                for side, other, value in (("home", "away", pair[0]), ("away", "home", pair[1])):
                    level, past = league[r["league_key"], side], team[r[f"{side if whose == 'for' else other}_team_key"]]
                    if level[1] >= 40 and past[1] >= 5:
                        data.append((past[0], past[1], value - level[0] / level[1], start >= SPLIT))
                    if level[1]:
                        past[0] += value - level[0] / level[1]
                        past[1] += 1
                    level[0] += value
                    level[1] += 1
            total, count, real, late = (np.array(x, float) for x in zip(*data))
            late = late > 0
            loss = lambda keep, use: ((real[use] - total[use] / (count[use] + keep)) ** 2)
            best = min(CHOICES, key=lambda keep: loss(keep, ~late).mean())
            gain = real[late] ** 2 - loss(best, late)
            raw = loss(0, late).mean() - loss(best, late).mean()
            z = gain.mean() / gain.std() * np.sqrt(late.sum())
            print(f"{'PASS' if z >= 3 and raw >= 0 else 'fail'} {stat}:{whose:8} trust {best:3} | later matches {late.sum()}, error {100 * gain.mean() / (real[late] ** 2).mean():.1f} % lower than league, z {z:.1f}, better than raw mean {raw >= 0}")


if __name__ == "__main__":
    main()
