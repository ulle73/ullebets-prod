"""Is the site's goal count also fair before kick-off, for 1X2, over 2.5 goals and both teams to score? Read only.

Nothing is fitted here: goals before the match, late pace and grid are the ones test_live_goals.py chose on matches before 2026-09-15.
Matches with a red card stay in, because nobody knows about them before kick-off. The later matches were already used once, at minute
15 to 75, to check 1X2, so for 1X2 this is no fresh evidence; over 2.5 and both teams to score were never looked at.
Gate, set before the first run, on matches from 2026-09-15, for each of the three on its own:
  1. lower log loss than the same count with two average teams of the league, z >= 3 with the match as the unit;
  2. in every fifth of the forecasts at most 5 points off.
Usage: python scripts/offline_v2/test_goals_before.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_live_goals import before, chances, final, pace  # noqa: E402
from test_team_habits import SPLIT, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

MIX, TRUST, LATE = 0.8, 6, 0.6


def main() -> None:
    shots, _, results, _ = load(get_database(V2Config.from_env(ROOT)))
    results = {k: r for k, r in results.items() if r.get("home_score") is not None and r.get("away_score") is not None}
    order = sorted(results, key=lambda k: results[k]["start_time"])
    cut = SPLIT.replace(tzinfo=None) if results[order[0]]["start_time"].tzinfo is None else SPLIT
    share = pace(LATE)
    gains: dict[str, list] = {"1X2": [], "over 2.5": [], "both score": []}
    rows: dict[str, list] = {name: [] for name in gains}
    for key, (own, mean) in before(order, results, shots, MIX, TRUST).items():
        r = results[key]
        if r["start_time"] < cut:
            continue
        home, away = r["home_score"], r["away_score"]
        outcome = 0 if home > away else 1 if home == away else 2
        said = []
        for rate in (own, mean):
            grid = final((0, 0), 0, rate, share, (1, 1))
            goals = np.add.outer(np.arange(len(grid)), np.arange(len(grid)))
            said.append((chances(grid, (0, 0))[0], float(grid[goals > 2].sum()), float(grid[1:, 1:].sum())))
        gains["1X2"].append(np.log(said[0][0][outcome] / said[1][0][outcome]))
        rows["1X2"] += [(said[0][0][i], i == outcome) for i in range(3)]
        for at, name, hit in ((1, "over 2.5", home + away > 2), (2, "both score", home > 0 and away > 0)):
            gains[name].append(np.log(said[0][at] / said[1][at]) if hit else np.log((1 - said[0][at]) / (1 - said[1][at])))
            rows[name].append((said[0][at], hit))
    for name, gain in gains.items():
        each, table = np.array(gain), np.array(rows[name], float)
        z = each.mean() / each.std(ddof=1) * np.sqrt(len(each))
        fifths = [(100 * table[i, 0].mean(), 100 * table[i, 1].mean()) for i in np.array_split(np.argsort(table[:, 0]), 5)]
        worst = max(abs(a - b) for a, b in fifths)
        print(f"{name}: {len(each)} matches, z {z:.2f}, forecast {100 * table[:, 0].mean():.1f} real {100 * table[:, 1].mean():.1f}, fifths forecast/real "
              + " ".join(f"{a:.1f}/{b:.1f}" for a, b in fifths) + f", worst {worst:.1f} | {'PASSED' if z >= 3 and worst <= 5 else 'failed'}")


if __name__ == "__main__":
    main()
