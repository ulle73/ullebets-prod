"""How often does a team win with the chances it had? Read only.

Written before the numbers were seen. Every shot is a goal with its own xG, one by one and independent of the others. That gives the chance of a home win,
a draw and an away win from the shots of the match alone, the result unseen. Own goals are in the map as goals without xG and are left out of the count.
  Matches  shot map with 10 shots or more, xG on at least 90 % of them and a map that agrees with the result.
           (The first run added own goals once more and lost 137 matches. Corrected and run again with the same rule; it said HIDE both times.)
  Test     all three chances together, in bands of 0-20, 20-40, 40-60, 60-80 and 80-100 %, clustered by match.
  SHOW     every band with 100 rows or more is right within 5 points on average, and the Brier score is lower than for the league shares, z 3 or more.
  HIDE     anything else. No band is moved and no correction is added afterwards.
Beside it, to see that the map is not mirrored: how far from the middle well known wide players shoot, printed and judged by eye.
Usage: python scripts/offline_v2/test_deserved.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_team_habits import load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

BANDS = (0, 0.2, 0.4, 0.6, 0.8, 1.0001)


def outcomes(home: list[float], away: list[float]) -> np.ndarray:
    """Home win, draw, away win."""
    spread = []
    for chances in (home, away):
        p = np.ones(1)
        for x in chances:
            p = np.convolve(p, [1 - x, x])
        spread.append(p)
    table = np.outer(*spread)
    return np.array([np.tril(table, -1).sum(), np.trace(table), np.triu(table, 1).sum()])


def main() -> None:
    shots, _, results, _ = load(get_database(V2Config.from_env(ROOT)))
    said, real, league, why, wide, homes = [], [], [], Counter(), defaultdict(list), []
    for key, r in results.items():
        everything = shots.get(key, [])
        found = [s for s in everything if s.get("goalType") != "own"]
        if r.get("home_score") is None or len(found) < 10:
            why["no map" if not found else "few shots or no result"] += 1
            continue
        for s in found:
            wide[(s.get("player") or {}).get("name")].append(s["playerCoordinates"]["y"])
        if sum(s.get("xg") is not None for s in found) < 0.9 * len(found):
            why["no xG", r["league_key"]] += 1
            continue
        goals = Counter(s["isHome"] for s in everything if s.get("shotType") == "goal")
        if [goals[True], goals[False]] != [r["home_score"], r["away_score"]]:
            why["does not add up"] += 1
            continue
        said.append(outcomes(*[[s.get("xg") or 0 for s in found if s["isHome"] is h] for h in (True, False)]))
        gap = r["home_score"] - r["away_score"]
        real.append([gap > 0, gap == 0, gap < 0])
        league.append(r["league_key"])
    p, y, league = np.array(said), np.array(real, float), np.array(league)
    print(len(p), "matches, left out:", dict(why))
    ok = True
    for low, high in zip(BANDS, BANDS[1:]):
        use = (p >= low) & (p < high)
        off = 100 * (y[use].mean() - p[use].mean())
        good = use.sum() < 100 or abs(off) <= 5
        ok &= bool(good)
        print(f"{100 * low:.0f}-{min(100, 100 * high):.0f} %: {use.sum()} rows, said {100 * p[use].mean():.1f}, came {100 * y[use].mean():.1f}, off {off:+.1f} {'' if good else 'TOO MUCH'}")
    base = np.array([y[league == x].mean(axis=0) for x in league])
    gain = ((base - y) ** 2).sum(axis=1) - ((p - y) ** 2).sum(axis=1)
    z = gain.mean() / (gain.std(ddof=1) / np.sqrt(len(gain)))
    print("means said and came:", np.round(p.mean(axis=0), 3), np.round(y.mean(axis=0), 3))
    print(f"Brier {((p - y) ** 2).sum(axis=1).mean():.3f} against {((base - y) ** 2).sum(axis=1).mean():.3f}, z {z:.1f} ->", "SHOW" if ok and z >= 3 else "HIDE")
    for name in ("Bukayo Saka", "Mohamed Salah", "Lamine Yamal", "Michael Olise", "Vinícius Júnior", "Kylian Mbappé", "Luis Díaz", "Rafael Leão", "Anthony Gordon", "Gabriel Martinelli"):
        if wide.get(name):
            print(name, len(wide[name]), "shots, y", round(float(np.mean(wide[name])), 1))


if __name__ == "__main__":
    main()
