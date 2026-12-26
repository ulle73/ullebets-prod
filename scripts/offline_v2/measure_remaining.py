"""How much of a match is left at a given minute: goals, shots, shots on goal and yellow cards. Read only, describes, no forecast.

All played matches with usable events, red cards included, all scores and teams together. Goals come from matches whose goal events add up to
the result, shots from matches with a shot map, cards to players from matches where they add up to the stored statistic. For half-time also corners, fouls,
offsides and throw-ins from the statistics per half. Stoppage time belongs to its half.

Rule, written before the first run: a number is shown only if the share that is left differs by at most 3 percentage points between matches
before 2026-09-15 and later ones.
Usage: python scripts/offline_v2/measure_remaining.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_team_habits import ON_TARGET, SPLIT, goals_of, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import MIN_MATCH_SHOTS  # noqa: E402

MINUTES = (15, 30, 45, 60, 75)
HALVES = ("cornerKicks", "fouls", "offsides", "throwIns")


def show(name: str, minute: int, rows: list[tuple[bool, float, float]]) -> None:
    t = np.array(rows, float)
    share = t[:, 1].sum() / t[:, 2].sum()
    half = [t[t[:, 0] == part, 1].sum() / t[t[:, 0] == part, 2].sum() for part in (0, 1)]
    print(f"{name} left at {minute}: {t[:, 1].mean():.2f} of {t[:, 2].mean():.2f}, {100 * share:.1f} %, none left in {100 * (t[:, 1] == 0).mean():.1f} %, "
          f"before {100 * half[0]:.1f}, after {100 * half[1]:.1f}, matches {len(t)}", "" if abs(half[0] - half[1]) <= .03 else "NOT SHOWN")


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    shots, incidents, results, stats = load(database)
    halves: dict = defaultdict(dict)
    for r in database.match_stats_canonical.find({"stat_key": {"$in": list(HALVES)}, "scope": {"$in": ["home", "away"]}, "period": {"$in": ["1ST", "2ND"]}},
                                                 {"_id": 0, "match_key": 1, "stat_key": 1, "scope": 1, "period": 1, "actual_value": 1}):
        if r["actual_value"] is not None:
            halves[r["match_key"], r["stat_key"]][r["period"], r["scope"]] = r["actual_value"]
    rows = defaultdict(list)
    for key, r in results.items():
        late, events = r["start_time"] >= SPLIT, incidents.get(key, [])
        times: dict[str, list[int]] = {}
        goals = goals_of(events)
        if events and (sum(h for _, h in goals), sum(not h for _, h in goals)) == (r.get("home_score"), r.get("away_score")):
            times["goals"] = [t for t, _ in goals]
        taken = shots.get(key, [])
        if len(taken) >= MIN_MATCH_SHOTS:
            times["shots"], times["shots on goal"] = [s["time"] for s in taken], [s["time"] for s in taken if s.get("shotType") in ON_TARGET]
        real = [stats[key].get(("yellowCards", "ALL", side)) for side in ("home", "away")]
        if events and (None not in real or (real == [None, None] and ("cornerKicks", "ALL", "home") in stats[key])):
            cards = [i["time"] for i in events if i.get("incidentType") == "card" and not i.get("rescinded") and isinstance(i.get("isHome"), bool)
                     and i.get("incidentClass") in ("yellow", "yellowRed") and (i.get("player") or {}).get("id") is not None]
            if len(cards) == sum(x or 0 for x in real):
                times["cards"] = [t for t in cards if t > 0]  # a card before or after the match has a minute below zero
        for name, at in times.items():
            for minute in MINUTES:
                rows[name, minute].append((late, sum(t > minute for t in at), len(at)))
        for stat in HALVES:
            found = halves.get((key, stat), {})
            if len(found) == 4:
                second = found["2ND", "home"] + found["2ND", "away"]
                rows[stat, 45].append((late, second, second + found["1ST", "home"] + found["1ST", "away"]))
    for (name, minute), found in rows.items():
        show(name, minute, found)


if __name__ == "__main__":
    main()
