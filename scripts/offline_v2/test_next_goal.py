"""Can the live panel say who scores the next goal in one match? Read only.

test_live_goals.py rejected a team based chance of "at least one more goal", so that part is not used. Here the chance of no more goal is
the share among all teams at that minute, and only who scores comes from the teams: home goals before the match over both teams' goals.
Shares are read at minute 15, 30, 45, 60 and 75 on matches before 2026-09-15, with straight lines between. Team strength uses the numbers
fixed in test_live_goals.py (xG share 0.8, trust 6). Matches with a red card are left out.
Checked on matches from 2026-09-15 at every fifth minute from 15 to 75. They were also used for the live 1X2 test, so they are not fresh.

Gate, written before the first run. Shown only if both hold:
  1. lower log loss than the all-teams table of measure_next_goal.py (minute and score, earlier matches), z >= 3 with the match as the unit;
  2. every tenth of the forecasts with 150 rows or more at most 5 points off.
Usage: python scripts/offline_v2/test_next_goal.py
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_live_goals import MINUTES, RED, before, by_match  # noqa: E402
from test_team_habits import SPLIT, goals_of, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

MIX, TRUST = 0.8, 6


def next_goal(goals: list, minute: int) -> int:
    """0 home, 1 no more goal, 2 away."""
    coming = [home for t, home in goals if t > minute]
    return 1 if not coming else 0 if coming[0] else 2


def lead_at(goals: list, minute: int) -> int:
    return max(-2, min(2, sum((1 if home else -1) for t, home in goals if t <= minute)))


def main() -> None:
    shots, incidents, results, _ = load(get_database(V2Config.from_env(ROOT)))
    results = {k: r for k, r in results.items() if r.get("home_score") is not None and r.get("away_score") is not None}
    order = sorted(results, key=lambda k: results[k]["start_time"])
    paths = {}
    for key in order:
        if key in incidents and not any(i.get("incidentClass") in RED for i in incidents[key]):
            goals = goals_of(incidents[key])
            if (sum(h for _, h in goals), sum(not h for _, h in goals)) == (results[key]["home_score"], results[key]["away_score"]):
                paths[key] = goals
    cut = SPLIT.replace(tzinfo=None) if results[order[0]]["start_time"].tzinfo is None else SPLIT
    early = [k for k in paths if results[k]["start_time"] < cut]
    rates = before(order, results, shots, MIX, TRUST)
    later = [k for k in paths if k in rates and results[k]["start_time"] >= cut]

    none = [float(np.mean([next_goal(paths[k], m) == 1 for k in early])) for m in MINUTES]
    table = {}
    for minute in MINUTES:
        for lead in range(-2, 3):
            seen = np.array([sum(next_goal(paths[k], minute) == end for k in early if lead_at(paths[k], minute) == lead) for end in range(3)], float)
            whole = np.array([sum(next_goal(paths[k], minute) == end for k in early) for end in range(3)], float)
            table[minute, lead] = (seen + 20 * whole / whole.sum()) / (seen.sum() + 20)
    print(len(early), "earlier matches,", len(later), "later. No more goal at", dict(zip(MINUTES, np.round(none, 4).tolist())))

    gain, rows = defaultdict(list), []
    for key in later:
        (home, away), _ = rates[key]
        for minute in range(15, 76, 5):
            end, lead = next_goal(paths[key], minute), lead_at(paths[key], minute)
            left = float(np.interp(minute, MINUTES, none))
            p = np.array([(1 - left) * home / (home + away), left, (1 - left) * away / (home + away)])
            plain = np.array([np.interp(minute, MINUTES, [table[m, lead][i] for m in MINUTES]) for i in range(3)])
            gain[key].append(float(np.log(p[end] / plain[end])))
            rows += [(p[i], i == end, minute, i) for i in range(3)]
    data, worst, bands = np.array(rows, float), 0.0, []
    for low in np.arange(0, 1, .1):
        i = (data[:, 0] >= low) & (data[:, 0] < low + .1)
        if i.sum() >= 150:
            said, real = 100 * data[i, 0].mean(), 100 * data[i, 1].mean()
            bands.append((round(said, 1), round(real, 1), int(i.sum())))
            worst = max(worst, abs(said - real))
    print("forecast, real, rows", json.dumps(bands))
    for i, name in enumerate(("home", "none", "away")):
        print(" ", name, {m: (round(100 * data[(data[:, 2] == m) & (data[:, 3] == i), 0].mean(), 1), round(100 * data[(data[:, 2] == m) & (data[:, 3] == i), 1].mean(), 1)) for m in MINUTES})
    z = by_match(gain)
    print("PASSED" if z >= 3 and worst <= 5 else "FAILED", f"z {z:.2f}, worst band {worst:.1f}")


if __name__ == "__main__":
    main()
