"""Can the expected tackles, throw-ins and goal kicks give a fair chance of over and under a line? Read only.

The forecast is `_next_counts` in teamprofiles/habits.py with its weights unchanged. Only the spread around it is fitted, on matches
before 2026-09-15, and checked on later ones. Goal kicks in Championship and Eredivisie are left out, as on the pages.
The same chances failed for fouls, offsides and yellow cards (test_match_counts.py); those are not tried again here.
Gate, set before the first run, on the later matches, for each statistic on its own:
  1. lower log loss of the count than the league mean with its own spread, z >= 3 with the match as the unit;
  2. lines from three below to three above the forecast: every tenth of the over chances with 150 rows or more at most 5 points off;
  3. the half line nearest the league mean: the over chance at most 5 points off in every fifth of the forecasts.
The count of both teams together was added, with the same gate, after the first run of the team counts.
Usage: python scripts/offline_v2/test_count_lines.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import UTC
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

import test_match_counts as counts  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.support.added_leagues import ADDED_LEAGUES  # noqa: E402
from ullebets_v2.teamprofiles.habits import NEXT_COUNTS, NOT_SHOWN  # noqa: E402

STATS = ("totalTackle", "throwIns", "goalKicks")


def judge(name: str, rows: np.ndarray, per_match: int) -> None:
    """rows: late, forecast, league mean, count."""
    early, late = rows[rows[:, 0] == 0], rows[rows[:, 0] == 1]
    spread, plain = counts.fit_spread(early[:, 1], early[:, 3]), counts.fit_spread(early[:, 2], early[:, 3])
    mean, level, real = late[:, 1], late[:, 2], late[:, 3]
    gain = (np.log(counts.chances(mean, spread, real)) - np.log(counts.chances(level, plain, real))).reshape(-1, per_match).sum(1)
    z = gain.mean() / gain.std(ddof=1) * np.sqrt(len(gain))
    lines = np.concatenate([np.floor(mean) + step for step in range(-3, 4)])
    chance = counts.above(np.tile(mean, 7), spread, lines)
    hit = np.tile(real, 7) > lines
    bands, worst = [], 0.0
    for low in np.arange(0, 1, .1):
        i = (chance >= low) & (chance < low + .1)
        if i.sum() >= 150:
            bands.append(f"{100 * chance[i].mean():.0f}/{100 * hit[i].mean():.0f}")
            worst = max(worst, 100 * abs(chance[i].mean() - hit[i].mean()))
    near = np.floor(level)
    fifths = [100 * ((real > near)[i].mean() - counts.above(mean, spread, near)[i].mean()) for i in np.array_split(np.argsort(mean), 5)]
    passed = z >= 3 and worst <= 5 and max(map(abs, fifths)) <= 5
    print(f"  {name}: spread {spread:.4f}, z {z:.2f}, mean forecast {mean.mean():.2f} real {real.mean():.2f}")
    print("    over chance/real by tenth " + " ".join(bands) + f", worst {worst:.1f}")
    print("    nearest line, points off by fifth " + " ".join(f"{x:+.1f}" for x in fifths) + f" | {'PASSED' if passed else 'failed'}")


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
        chosen = [m for m in matches if (stat, "home") in m and (stat, "away") in m and (m["league"], stat) not in NOT_SHOWN]
        counts.TRUST[stat] = NEXT_COUNTS[stat]
        data = counts.rows_for(chosen, stat)
        added = np.array([chosen[int(n)]["league"] in ADDED_LEAGUES for n in data[::2, 0]])
        print(f"{stat}: {int((data[:, 1] == 0).sum()) // 2} matches to fit, {int((data[:, 1] == 1).sum()) // 2} to check "
              f"({int((added & (data[::2, 1] == 1)).sum())} in the two new leagues)")
        mean = np.clip(data[:, 2:5].sum(1), 0.2, None)
        rows = np.column_stack([data[:, 1], mean, data[:, 2], data[:, 5]])
        judge("team", rows, 2)
        judge("both teams", np.column_stack([rows[::2, 0], (rows[::2] + rows[1::2])[:, 1:]]), 1)


if __name__ == "__main__":
    main()
