"""How matches end from each score and minute, all teams together. Read only, describes and does not forecast.

Matches whose goal events add up to the result, red cards included. Stoppage time of the first half counts as minute 45.
Prints home win / draw / away win and the number of matches, for frontend/src/domain/leads.ts.
Usage: python scripts/offline_v2/measure_leads.py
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

MINUTES = (15, 30, 45, 60, 75)


def main() -> None:
    _, incidents, results, _ = load(get_database(V2Config.from_env(ROOT)))
    count: dict = defaultdict(Counter)
    used, leagues = 0, Counter()
    for key, r in results.items():
        score = (r.get("home_score"), r.get("away_score"))
        goals = goals_of(incidents.get(key, []))
        if not incidents.get(key) or None in score or (sum(h for _, h in goals), sum(not h for _, h in goals)) != score:
            continue
        used += 1
        leagues[r["league_key"]] += 1
        end = "home" if score[0] > score[1] else "draw" if score[0] == score[1] else "away"
        for minute in MINUTES:
            lead = sum((1 if home else -1) for t, home in goals if t <= minute)
            count[minute, max(-2, min(2, lead))][end] += 1
    print(used, "matches", dict(leagues))
    print(json.dumps({m: {lead: [count[m, lead][e] for e in ("home", "draw", "away")] for lead in (2, 1, 0, -1, -2)} for m in MINUTES}))


if __name__ == "__main__":
    main()
