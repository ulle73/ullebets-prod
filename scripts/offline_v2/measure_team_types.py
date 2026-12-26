"""Do teams really come in types: late scorers, draw specialists, giant killers, second-half teams, teams with many goals? Read only.

Written before the numbers were seen. Every other match of a team forms one half, the rest the other, home and away counted apart so that both halves
have the same mix. A type is real if a team that has it in one half has it in the other. From each half the mean of the league is taken away.
  late goals     share of a team's own goals from minute 76
  late conceded  the same for goals against
  second half    goal difference after half time minus before, per match
  draws          share of matches that end level
  many goals     goals by both teams per match
  giant killer   goal difference against the better half of the league minus against the worse half. Better and worse by goal difference per match,
                 all matches. High: does relatively better against the good teams than the rest of the league does
  many shots     shots by both teams per match, a check: known to last
Teams with 20 matches or more, and for the shares of goals 8 goals or more in each half.
  YES   the halves agree: correlation above 0 with its whole 95 % interval, teams drawn again
  NO    the whole interval lies below 0.3
  OPEN  anything else
Seven types are looked at; about one in seven to twenty can come out as YES by chance at the edge, so YES also needs z of 2.6 or more (Fisher).
Also printed: the top quarter in one half and what the same teams did in the other, both ways.
Usage: python scripts/offline_v2/measure_team_types.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_team_habits import goals_of, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

RNG = np.random.default_rng(1)
WRONG = {"sofascore:16421065"}


def agree(p: np.ndarray) -> float:
    return float(np.corrcoef(p[:, 0], p[:, 1])[0, 1])


def report(name: str, halves: dict[tuple, list], per: int, digits: int) -> None:
    """halves: (league, team) -> two values, one for each half of its matches."""
    leagues = {league for league, _ in halves}
    level = {league: np.mean([v for (key, _), v in halves.items() if key == league], axis=0) for league in leagues}
    raw = np.array([v for v in halves.values()], float)
    p = np.array([np.array(v) - level[league] for (league, _), v in halves.items()], float)
    r = agree(p)
    low, high = np.percentile([agree(p[RNG.integers(0, len(p), len(p))]) for _ in range(4000)], [2.5, 97.5])
    z = np.arctanh(r) * np.sqrt(len(p) - 3)
    verdict = "YES" if low > 0 and z >= 2.6 else "NO" if high < 0.3 else "OPEN"
    tops = [(p[p[:, a] >= np.quantile(p[:, a], 0.75), a].mean(), p[p[:, a] >= np.quantile(p[:, a], 0.75), 1 - a].mean()) for a in (0, 1)]
    here, there = np.mean(tops, axis=0) * per
    print(f"{name} | {len(p)} teams | {r:+.2f} [{low:+.2f},{high:+.2f}] z {z:.1f} | league {raw.mean() * per:.{digits}f} | "
          f"top quarter {here:+.{digits}f}, same teams in the other half {there:+.{digits}f} | {verdict}")


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    _, incidents, results, _ = load(database)
    shots = defaultdict(dict)
    for r in database.match_stats_canonical.find({"scope": {"$in": ["home", "away"]}, "period": "ALL", "stat_key": "totalShots"},
                                                 {"_id": 0, "match_key": 1, "scope": 1, "actual_value": 1}):
        if isinstance(r["actual_value"], (int, float)):
            shots[r["match_key"]][r["scope"]] = r["actual_value"]
    games = defaultdict(lambda: {"home": [], "away": []})
    used = 0
    for key, r in sorted(results.items(), key=lambda kv: str(kv[1].get("start_time"))):
        if key in WRONG or None in (r.get("home_score"), r.get("away_score"), r.get("home_team_key"), r.get("away_team_key")):
            continue
        final = [int(r["home_score"]), int(r["away_score"])]
        goals = goals_of(incidents.get(key, []))
        whole = [sum(bool(h) for _, h in goals), sum(not h for _, h in goals)] == final and (incidents.get(key) or final == [0, 0])
        used += bool(whole)
        for side, other, mine in (("home", "away", True), ("away", "home", False)):
            own, against = final if mine else final[::-1]
            game = {"own": own, "against": against, "other": r[f"{other}_team_key"], "shots": sum(shots[key].values()) if len(shots[key]) == 2 else None, "times": None}
            if whole:
                game["times"] = ([t for t, h in goals if bool(h) == mine], [t for t, h in goals if bool(h) != mine])
            games[r["league_key"], r[f"{side}_team_key"]][side].append(game)
    teams = {k: v for k, v in games.items() if len(v["home"]) + len(v["away"]) >= 20}
    print("matches with every goal timed:", used, "| teams with 20 matches:", len(teams), dict(Counter(league for league, _ in teams)))
    quality = {k: np.mean([g["own"] - g["against"] for s in v.values() for g in s]) for k, v in teams.items()}
    middle = {league: np.median([q for (key, _), q in quality.items() if key == league]) for league, _ in quality}

    def halves(value) -> dict:
        out = {}
        for k, v in teams.items():
            both = [value(k, v["home"][h::2] + v["away"][h::2]) for h in (0, 1)]
            if None not in both:
                out[k] = both
        return out

    def late(which: int):
        def value(_, rows):
            times = [t for g in rows if g["times"] for t in g["times"][which]]
            return sum(t > 75 for t in times) / len(times) if len(times) >= 8 else None
        return value

    def second(_, rows):
        d = [sum(1 if t > 45 else -1 for t in g["times"][0]) - sum(1 if t > 45 else -1 for t in g["times"][1]) for g in rows if g["times"]]
        return float(np.mean(d)) if len(d) >= 8 else None

    def killer(k, rows):
        good, bad = [], []
        for g in rows:
            q = quality.get((k[0], g["other"]))
            if q is not None:
                (good if q >= middle[k[0]] else bad).append(g["own"] - g["against"])
        return float(np.mean(good) - np.mean(bad)) if min(len(good), len(bad)) >= 4 else None

    def total(_, rows):
        found = [g["shots"] for g in rows if g["shots"] is not None]
        return float(np.mean(found)) if len(found) >= 8 else None

    print("type | teams | halves agree | league | top quarter | verdict")
    report("late goals, %", halves(late(0)), 100, 1)
    report("late conceded, %", halves(late(1)), 100, 1)
    report("second half, goals", halves(second), 1, 2)
    report("draws, %", halves(lambda _, rows: float(np.mean([g["own"] == g["against"] for g in rows]))), 100, 1)
    report("many goals", halves(lambda _, rows: float(np.mean([g["own"] + g["against"] for g in rows]))), 1, 2)
    report("giant killer, goals", halves(killer), 1, 2)
    report("many shots", halves(total), 1, 1)


if __name__ == "__main__":
    main()
