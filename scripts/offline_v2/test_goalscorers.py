"""Can a player's earlier chances (xG) give a fair chance that he scores in the team's next match? Read only.

One row per player with a shot in one of the team's last three matches. A missed match counts as nothing, as in the shot chances.
The rule: log of the xG per team match over the last ten, and the share of the last three with a shot. The plain rule it must beat: how
often he scored in the last ten, his goals per match and the same share. Own goals do not count. Both fitted before 2026-09-15.
Gate, set before the first run, on the later matches:
  1. lower log loss than the plain rule, z >= 3 with the match as the unit;
  2. every band of the forecasts (0, 5, 10, 15, 20, 30, 40 %) with 200 rows or more at most 3 points off;
  3. the top band with 200 rows or more really scores at least three times as often as all players do.
Usage: python scripts/offline_v2/test_goalscorers.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_shooter_opponent import by_match, losses  # noqa: E402
from test_team_habits import SPLIT, load, logistic  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import MIN_MATCH_SHOTS  # noqa: E402

BANDS = (0, .05, .1, .15, .2, .3, .4, 1.01)


def main() -> None:
    shots, _, results, _ = load(get_database(V2Config.from_env(ROOT)))
    past: dict = defaultdict(lambda: defaultdict(list))
    played, rows, match, goals = Counter(), [], [], [0, 0]
    order = sorted((k for k in results if len(shots.get(k, [])) >= MIN_MATCH_SHOTS), key=lambda k: results[k]["start_time"])
    for number, key in enumerate(order):
        r = results[key]
        goals[1] += (r.get("home_score") or 0) + (r.get("away_score") or 0)
        for home, side in ((True, "home"), (False, "away")):
            team, now = r[f"{side}_team_key"], defaultdict(lambda: [0, 0, 0.0])
            for s in shots[key]:
                if s.get("isHome") is home and (s.get("player") or {}).get("id") and s.get("goalType") != "own":
                    row = now[s["player"]["id"]]
                    row[0] += 1
                    row[1] += s.get("shotType") == "goal"
                    row[2] += s.get("xg") or 0
            goals[0] += sum(v[1] for v in now.values())
            if played[team] >= 10:
                for player, history in past[team].items():
                    last = np.array(([[0, 0, 0.0]] * 10 + history)[-10:])
                    if last[-3:, 0].any():
                        rows.append((np.log(last[:, 2].mean() + .01), (last[-3:, 0] > 0).mean(), (last[:, 1] > 0).mean(), np.log1p(last[:, 1].mean()),
                                     now[player][1] > 0 if player in now else False, r["start_time"] >= SPLIT))
                        match.append(number)
            for player in {*past[team], *now}:
                past[team][player].append(list(now[player]) if player in now else [0, 0, 0.0])
            played[team] += 1
    print("goals in the shot maps", goals[0], "of", goals[1])
    data, match = np.array(rows, float), np.array(match)
    y, late = data[:, 4], data[:, 5] > 0
    chance = {}
    for name, use in (("chances", [0, 1]), ("goals only", [2, 3, 1])):
        w = logistic(data[~late][:, use], y[~late])
        chance[name] = 1 / (1 + np.exp(-(w[0] + data[late][:, use] @ w[1:])))
        print(name, "weights", [round(float(v), 3) for v in w], "all matches", [round(float(v), 3) for v in logistic(data[:, use], y)])
    real = y[late]
    loss = {name: losses(p, real) for name, p in chance.items()}
    z = by_match(loss["goals only"] - loss["chances"], match[late])
    print(f"{(~late).sum()} rows to fit, {late.sum()} to check in {len(np.unique(match[late]))} matches, log loss", {k: round(float(v.mean()), 5) for k, v in loss.items()})
    p, bands = chance["chances"], []
    for low, high in zip(BANDS, BANDS[1:]):
        i = (p >= low) & (p < high)
        if i.sum():
            bands.append((round(100 * p[i].mean(), 1), round(100 * real[i].mean(), 1), int(i.sum())))
    print("forecast, real, rows", bands)
    big = [b for b in bands if b[2] >= 200]
    worst = max(abs(a - b) for a, b, _ in big)
    top = big[-1][1] / (100 * real.mean())
    print("PASSED" if z >= 3 and worst <= 3 and top >= 3 else "failed", f"z {z:.2f}, worst band {worst:.1f}, top band scores {top:.1f} times the mean")


if __name__ == "__main__":
    main()
