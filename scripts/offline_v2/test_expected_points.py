"""Do the points a team's chances were worth say more about its next match than the points it got? Read-only.

Each match gives expected points from its xG: goals of both teams drawn as Poisson counts with the xG as mean. For every
match both teams' mean points over their last 5 to 15 matches are compared, once with real and once with expected points.
The gap between the teams foretells the real point gap, with home advantage and slope fitted before 2026-09-15.
Gate, set before the first run, on later matches: expected points must have a lower squared error than real points with
z >= 2, and a positive slope both before and after. Below that only the plain table is shown.
"""
from __future__ import annotations

from collections import defaultdict, deque
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from scipy.stats import poisson

from ullebets_v2.config import V2Config
from ullebets_v2.storage.mongo import get_database

SPLIT = datetime(2026, 9, 15, tzinfo=UTC)
GOALS = np.arange(13)


def expected_points(home: float, away: float) -> tuple[float, float]:
    grid = np.outer(poisson.pmf(GOALS, max(home, 0.01)), poisson.pmf(GOALS, max(away, 0.01)))
    draw = np.trace(grid)
    return 3 * np.tril(grid, -1).sum() + draw, 3 * np.triu(grid, 1).sum() + draw


def main() -> None:
    database = get_database(V2Config.from_env(Path(__file__).resolve().parents[2]))
    results = [r for r in database.match_results_canonical.find({"home_score": {"$ne": None}}, {"_id": 0}) if r.get("start_time") and r.get("home_team_key")]
    results.sort(key=lambda r: r["start_time"])
    xg: dict = defaultdict(dict)
    for r in database.match_stats_canonical.find({"match_key": {"$in": [r["match_key"] for r in results]}, "stat_key": "expectedGoals", "period": "ALL",
                                                  "scope": {"$in": ["home", "away"]}}, {"_id": 0, "match_key": 1, "scope": 1, "actual_value": 1}):
        xg[r["match_key"]][r["scope"]] = r["actual_value"]
    past = defaultdict(lambda: deque(maxlen=15))
    rows = []
    for r in results:
        found = xg.get(r["match_key"], {})
        if len(found) < 2:
            continue
        gap = r["home_score"] - r["away_score"]
        real = (3, 0) if gap > 0 else (0, 3) if gap < 0 else (1, 1)
        worth = expected_points(found["home"], found["away"])
        home, away = past[r["home_team_key"]], past[r["away_team_key"]]
        if min(len(home), len(away)) >= 5:
            h, a = np.mean(home, axis=0), np.mean(away, axis=0)
            rows.append((r["start_time"].replace(tzinfo=UTC) >= SPLIT, h[0] - a[0], h[1] - a[1], real[0] - real[1]))
        home.append((real[0], worth[0]))
        away.append((real[1], worth[1]))
    late, points, worth, y = (np.array(c, float) for c in zip(*rows))
    late = late > 0
    print(f"{(~late).sum()} matches to fit, {late.sum()} to check")
    errors = {}
    for name, x in (("points", points), ("expected", worth)):
        slope, level = np.polyfit(x[~late], y[~late], 1)
        errors[name] = (y[late] - level - slope * x[late]) ** 2
        print(f"{name:8} slope before {slope:.3f}, after {np.polyfit(x[late], y[late], 1)[0]:.3f}, error {errors[name].mean():.4f}, correlation after {np.corrcoef(x[late], y[late])[0, 1]:.3f}")
    gain = errors["points"] - errors["expected"]
    z = gain.mean() / gain.std(ddof=1) * np.sqrt(len(gain))
    ok = z >= 2 and all(np.polyfit(worth[i], y[i], 1)[0] > 0 for i in (late, ~late))
    print(f"gain {gain.mean():+.4f}, z {z:+.2f}: {'PASSED' if ok else 'failed'}")


if __name__ == "__main__":
    main()
