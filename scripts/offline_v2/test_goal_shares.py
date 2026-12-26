"""Does how often a team's matches had many goals, goals at both ends or a clean sheet say anything about its next match? Read only.

All played matches in the nine leagues in time order. Forecast: the mean of both teams' own share so far, each pulled towards the league's share
so far by 20 matches. Against: the league's share so far. Both teams need at least 5 earlier matches and the league 30.
Gate, written before the first run, on matches from 2026-09-15 on: lower log loss with z >= 3, the match as the unit. The pull is not fitted.
A share that fails may be shown as what has happened, with the words that it does not foretell the next match.
Usage: python scripts/offline_v2/test_goal_shares.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_team_habits import SPLIT  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

PULL = 20
EVENTS = {
    "over 1.5": lambda mine, other: mine + other > 1, "over 2.5": lambda mine, other: mine + other > 2, "over 3.5": lambda mine, other: mine + other > 3,
    "both score": lambda mine, other: mine > 0 and other > 0,
}


def main() -> None:
    rows = [r for r in get_database(V2Config.from_env(ROOT)).match_results_canonical.find({}, {"_id": 0}) if r.get("start_time") and r.get("home_team_key")
            and r.get("home_score") is not None and r.get("away_score") is not None]
    rows.sort(key=lambda r: r["start_time"])
    team, league, scores = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0]), defaultdict(list)
    for r in rows:
        sides = ((r["home_team_key"], r["home_score"], r["away_score"]), (r["away_team_key"], r["away_score"], r["home_score"]))
        jobs = [(name, name, name, bool(test(r["home_score"], r["away_score"]))) for name, test in EVENTS.items()]
        # a clean sheet: how often the team keeps it, and how often its opponent fails to score
        jobs += [(f"clean sheet {side}", "kept", "failed", other == 0) for side, (_, _, other) in zip(("home", "away"), sides)]
        for name, one, two, hit in jobs:
            first, second = (sides[0][0], sides[1][0]) if name != "clean sheet away" else (sides[1][0], sides[0][0])
            mean, a, b = league[r["league_key"], name], team[first, one], team[second, two]
            if r["start_time"] >= SPLIT and mean[1] >= 30 and a[1] >= 5 and b[1] >= 5:
                flat = mean[0] / mean[1]
                own = np.clip(sum((x[0] + PULL * flat) / (x[1] + PULL) for x in (a, b)) / 2, .02, .98)
                loss = [-np.log(p if hit else 1 - p) for p in (np.clip(flat, .02, .98), own)]
                scores[name].append((loss[0] - loss[1], own, hit))
        for name, _, _, hit in jobs:
            league[r["league_key"], name][0] += hit
            league[r["league_key"], name][1] += 1
        for key, mine, other in sides:
            for name, test in EVENTS.items():
                team[key, name][0] += bool(test(mine, other))
                team[key, name][1] += 1
            for name, hit in (("kept", other == 0), ("failed", mine == 0)):
                team[key, name][0] += hit
                team[key, name][1] += 1
    print(len(rows), "matches")
    for name, found in scores.items():
        t = np.array(found, float)
        z = t[:, 0].mean() / (t[:, 0].std(ddof=1) / len(t) ** .5)
        order = np.argsort(t[:, 1])
        fifths = [f"{100 * t[i, 1].mean():.0f}->{100 * t[i, 2].mean():.0f}" for i in np.array_split(order, 5)]
        print(f"{name}: z {z:.2f}, matches {len(t)}, forecast -> seen per fifth {' '.join(fifths)}", "PASSED" if z >= 3 else "FAILED")


if __name__ == "__main__":
    main()
