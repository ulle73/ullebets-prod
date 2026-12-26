"""Is a goal just before the break worth more, and does a team that has just equalised have the wind behind it? Read only.

Written before the numbers were seen. The home team's goals and shots minus the away team's, in the rest of the match.
  Break      after the break. A goal from minute 41 to the whistle, the last one if there were several, counts for the team that scored it. Against
             matches with the same half-time score (two down to two up), equal teams before the match and the same shots before the break.
  Equaliser  after a goal that made the score level, up to minute 80. Against moments at minute 15, 25 ... 75 where the score was level and no goal had
             been scored in the last ten minutes, with the same time left, equal teams and the same shots so far.
             A goal in the same minute as the equaliser or before it does not count as after.
  Strength   expected goals from both teams' goals and xG earlier in the season, for the part of the match that is left.
  YES        z 3 or more in the way people say, and the same sign in the matches before and after 2026-09-15. OPPOSITE the same the other way.
  NO         |z| below 3 and the whole 95 % interval within 0.2 goals, or 1 shot.
  OPEN       anything else.
Four numbers are looked at, hence z 3. Least squares, with errors that allow for several moments from one match. A check that must be large: the same for
the shots of the half before the break, without the shots in the count, since the team that scores has usually shot more.
Matches with a red card, a broken shot map or goals that do not add up are left out. Live odds are not saved: nothing here says that a bet pays.
Usage: python scripts/offline_v2/measure_goal_timing.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_live_goals import RED, before  # noqa: E402
from test_pressure_spells import MIX, TRUST  # noqa: E402
from test_team_habits import SPLIT, goals_of, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import MIN_MATCH_SHOTS  # noqa: E402


def slope(x: np.ndarray, y: np.ndarray, match: np.ndarray) -> tuple[float, float]:
    """The first column's effect and its error, with the moments of one match kept together."""
    inverse = np.linalg.inv(x.T @ x)
    w = inverse @ x.T @ y
    _, place = np.unique(match, return_inverse=True)
    sums = np.zeros((place.max() + 1, x.shape[1]))
    np.add.at(sums, place, x * (y - x @ w)[:, None])
    return float(w[0]), float(np.sqrt((inverse @ (sums.T @ sums) @ inverse)[0, 0]))


def study(name: str, d: np.ndarray, x: np.ndarray, y: np.ndarray, room: float | None) -> None:
    late = d[:, 1] == 1
    effect, error = slope(x, y, d[:, 0])
    z, low, high = effect / error, effect - 1.96 * error, effect + 1.96 * error
    parts = [slope(x[half], y[half], d[half, 0])[0] for half in (~late, late)]
    verdict = "" if room is None else ("YES" if z >= 3 and min(parts) > 0 else "OPPOSITE" if z <= -3 and max(parts) < 0
                                       else "NO" if abs(z) < 3 and low > -room and high < room else "OPEN")
    mark = d[:, 2] != 0
    print(f"{name}: raw {(y * d[:, 2])[mark].mean():+.3f}, beyond the expected {effect:+.3f} [{low:+.3f}, {high:+.3f}] z {z:+.2f} | before {parts[0]:+.2f} after {parts[1]:+.2f} | {verdict}")


def main() -> None:
    shots, incidents, results, _ = load(get_database(V2Config.from_env(ROOT)))
    results = {k: r for k, r in results.items() if r.get("home_score") is not None and r.get("away_score") is not None}
    order = sorted(results, key=lambda k: results[k]["start_time"])
    rates = before(order, results, shots, MIX, TRUST)
    cut = SPLIT.replace(tzinfo=None) if results[order[0]]["start_time"].tzinfo is None else SPLIT
    halves, moments, won, chances = [], [], [], []
    for n, key in enumerate(order):
        r, found, events = results[key], shots.get(key, []), incidents.get(key, [])
        goals = sorted(goals_of(events))
        if len(found) < MIN_MATCH_SHOTS or (sum(h for _, h in goals), sum(not h for _, h in goals)) != (r["home_score"], r["away_score"]):
            continue
        xg = [sum(s.get("xg") or 0 for s in found if s.get("isHome") is side) for side in (True, False)]
        gap = r["home_score"] - r["away_score"]
        if min(xg) > 0:
            chances.append(np.sign(xg[0] - xg[1]) * np.sign(gap))
        if key not in rates or any(i.get("incidentClass") in RED for i in events):
            continue
        late = r["start_time"] >= cut
        strength = rates[key][0][0] - rates[key][0][1]
        sign = lambda home: 1 if home else -1  # noqa: E731
        lead = lambda low, high: sum(sign(h) for t, h in goals if low < t <= high)  # noqa: E731
        shot = lambda low, high: sum(sign(s["isHome"]) for s in found if low < int(s["time"]) <= high)  # noqa: E731
        at_break, last = max(-2, min(2, lead(-1, 45))), [h for t, h in goals if 41 <= t <= 45]
        halves.append([n, late, sign(last[-1]) if last else 0, lead(45, 200), shot(45, 200), shot(-1, 45), strength, *[at_break == v for v in (-2, -1, 1, 2)]])
        score = 0
        for t, home in goals:
            score += sign(home)
            if score == 0 and t <= 80:
                moments.append([n, late, sign(home), lead(t, 200), shot(t, 200), shot(-1, t) / t * (95 - t), strength * (95 - t) / 95, (95 - t) / 95])
                won.append(sign(home) * np.sign(gap))
        for t in range(15, 76, 10):
            if lead(-1, t) == 0 and not any(t - 10 < g <= t for g, _ in goals):
                moments.append([n, late, 0, lead(t, 200), shot(t, 200), shot(-1, t) / t * (95 - t), strength * (95 - t) / 95, (95 - t) / 95])
    d = np.array(halves, float)
    ones = np.ones(len(d))
    print(len(d), "matches,", int((d[:, 2] != 0).sum()), "with a goal just before the break")
    x = np.c_[d[:, 2], ones, d[:, 5:]]
    study("goal before the break, goals after it", d, x, d[:, 3], 0.2)
    study("goal before the break, shots after it", d, x, d[:, 4], 1.0)
    study("check, shots before the break", d, np.c_[d[:, 2], ones, d[:, 6]], d[:, 5], None)
    m = np.array(moments, float)
    print(int((m[:, 2] != 0).sum()), "equalisers in", len(set(m[m[:, 2] != 0, 0])), "matches,", int((m[:, 2] == 0).sum()), "level moments")
    x = np.c_[m[:, 2], m[:, 5:]]
    study("equaliser, goals after it", m, x, m[:, 3], 0.2)
    study("equaliser, shots after it", m, x, m[:, 4], 1.0)
    won, chances = np.array(won), np.array(chances)
    print("the team that equalised: won %.1f %%, drew %.1f %%, lost %.1f %%" % tuple(100 * np.mean(won == v) for v in (1, 0, -1)))
    print(len(chances), "matches: the team with most xG won %.1f %%, drew %.1f %%, lost %.1f %%" % tuple(100 * np.mean(chances == v) for v in (1, 0, -1)))


if __name__ == "__main__":
    main()
