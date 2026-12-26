"""Does Unibet's line for shots on target trust a team's accuracy too much? Read only.

Accuracy hardly lasts (test_shot_outcomes.py). If the line follows it anyway, teams that have hit the goal often go under and the others over.
Written before the numbers were seen:
  Accuracy  the team's shots on target of 100 shots above the league at that venue, from all earlier matches, at least five. Tried twice: for the
            team's own shots, and for the shots its opponent has let through.
  Line      the last price before kickoff nearest an even chance, one per team and match (load in test_team_lines.py). There is no under price, so one
            margin from all lines makes price and result equal on average.
  MISSED    |z| >= 3 and the same sign before and after the middle match
  OPEN      anything else, with the interval shown, in points per ten points of accuracy
Beside it the return of 100 kr on over for the fifth with the lowest accuracy. A profit is claimed only with z >= 3 and plus in both halves.
Usage: python scripts/offline_v2/test_accuracy_lines.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import UTC
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_team_lines import load, slope  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

LEAST = 5


def earlier_accuracy(database) -> dict:
    """Per match and team: own accuracy and the accuracy it has allowed, in points of 100 above the league, before kickoff."""
    results = {r["match_key"]: r for r in database.match_results_canonical.find({}, {"_id": 0}) if r.get("home_team_key") and r.get("start_time")}
    stats: dict = defaultdict(dict)
    for r in database.match_stats_canonical.find({"scope": {"$in": ["home", "away"]}, "period": "ALL", "stat_key": {"$in": ["totalShots", "shotsOnGoal"]}},
                                                 {"_id": 0, "match_key": 1, "stat_key": 1, "scope": 1, "actual_value": 1}):
        if r["actual_value"] is not None and r["match_key"] in results:
            stats[r["match_key"]][r["stat_key"], r["scope"]] = float(r["actual_value"])
    when = {k: (r["start_time"] if r["start_time"].tzinfo else r["start_time"].replace(tzinfo=UTC)) for k, r in results.items()}
    league, past, found = defaultdict(lambda: [0.0, 0.0]), defaultdict(lambda: [0.0, 0.0, 0]), {}
    for key in sorted(stats, key=when.get):
        r = results[key]
        teams = {side: r[f"{side}_team_key"] for side in ("home", "away")}
        for team in teams.values():
            found[key, team] = {whose: 100 * past[team, whose][0] / past[team, whose][1] if past[team, whose][2] >= LEAST else None for whose in ("own", "allowed")}
        for side, other in (("home", "away"), ("away", "home")):
            shots, hits = stats[key].get(("totalShots", side)), stats[key].get(("shotsOnGoal", side))
            if not shots or hits is None:
                continue
            level = league[r["league_key"], side]
            if level[1]:
                for name in ((teams[side], "own"), (teams[other], "allowed")):
                    past[name][0] += hits - shots * level[0] / level[1]
                    past[name][1] += shots
                    past[name][2] += 1
            level[0] += hits
            level[1] += shots
    return found


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    accuracy = earlier_accuracy(database)
    rows = [r for r in load(database) if r["stat"] == "shotsOnGoal"]
    margin = sum(r["hit"] for r in rows) / sum(r["over"] for r in rows)
    print(len(rows), "lines in", len({r["match"] for r in rows}), "matches,", rows[0]["start"], "to", rows[-1]["start"])
    for whose, side in (("own", "team"), ("allowed", "opponent")):
        use = [(r, accuracy.get((r["match"], r[side]), {}).get(whose)) for r in rows]
        use = [(r, x) for r, x in use if x is not None]
        mean = float(np.mean([x for _, x in use]))
        pairs = [(r["match"], (x - mean) / 10, r["hit"] - r["over"] * margin) for r, x in use]
        half = len(pairs) // 2
        (b, z), (first, _), (second, _) = slope(pairs), slope(pairs[:half]), slope(pairs[half:])
        width = 1.96 * abs(b / z) if z else float("nan")
        # How far the line itself follows accuracy: its level against the league's mean line.
        follows = float(np.corrcoef([x for _, x in use], [r["line"] for r, _ in use])[0, 1])
        print(f"{whose}: {len(use)} lines, {100 * b:+.1f} points [{100 * (b - width):+.1f}, {100 * (b + width):+.1f}], z {z:+.2f}, halves {100 * first:+.1f} "
              f"{100 * second:+.1f}, line and accuracy r {follows:+.2f} -> {'MISSED' if abs(z) >= 3 and first * second > 0 else 'OPEN'}")
        cut = float(np.quantile([x for _, x in use], 0.2))
        back = 100 * np.array([r["odds"][0] * r["hit"] for r, x in use if x <= cut])
        error, middle = back.std(ddof=1) / np.sqrt(len(back)), len(back) // 2
        parts = back[:middle].mean(), back[middle:].mean()
        everyone = 100 * float(np.mean([r["odds"][0] * r["hit"] for r, _ in use]))
        print(f"   over, lowest fifth: {back.mean():.0f} kr back of 100 [{back.mean() - 1.96 * error:.0f}, {back.mean() + 1.96 * error:.0f}], halves {parts[0]:.0f} {parts[1]:.0f}, "
              f"{len(back)} bets, all teams {everyone:.0f} ->", "PROFIT" if back.mean() - 100 >= 3 * error and min(parts) > 100 else "no profit shown")


if __name__ == "__main__":
    main()
