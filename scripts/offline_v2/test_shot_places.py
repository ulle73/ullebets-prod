"""Does a team keep shooting, and giving away shots, from the same places? Read only.

Written before the numbers were seen. Same test and gate as test_team_habits.py: a team's earlier matches must foretell its next one against the league at
the same venue with z >= 3, with the right sign both before and after 2026-09-15. Ten shares of the shots without penalties and own goals:
  left, right   more than ten hundredths of the width to the side of the middle, seen from the one who shoots
  close         within 8 metres of the goal line and at most ten hundredths to the side
  far           22 metres out or more
  distance      mean metres from the middle of the goal (a number per shot, not a share)
each for the team's own shots and for those it gives away. Only what passes is said about a team; a picture of the places themselves is only what happened.
Usage: python scripts/offline_v2/test_shot_places.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_team_habits import lasting, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import MIN_MATCH_SHOTS  # noqa: E402


def metres(s: dict) -> tuple[float, float]:
    spot = s["playerCoordinates"]
    return spot["x"] * 1.05, (spot["y"] - 50) * .68


PLACES = {
    "left": lambda s: s["playerCoordinates"]["y"] < 40,
    "right": lambda s: s["playerCoordinates"]["y"] > 60,
    "close": lambda s: metres(s)[0] <= 8 and abs(s["playerCoordinates"]["y"] - 50) <= 10,
    "far": lambda s: metres(s)[0] >= 22,
    "distance": lambda s: sum(v * v for v in metres(s)) ** .5,
}


def main() -> None:
    shots, _, results, _ = load(get_database(V2Config.from_env(ROOT)))
    rows: dict = {(who, name): [] for who in ("own", "given away") for name in PLACES}
    for key, r in results.items():
        found = [s for s in shots.get(key, []) if s.get("goalType") != "own" and s.get("situation") != "penalty"]
        if len(found) < MIN_MATCH_SHOTS:
            continue
        for who in ("own", "given away"):
            for home, side in ((True, "home"), (False, "away")):
                mine = [s for s in found if s["isHome"] is (home if who == "own" else not home)]
                for name, count in PLACES.items() if mine else ():
                    rows[who, name].append((r["league_key"], r[f"{side}_team_key"], r["start_time"], float(sum(count(s) for s in mine)), len(mine), home))
    for (who, name), data in rows.items():
        level = sum(d[3] for d in data) / sum(d[4] for d in data)
        print(who, name, f"level {level:.3f}", lasting(data))


if __name__ == "__main__":
    main()
