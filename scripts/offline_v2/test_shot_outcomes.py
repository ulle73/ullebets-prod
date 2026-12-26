"""What becomes of a team's shots, and does it last? Read-only.

Not how many shots, but the share that is blocked, that hits the goal and that gives a corner, how many shots the touches in
the box give, and yellow cards per foul. For the team and for what its opponents do, ten tries in all. Same method as
test_team_habits.py: earlier matches must foretell the next one against the league at the same venue.
Gate, set before the first run: z >= 4, the same sign before and after 2026-09-15, and at least 1,000 team matches.
Also shown, not part of the gate: the fifth of the team matches with the highest and the lowest earlier share, and what came next.
Added after the first run, for the text on the page: shots on target in the next match by earlier volume and earlier accuracy.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import UTC
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_team_habits import lasting  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

GATE_Z, LEAST = 4.0, 1000
RATIOS = {
    "blocked of shots": ("blockedScoringAttempt", "totalShots"),
    "on target of shots": ("shotsOnGoal", "totalShots"),
    "corners per shot": ("cornerKicks", "totalShots"),
    "shots per touch in the box": ("totalShots", "touchesInOppBox"),
    "yellow cards per foul": ("yellowCards", "fouls"),
}


def fifths(rows: list[tuple]) -> dict:
    """Mean share in the next match, against the league, after the highest and the lowest earlier shares."""
    league, team, seen = defaultdict(lambda: [0.0, 0.0]), defaultdict(lambda: [0.0, 0.0, 0]), []
    for key, name, _, counted, base, home in sorted(rows, key=lambda r: r[2]):
        level, past = league[key, home], team[name]
        if level[1] > 200 and past[2] >= 5:
            seen.append((past[0] / past[1], counted - base * level[0] / level[1], base))
        if level[1]:
            past[0] += counted - base * level[0] / level[1]
            past[1] += base
            past[2] += 1
        level[0] += counted
        level[1] += base
    seen.sort()
    size = len(seen) // 5
    pooled = lambda part: (sum(p * b for p, _, b in part) / sum(b for *_, b in part), sum(d for _, d, _ in part) / sum(b for *_, b in part))  # noqa: E731
    return {name: tuple(round(100 * x, 2) for x in pooled(part)) for name, part in (("lowest", seen[:size]), ("highest", seen[-size:]))}


def volume_or_accuracy(rows: list[tuple]) -> dict:
    """Shots on target against the league in the next match, per standard deviation of the team's earlier shots and earlier share on target."""
    league, team, seen, came = defaultdict(lambda: [0.0, 0.0, 0]), defaultdict(list), [], []
    for key, name, _, on_target, shots, home in sorted(rows, key=lambda r: r[2]):
        level, past = league[key, home], team[name]
        if level[2] > 40 and len(past) >= 5:
            earlier = np.array(past)
            seen.append((earlier[:, 0].mean(), earlier[:, 1].sum() / earlier[:, 2].sum()))
            came.append(on_target - level[0] / level[2])
        if level[2]:
            past.append((shots - level[1] / level[2], on_target - shots * level[0] / level[1], shots))
        level[0] += on_target
        level[1] += shots
        level[2] += 1
    x, y = np.array(seen), np.array(came)
    design = np.c_[np.ones(len(x)), (x - x.mean(0)) / x.std(0)]
    fit = np.linalg.lstsq(design, y, rcond=None)[0]
    error = 1.96 * np.sqrt(np.diag(np.linalg.inv(design.T @ design)) * (y - design @ fit).var())
    return {"matches": len(y), "volume": (round(fit[1], 3), round(error[1], 3)), "accuracy": (round(fit[2], 3), round(error[2], 3))}


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    results = {r["match_key"]: r for r in database.match_results_canonical.find({}, {"_id": 0}) if r.get("home_team_key") and r.get("start_time")}
    wanted = sorted({key for pair in RATIOS.values() for key in pair})
    stats: dict = defaultdict(dict)
    for r in database.match_stats_canonical.find({"scope": {"$in": ["home", "away"]}, "period": "ALL", "stat_key": {"$in": wanted}},
                                                 {"_id": 0, "match_key": 1, "stat_key": 1, "scope": 1, "actual_value": 1}):
        if r["actual_value"] is not None and r["match_key"] in results:
            stats[r["match_key"]][r["stat_key"], r["scope"]] = float(r["actual_value"])
    rows, totals = defaultdict(list), defaultdict(lambda: [0.0, 0.0])
    for key, found in stats.items():
        r = results[key]
        start = r["start_time"] if r["start_time"].tzinfo else r["start_time"].replace(tzinfo=UTC)
        for side, other in (("home", "away"), ("away", "home")):
            for name, (part, whole) in RATIOS.items():
                base = found.get((whole, side))
                # The source leaves out yellow cards when there were none.
                counted = found.get((part, side), 0.0 if part == "yellowCards" else None)
                if not base or counted is None:
                    continue
                totals[name][0] += counted
                totals[name][1] += base
                for whose, team in (("for", side), ("against", other)):
                    rows[f"{name}:{whose}"].append((r["league_key"], r[f"{team}_team_key"], start, counted, base, side == "home"))
    print(len(stats), "matches", {name: round(a / b, 3) for name, (a, b) in totals.items()})
    for name, data in rows.items():
        v = lasting(data)
        passed = v["matches"] >= LEAST and v.get("z", 0) >= GATE_Z and v["before"] > 0 and v["after"] > 0
        print("PASS" if passed else "fail", f"{name:36}", v, "earlier and next, points of 100:", fifths(data))
    print("next shots on target, with 95 %:", volume_or_accuracy(rows["on target of shots:for"]))


if __name__ == "__main__":
    main()
