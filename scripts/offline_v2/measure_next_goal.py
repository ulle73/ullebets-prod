"""Who scores the next goal from each score and minute, all teams together. Read only, describes and does not forecast.

Same matches as measure_leads.py: goal events that add up to the result, red cards included.
Prints home / no more goal / away and the number of matches, for frontend/src/domain/leads.ts.

Gate, written before the first run: the shares are shown only if they hold over time. Matches before 2026-09-15 are compared with later
ones in every cell with at least 80 matches on both sides. At most one share in ten may differ by more than two standard errors, and
none by more than three. Fails: nothing is shown.
Usage: python scripts/offline_v2/measure_next_goal.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_team_habits import goals_of, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

MINUTES, LEADS, NEXT = (15, 30, 45, 60, 75), (2, 1, 0, -1, -2), ("home", "none", "away")
SPLIT, FEWEST = "2026-09-15", 80


def main() -> None:
    _, incidents, results, _ = load(get_database(V2Config.from_env(ROOT)))
    count: dict = defaultdict(Counter)
    parts: dict = defaultdict(Counter)
    used = same = 0
    for key, r in results.items():
        score = (r.get("home_score"), r.get("away_score"))
        goals = sorted(goals_of(incidents.get(key, [])), key=lambda goal: goal[0])
        if not incidents.get(key) or None in score or (sum(h for _, h in goals), sum(not h for _, h in goals)) != score:
            continue
        used += 1
        late = str(r["start_time"])[:10] >= SPLIT
        for minute in MINUTES:
            lead = max(-2, min(2, sum((1 if home else -1) for t, home in goals if t <= minute)))
            coming = [goal for goal in goals if goal[0] > minute]
            same += len(coming) > 1 and coming[0][0] == coming[1][0] and coming[0][1] != coming[1][1]
            end = "none" if not coming else "home" if coming[0][1] else "away"
            count[minute, lead][end] += 1
            parts[minute, lead, late][end] += 1
    print(used, "matches; next goal unclear, both teams in the same minute:", same)
    distances = []
    for minute in MINUTES:
        for lead in LEADS:
            a, b = parts[minute, lead, False], parts[minute, lead, True]
            n, m = a.total(), b.total()
            if min(n, m) < FEWEST:
                continue
            for end in NEXT:
                p = (a[end] + b[end]) / (n + m)
                distances.append(((b[end] / m - a[end] / n) / (p * (1 - p) * (1 / n + 1 / m)) ** 0.5, minute, lead, end))
    over = [row for row in distances if abs(row[0]) > 2]
    print(len(distances), "shares compared,", len(over), "over two, largest", max(distances, key=lambda row: abs(row[0])))
    print("PASSED" if len(over) <= len(distances) / 10 and not any(abs(row[0]) > 3 for row in distances) else "FAILED")
    print(json.dumps({m: {lead: [count[m, lead][e] for e in NEXT] for lead in LEADS} for m in MINUTES}))


if __name__ == "__main__":
    main()
