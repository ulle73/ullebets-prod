"""Shots when trailing, level or leading: does it matter who the team is, and how many goals it is about? Read only.

Written before the numbers were seen. Known already: all teams together take more shots when trailing (test_state_habits.py), and a single team's own
reaction to the score does not last. Never asked: whether a favourite that trails reacts as an underdog that trails does.
Same matches as measure_state_quality.py: goals add up to the result, a shot map, no red card. Penalties are left out, a shot belongs to the score
before it. Strength before the match from earlier matches only, as on the site: favourite from +0.69 expected goals, underdog from -0.69, else middle.
  Pace      shots in a state against what the pairing (own shots a match times what the opponent gives away) and the minutes on the clock say.
  Reaction  pace in the state divided by the same group's pace when level. How good the group is then cancels out.
Four questions: favourite against underdog when trailing, and when leading; two or more goals against one when trailing, and when leading (all teams).
  DIFFERENT  the 99 % interval of the ratio of the two reactions (matches drawn again) leaves out 1, and matches before 2026-09-15 and later ones fall
             on the same side
  SAME       otherwise, if the whole 95 % interval lies within 10 % of 1
  OPEN       anything else
A cell of the table (group and state) is shown only with 60 matches and 1,000 minutes.
Usage: python scripts/offline_v2/test_state_strength.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from measure_beliefs import RED  # noqa: E402
from test_live_goals import before  # noqa: E402
from test_team_habits import goals_of, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import MIN_MATCH_SHOTS  # noqa: E402

SPLIT, CLEAR = "2026-09-15", 0.69
GROUPS = ("favourite", "middle", "underdog")
STATES = {"two down": (-9, -2), "one down": (-1, -1), "trails": (-9, -1), "level": (0, 0), "leads": (1, 9), "one up": (1, 1), "two up": (2, 9)}
QUESTIONS = [("favourite against underdog, trailing", ("favourite", "trails"), ("underdog", "trails")),
             ("favourite against underdog, leading", ("favourite", "leads"), ("underdog", "leads")),
             ("two or more against one, trailing", ("all", "two down"), ("all", "one down")),
             ("two or more against one, leading", ("all", "two up"), ("all", "one up"))]


def main() -> None:
    shots, incidents, results, _ = load(get_database(V2Config.from_env(ROOT)))
    results = {k: r for k, r in results.items() if r.get("home_score") is not None and r.get("away_score") is not None}
    strength = before(sorted(results, key=lambda k: results[k]["start_time"]), results, shots, 0.8, 6)
    games = {}
    for key, r in results.items():
        goals = goals_of(incidents.get(key, []))
        taken = [s for s in shots.get(key, []) if s.get("situation") != "penalty" and isinstance(s.get("isHome"), bool)]
        if (key in strength and incidents.get(key) and (sum(h for _, h in goals), sum(not h for _, h in goals)) == (r["home_score"], r["away_score"])
                and len(shots.get(key, [])) >= MIN_MATCH_SHOTS and len(taken) >= 0.8 * len(shots[key])
                and not any(i.get("incidentType") == "card" and i.get("incidentClass") in RED for i in incidents[key])):
            games[key] = goals, taken
    own, drawn, when = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0]), Counter()
    for key, (_, taken) in games.items():
        teams = (results[key]["home_team_key"], results[key]["away_team_key"])
        for home, mine, other in ((True, *teams), (False, *teams[::-1])):
            number = sum(s["isHome"] is home for s in taken)
            for cell in (own[mine], drawn[other]):
                cell[0] += number
                cell[1] += 1
        when.update(int(min(max(s["time"], 1), 90)) for s in taken)
    count = sum(when.values())
    base = count / (2 * len(games))

    rows = []  # match, late, group, gap, shots, expected, minutes
    for number, (key, (goals, taken)) in enumerate(games.items()):
        r = results[key]
        ahead = strength[key][0][0] - strength[key][0][1]
        for home, team, other in ((True, r["home_team_key"], r["away_team_key"]), (False, r["away_team_key"], r["home_team_key"])):
            edge = ahead if home else -ahead
            group = 0 if edge >= CLEAR else 2 if edge <= -CLEAR else 1
            level = own[team][0] / own[team][1] * drawn[other][0] / drawn[other][1] / base
            gap, marks = 0, [(-1, None), *goals, (200, None)]
            for (start, side), (until, _) in zip(marks, marks[1:]):
                gap += 0 if side is None else 1 if side is home else -1
                rows.append((number, str(r["start_time"])[:10] >= SPLIT, group, gap, sum(s["isHome"] is home and start < s["time"] <= until for s in taken),
                             level * sum(n for m, n in when.items() if start < m <= until) / count, max(min(until, 90) - max(start, 0), 0)))
    t = np.array(rows, float)
    n = len(games)
    print(n, "matches,", count, "shots without penalties;", *(f"{name} {len(set(t[t[:, 2] == i, 0]))}" for i, name in enumerate(GROUPS)))

    def pick(group: str, state: str) -> np.ndarray:
        low, high = STATES[state]
        return (t[:, 3] >= low) & (t[:, 3] <= high) & ((t[:, 2] == GROUPS.index(group)) if group != "all" else True)

    def sums(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        ids = t[mask, 0].astype(int)
        return np.bincount(ids, t[mask, 4], n), np.bincount(ids, t[mask, 5], n)

    rng = np.random.default_rng(1)
    draws = [rng.integers(0, n, n) for _ in range(6000)]

    def reaction(group: str, state: str, part: np.ndarray | bool = True):
        a, b = sums(pick(group, state) & part)
        c, d = sums(pick(group, "level") & part)
        return lambda i: (a[i].sum() / b[i].sum()) / (c[i].sum() / d[i].sum())

    whole = np.arange(n)
    for group in ("all", *GROUPS):
        for state in STATES:
            mask = pick(group, state)
            matches, minutes = len(set(t[mask, 0])), t[mask, 6].sum()
            if matches < 60 or minutes < 1000:
                print(f"  {group}, {state}: {matches} matches, {minutes:.0f} minutes, too few")
                continue
            f = reaction(group, state)
            low, high = np.percentile([f(i) for i in draws[:2000]], [2.5, 97.5])
            print(f"  {group}, {state}: {matches} matches, {minutes:.0f} minutes, {30 * t[mask, 4].sum() / minutes:.2f} shots in 30 minutes, against level {f(whole):.3f} [{low:.3f}, {high:.3f}]")
    late = t[:, 1] > 0
    for name, one, other in QUESTIONS:
        f, g = reaction(*one), reaction(*other)
        again = [f(i) / g(i) for i in draws]
        far_low, low, high, far_high = np.percentile(again, [.5, 2.5, 97.5, 99.5])
        halves = [reaction(*one, part)(whole) / reaction(*other, part)(whole) for part in (~late, late)]
        verdict = ("DIFFERENT" if (far_low > 1 and min(halves) > 1) or (far_high < 1 and max(halves) < 1)
                   else "SAME" if low >= .9 and high <= 1.1 else "OPEN")
        print(f"{name}: {f(whole) / g(whole):.3f}, 95 % [{low:.3f}, {high:.3f}], 99 % [{far_low:.3f}, {far_high:.3f}], halves {halves[0]:.3f} {halves[1]:.3f} -> {verdict}")


if __name__ == "__main__":
    main()
