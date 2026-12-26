"""Do teams that score more, or concede fewer, than their chances (xG) keep doing it? Read only.

For every match from 2026-09-15 and each team: goals minus xG per match over its last ten matches with a shot map, for its own goals and
for the goals against, beside the same gap in the match itself. A slope of 1 means the gap stays, 0 that it is gone.
Gate, set before the first run, for own goals and goals against each on its own:
  1. the whole 95 % interval of the slope (resampled by team) lies below 0.5, so at least half of the gap goes away;
  2. the fifth of the teams furthest above xG and the fifth furthest below both keep less than half of their gap.
Usage: python scripts/offline_v2/test_goal_luck.py [--added]
With --added: the same gate for every match of Championship and Eredivisie, on the xG of the whole match since they have no shot maps.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_team_habits import SPLIT, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.support.added_leagues import ADDED_LEAGUES  # noqa: E402
from ullebets_v2.teamprofiles.habits import MIN_MATCH_SHOTS  # noqa: E402

LAST = 10


def slope(rows: np.ndarray) -> float:
    return float(np.polyfit(rows[:, 0], rows[:, 1], 1)[0])


def main() -> None:
    database, added = get_database(V2Config.from_env(ROOT)), "--added" in sys.argv
    shots, _, results, _ = load(database)
    if added:
        results = {k: r for k, r in results.items() if r["league_key"] in ADDED_LEAGUES}
        for r in database.match_stats_canonical.find({"match_key": {"$in": list(results)}, "stat_key": "expectedGoals", "period": "ALL",
                                                      "scope": {"$in": ["home", "away"]}}, {"_id": 0, "match_key": 1, "scope": 1, "actual_value": 1}):
            # The whole match as eight equal shots a side.
            shots.setdefault(r["match_key"], []).extend([{"isHome": r["scope"] == "home", "xg": float(r["actual_value"]) / 8}] * 8)
    past: dict = {side: defaultdict(list) for side in ("own goals", "goals against")}
    rows: dict = {side: defaultdict(list) for side in past}
    for key in sorted(results, key=lambda k: results[k]["start_time"]):
        r = results[key]
        if r.get("home_score") is None or r.get("away_score") is None:
            continue
        valued = [s for s in shots.get(key, []) if s.get("xg") is not None]
        if len(valued) < MIN_MATCH_SHOTS or len(valued) < 0.9 * len(shots[key]):
            continue
        cut = SPLIT.replace(tzinfo=None) if r["start_time"].tzinfo is None else SPLIT
        gap = {side: r[f"{side}_score"] - sum(s["xg"] for s in valued if s.get("isHome") is (side == "home")) for side in ("home", "away")}
        for side, other in (("home", "away"), ("away", "home")):
            team = r[f"{side}_team_key"]
            for name, value in (("own goals", gap[side]), ("goals against", gap[other])):
                before = past[name][team]
                if len(before) >= LAST and (added or r["start_time"] >= cut):
                    rows[name][team].append((np.mean(before[-LAST:]), value))
                before.append(value)
    rng = np.random.default_rng(0)
    for name, teams in rows.items():
        groups = [np.array(v) for v in teams.values()]
        table = np.concatenate(groups)
        draws = [slope(np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))])) for _ in range(2000)]
        low, high = np.percentile(draws, [2.5, 97.5])
        fifths = [table[i].mean(axis=0) for i in np.array_split(np.argsort(table[:, 0]), 5)]
        ends = all(after / before < 0.5 for before, after in (fifths[0], fifths[-1])) and fifths[0][0] < 0 < fifths[-1][0]
        print(f"{name}: {len(table)} rows, {len(groups)} teams, slope {slope(table):.2f} [{low:.2f}, {high:.2f}], fifths before/after "
              + " ".join(f"{a:+.2f}/{b:+.2f}" for a, b in fifths) + f" | {'PASSED' if high < 0.5 and ends else 'failed'}")


if __name__ == "__main__":
    main()
