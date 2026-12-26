"""Are the shots better or worse, not only more or fewer, when a team trails, is level or leads? Read only, describes, no forecast.

Same matches as "state" in measure_beliefs.py: goals add up to the result, a shot map, no red card. Penalties are left out. A shot
belongs to the score before it. xG is compared with the teams' own averages (own xG per shot, times what the opponent gives away per
shot) and the clock (mean xG per shot in the same quarter of an hour).
Three numbers for each state: xG per shot, xG in total, and goals against the xG of the same shots.

Rule, written before the first run. A state is described as different only if the 95 % interval, with matches drawn again, leaves out
no difference, and matches before 2026-09-15 and later ones fall on the same side.
Usage: python scripts/offline_v2/measure_state_quality.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from measure_beliefs import RED  # noqa: E402
from test_team_habits import goals_of, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import MIN_MATCH_SHOTS  # noqa: E402

STATES, SPLIT = ("trails", "level", "leads"), "2026-09-15"


def quarter(shot: dict) -> int:
    return min(int(max(shot["time"] - 1, 0) // 15), 5)


def ratio(seen: np.ndarray, expected: np.ndarray, match: np.ndarray) -> tuple[float, float, float]:
    """Seen / expected with a 95 % interval. Both teams of a match are drawn together."""
    n = match.max() + 1
    a, b, rng = np.bincount(match, seen, n), np.bincount(match, expected, n), np.random.default_rng(1)
    draws = [a[i].sum() / b[i].sum() for i in (rng.integers(0, n, n) for _ in range(2000))]
    return (float(a.sum() / b.sum()), *map(float, np.percentile(draws, [2.5, 97.5])))


def main() -> None:
    shots, incidents, results, _ = load(get_database(V2Config.from_env(ROOT)))
    games = {}
    for key, r in results.items():
        goals = goals_of(incidents.get(key, []))
        open_play = [s for s in shots.get(key, []) if s.get("situation") != "penalty" and s.get("xg") is not None and isinstance(s.get("isHome"), bool)]
        if (incidents.get(key) and (sum(h for _, h in goals), sum(not h for _, h in goals)) == (r.get("home_score"), r.get("away_score"))
                and len(shots.get(key, [])) >= MIN_MATCH_SHOTS and len(open_play) >= 0.8 * len(shots[key])
                and not any(i.get("incidentType") == "card" and i.get("incidentClass") in RED for i in incidents[key])):
            games[key] = goals, open_play
    own, drawn, clock = defaultdict(lambda: [0.0, 0, 0]), defaultdict(lambda: [0.0, 0, 0]), defaultdict(lambda: [0.0, 0])
    when = Counter()
    for key, (_, taken) in games.items():
        teams = (results[key]["home_team_key"], results[key]["away_team_key"])
        for i in (0, 1):
            own[teams[i]][2] += 1
            drawn[teams[i]][2] += 1
        for s in taken:
            mine, other = teams if s["isHome"] else teams[::-1]
            for cell in (own[mine], drawn[other], clock[quarter(s)]):
                cell[0] += s["xg"]
                cell[1] += 1
            when[int(min(s["time"], 95))] += 1
    xg, count = sum(c[0] for c in clock.values()), sum(c[1] for c in clock.values())
    mean, base = xg / count, count / (2 * len(games))
    print(len(games), "matches,", count, f"shots without penalties, {mean:.4f} xG per shot")

    rows = defaultdict(list)
    for number, (key, (goals, taken)) in enumerate(games.items()):
        r = results[key]
        late = str(r["start_time"])[:10] >= SPLIT
        for home, team, other in ((True, r["home_team_key"], r["away_team_key"]), (False, r["away_team_key"], r["home_team_key"])):
            worth = own[team][0] / own[team][1] * drawn[other][0] / drawn[other][1] / mean  # xG per shot in this pairing
            pace = own[team][1] / own[team][2] * drawn[other][1] / drawn[other][2] / base  # shots in this pairing
            gap, marks = 0, [(-1, None), *goals, (200, None)]
            for (start, side), (until, _) in zip(marks, marks[1:]):
                gap += 0 if side is None else 1 if side is home else -1
                mine = [s for s in taken if s["isHome"] is home and start < s["time"] <= until]
                total = sum(s["xg"] for s in mine)
                rows["trails" if gap < 0 else "leads" if gap else "level"].append((
                    number, late, total, sum(worth * clock[quarter(s)][0] / clock[quarter(s)][1] / mean for s in mine),
                    sum(pace * worth * n / count * clock[min(int(max(m - 1, 0) // 15), 5)][0] / clock[min(int(max(m - 1, 0) // 15), 5)][1] / mean
                        for m, n in when.items() if start < m <= until),
                    sum(s["shotType"] == "goal" for s in mine), len(mine)))
    for state in STATES:
        t = np.array(rows[state], float)
        ids = np.unique(t[:, 0], return_inverse=True)[1]
        print(f"{state}: {int(t[:, 6].sum())} shots, {t[:, 2].sum() / t[:, 6].sum():.4f} xG per shot, {ids.max() + 1} matches")
        for name, seen, expected in (("xG per shot", 2, 3), ("xG in total", 2, 4), ("goals against xG", 5, 2)):
            whole = ratio(t[:, seen], t[:, expected], ids)
            half = [t[t[:, 1] == part, seen].sum() / t[t[:, 1] == part, expected].sum() for part in (0, 1)]
            clear = (whole[1] > 1 and min(half) > 1) or (whole[2] < 1 and max(half) < 1)
            print(f"  {name}: {whole[0]:.3f} [{whole[1]:.3f}, {whole[2]:.3f}], before {half[0]:.3f}, after {half[1]:.3f}", "DIFFERENT" if clear else "no clear difference")


if __name__ == "__main__":
    main()
