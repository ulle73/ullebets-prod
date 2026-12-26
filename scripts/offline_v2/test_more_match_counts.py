"""Can tackles, throw-ins, goal kicks and saves be foretold like fouls and offsides on the match page? Read only.

Same forecast as `_next_counts` in teamprofiles/habits.py: league mean at the venue + the team's own gap + the gap its opponent
draws, each pulled toward the league. How hard to pull is chosen before 2026-09-15, everything is checked on later matches only.
Only the count is judged, no over chances, because those failed for fouls, offsides and cards.
Gate, set before the first run, for each statistic on the later matches:
  1. lower squared error than the league mean, z >= 3 with the match as the unit;
  2. in every fifth of the forecasts the mean count is at most 6 % or two standard errors off, whichever is larger.
Usage: python scripts/offline_v2/test_more_match_counts.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import UTC
from itertools import product
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

import test_match_counts as counts  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

STATS = ("totalTackle", "throwIns", "goalKicks", "goalkeeperSaves")
TRUSTS = (3, 5, 7, 10, 14, 20, 30, 45)


def gain(data: np.ndarray) -> np.ndarray:
    """Less squared error than the league mean, one number per match."""
    level, real = data[:, 2], data[:, 5]
    return ((real - level) ** 2 - (real - level - data[:, 3] - data[:, 4]) ** 2).reshape(-1, 2).sum(1)


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    found: dict[str, dict] = defaultdict(dict)
    for r in database.match_stats_canonical.find({"stat_key": {"$in": list(STATS)}, "period": "ALL", "scope": {"$in": ["home", "away"]}},
                                                 {"_id": 0, "match_key": 1, "stat_key": 1, "scope": 1, "actual_value": 1}):
        if r["actual_value"] is not None:
            found[r["match_key"]][r["stat_key"], r["scope"]] = float(r["actual_value"])
    fields = {"_id": 0, "match_key": 1, "league_key": 1, "home_team_key": 1, "away_team_key": 1, "start_time": 1}
    matches = sorted(({"league": r["league_key"], "home": r["home_team_key"], "away": r["away_team_key"],
                       "start": r["start_time"].replace(tzinfo=r["start_time"].tzinfo or UTC), **found[r["match_key"]]}
                      for r in database.match_results_canonical.find({}, fields)
                      if r.get("start_time") and r.get("home_team_key") and r["match_key"] in found), key=lambda m: m["start"])
    for stat in STATS:
        chosen = [m for m in matches if (stat, "home") in m and (stat, "away") in m]
        best = None
        for trust in product(TRUSTS, TRUSTS):
            counts.TRUST[stat] = trust
            data = counts.rows_for(chosen, stat)
            score = gain(data[data[:, 1] == 0]).mean()
            if best is None or score > best[0]:
                best = (score, trust, data)
        _, trust, data = best
        late = data[data[:, 1] == 1]
        each = gain(late)
        z = each.mean() / each.std(ddof=1) * np.sqrt(len(each))
        mean, real = late[:, 2:5].sum(1), late[:, 5]
        fifths, fits = [], True
        for i in np.array_split(np.argsort(mean), 5):
            off, error = real[i].mean() - mean[i].mean(), real[i].std(ddof=1) / np.sqrt(len(i))
            fits &= bool(abs(off) <= max(.06 * mean[i].mean(), 2 * error))
            fifths.append(f"{mean[i].mean():.2f}/{real[i].mean():.2f}")
        share = 1 - ((real - mean) ** 2).sum() / ((real - late[:, 2]) ** 2).sum()
        print(f"{stat}: trust {trust}, {(data[:, 1] == 0).sum() // 2} matches to fit, {len(each)} to check, z {z:.2f}, "
              f"{100 * share:.1f} % less squared error, fifths forecast/real {' '.join(fifths)} | {'PASSED' if z >= 3 and fits else 'failed'}")


if __name__ == "__main__":
    main()
