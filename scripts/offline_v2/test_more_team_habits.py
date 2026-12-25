"""Which of the match statistics not yet shown last from match to match for a team? Read-only.

Uses team statistics only, which are complete, not shot maps. Same method as test_team_habits.py: earlier matches must
foretell the next one against the league at the same venue. Gate, set before the first run and stricter because many are
tried at once: z >= 4, the same sign before and after 2026-09-15, and at least 1,000 team matches.
Counts are tried for the team and for what its opponents do, and as the share that falls in the first half.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import UTC
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_team_habits import SPLIT, lasting  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

GATE_Z, LEAST = 4.0, 1000


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    results = {r["match_key"]: r for r in database.match_results_canonical.find({}, {"_id": 0}) if r.get("home_team_key") and r.get("start_time")}
    stats: dict = defaultdict(dict)
    for r in database.match_stats_canonical.find({"scope": {"$in": ["home", "away"]}, "period": {"$in": ["ALL", "1ST"]}},
                                                 {"_id": 0, "match_key": 1, "stat_key": 1, "period": 1, "scope": 1, "actual_value": 1}):
        if r["actual_value"] is not None and r["match_key"] in results:
            stats[r["match_key"]][r["stat_key"], r["period"], r["scope"]] = float(r["actual_value"])
    rows = defaultdict(list)
    for key, found in stats.items():
        r = results[key]
        start = r["start_time"] if r["start_time"].tzinfo else r["start_time"].replace(tzinfo=UTC)
        for (stat, period, side), value in found.items():
            if period != "ALL":
                continue
            other = "away" if side == "home" else "home"
            first = found.get((stat, "1ST", side))
            tries = [(stat, value, 1.0)] + ([(f"{stat} first half", first, value)] if first is not None and 0 < value and first <= value else [])
            for name, counted, base in tries:
                for whose, team in (("for", side), ("against", other)):
                    rows[f"{name}:{whose}"].append((r["league_key"], r[f"{team}_team_key"], start, counted, base, side == "home"))
    # A statistic that exists on one side of the split only, or never varies, cannot be checked.
    checkable = {name: data for name, data in rows.items()
                 if all(sum((row[2] >= SPLIT) is late for row in data) >= 600 for late in (False, True)) and len({row[3] / row[4] for row in data}) > 1}
    found = {name: lasting(data) for name, data in checkable.items()}
    print("not checkable:", ", ".join(sorted(set(rows) - set(checkable))))
    print(len(stats), "matches,", len(found), "tried")
    for name, v in sorted(found.items(), key=lambda x: -x[1].get("z", -9)):
        passed = v["matches"] >= LEAST and v.get("z", 0) >= GATE_Z and v["before"] > 0 and v["after"] > 0
        print("PASS" if passed else "fail", f"{name:45}", v)


if __name__ == "__main__":
    main()
