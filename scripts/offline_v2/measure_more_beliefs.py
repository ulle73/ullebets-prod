"""Four more common beliefs in football betting on our own matches. Read only, describes and does not forecast.

Goals per minute: seven leagues, matches whose goal events add up to the result. Next match: every league with results.
Written before the numbers were seen:
  early goal   goals from minute 16 to the end after a goal in the first 15 minutes, against matches still 0-0 after 15
  0-0 at half  goals after the break when it is 0-0, against all other matches; also how often the second half has no goal and at least two
  heavy loss   a team's goal difference in the match after a loss by three or more, against its other matches, the opponent and the venue.
               The match before the loss is measured the same way, since a team that loses heavily may be weaker than its average says:
               the belief is judged on after minus before.
  heavy win    the same after a win by three or more
Only a next match within 30 days counts. Averages leave out the match itself and the heavy one, and need eight other matches.
The interval is 95 %, whole matches drawn again. A belief is called true or false only if the interval leaves out no effect.
Usage: python scripts/offline_v2/measure_more_beliefs.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_team_habits import goals_of, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

EARLY, HEAVY, DAYS, LEAST = 15, 3, 30, 8
RNG = np.random.default_rng(1)


def spread(draw) -> str:
    low, high = np.percentile([draw() for _ in range(4000)], [2.5, 97.5])
    return f"[{low:.2f}, {high:.2f}]"


def again(values: np.ndarray) -> np.ndarray:
    return values[RNG.integers(0, len(values), len(values))]


def compare(name: str, one: list[float], other: list[float]) -> None:
    a, b = np.array(one, float), np.array(other, float)
    print(f"{name}: {a.mean():.2f} ({len(a)} matches) against {b.mean():.2f} ({len(b)}), difference {a.mean() - b.mean():+.2f} "
          f"{spread(lambda: again(a).mean() - again(b).mean())}, ratio {a.mean() / b.mean():.2f} {spread(lambda: again(a).mean() / again(b).mean())}")


def main() -> None:
    _, incidents, results, _ = load(get_database(V2Config.from_env(ROOT)))
    early, late, level, other = [], [], [], []
    for key, r in results.items():
        goals = goals_of(incidents.get(key, []))
        if not incidents.get(key) or [sum(h for _, h in goals), sum(not h for _, h in goals)] != [r.get("home_score"), r.get("away_score")]:
            continue
        rest = sum(minute > EARLY for minute, _ in goals)
        (early if len(goals) > rest else late).append(rest)
        after = sum(minute > 45 for minute, _ in goals)
        (level if len(goals) == after else other).append(after)
    compare("goals after minute 15, early goal against 0-0", early, late)
    compare("goals after the break, 0-0 against the rest", level, other)
    for name, rows in (("0-0", np.array(level)), ("the rest", np.array(other))):
        print(f"  second half after {name}: no goal {100 * (rows == 0).mean():.1f} %, at least two {100 * (rows >= 2).mean():.1f} %")

    played = [r for r in sorted(results.values(), key=lambda r: str(r["start_time"])) if None not in (r.get("home_score"), r.get("away_score"))]
    home = defaultdict(list)
    for r in played:
        home[r["league_key"]].append(r["home_score"] - r["away_score"])
    edge = {league: float(np.mean(gaps)) for league, gaps in home.items()}
    teams: dict[str, list[dict]] = defaultdict(list)
    for r in played:
        gap = r["home_score"] - r["away_score"]
        for side, against, sign in (("home", "away", 1), ("away", "home", -1)):
            teams[r[f"{side}_team_key"]].append({"key": r["match_key"], "day": date.fromisoformat(str(r["start_time"])[:10]), "raw": sign * gap,
                                                 "gap": sign * (gap - edge[r["league_key"]]), "against": r[f"{against}_team_key"]})

    def beyond(team: str, match: dict, heavy: dict) -> float | None:
        own = [m["gap"] for m in teams[team] if m["key"] not in (match["key"], heavy["key"])]
        theirs = [m["gap"] for m in teams[match["against"]] if m["key"] not in (match["key"], heavy["key"])]
        return match["gap"] - np.mean(own) + np.mean(theirs) if min(len(own), len(theirs)) >= LEAST else None

    for name, sign in (("loss", -1), ("win", 1)):
        before, after, won = [], [], []
        for team, matches in teams.items():
            for i, heavy in enumerate(matches):
                if sign * heavy["raw"] < HEAVY:
                    continue
                for step, kept in ((-1, before), (1, after)):
                    if 0 <= i + step < len(matches) and abs((matches[i + step]["day"] - heavy["day"]).days) <= DAYS:
                        value = beyond(team, matches[i + step], heavy)
                        if value is not None:
                            kept.append(value)
                            if step == 1:
                                won.append(matches[i + 1]["raw"])
        a, b, won = np.array(after), np.array(before), np.array(won)
        print(f"heavy {name}: next match {a.mean():+.2f} goals beyond what is normal {spread(lambda: again(a).mean())} ({len(a)}), match before {b.mean():+.2f} "
              f"({len(b)}), after minus before {a.mean() - b.mean():+.2f} {spread(lambda: again(a).mean() - again(b).mean())}; "
              f"next match won {100 * (won > 0).mean():.0f} %, drawn {100 * (won == 0).mean():.0f} %, lost {100 * (won < 0).mean():.0f} %")


if __name__ == "__main__":
    main()
