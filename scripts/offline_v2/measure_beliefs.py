"""What the stored matches say about common beliefs in football betting. Read only, describes and does not forecast.

Seven leagues, matches whose goal events add up to the result. Written before the numbers were seen:
  first goal    how often the team that scores first wins, draws and loses
  leads         how often a team that has led by one, and by two to nil, wins
  late goals    share of the goals per quarter of an hour; stoppage time is counted in the quarter it belongs to
  just scored   goals by the other team in the five minutes after a goal, against what its own scoring rate and the clock give
  red card      shots per minute after a team's first red card (minute 15 to 75), against its own average and the clock
  state         shots of a team while it trails, is level and leads, matches without a red card, against its own average and the clock
  most corners  how often the team with the most corners, shots and shots on goal wins
  venue         shots, corners and yellow cards at home and away
The interval is 95 %, with the match as the unit where it matters. A belief is called true or false only if the interval leaves out no effect.
Usage: python scripts/offline_v2/measure_beliefs.py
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
from ullebets_v2.teamprofiles.habits import MIN_MATCH_SHOTS  # noqa: E402

RED = ("red", "yellowRed")


def share(hits: int, n: int) -> str:
    p = hits / n
    return f"{100 * p:.1f} % +-{196 * (p * (1 - p) / n) ** .5:.1f} ({hits} of {n})"


def ratio(seen: list[float], expected: list[float]) -> str:
    """Seen / expected with an interval from drawing matches again."""
    a, b, rng = np.array(seen, float), np.array(expected, float), np.random.default_rng(1)
    draws = [a[i].sum() / b[i].sum() for i in (rng.integers(0, len(a), len(a)) for _ in range(2000))]
    low, high = np.percentile(draws, [2.5, 97.5])
    return f"{a.sum() / b.sum():.3f} [{low:.3f}, {high:.3f}], seen {a.sum():.0f}, expected {b.sum():.1f}, matches {len(a)}"


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    shots, incidents, results, stats = load(database)
    for found in stats.values():  # the source leaves out yellow cards when nobody got one
        if ("cornerKicks", "ALL", "home") in found and ("yellowCards", "ALL", "home") not in found and ("yellowCards", "ALL", "away") not in found:
            found["yellowCards", "ALL", "home"] = found["yellowCards", "ALL", "away"] = 0
    for r in database.match_stats_canonical.find({"scope": {"$in": ["home", "away"]}, "period": "ALL", "stat_key": {"$in": ["totalShots", "shotsOnGoal"]}},
                                                 {"_id": 0, "match_key": 1, "stat_key": 1, "scope": 1, "actual_value": 1}):
        stats[r["match_key"]][r["stat_key"], "ALL", r["scope"]] = r["actual_value"]
    matches = []
    for key, r in results.items():
        goals = sorted(goals_of(incidents.get(key, [])), key=lambda g: g[0])
        score = [sum(h for _, h in goals), sum(not h for _, h in goals)]
        final = [r.get("home_score"), r.get("away_score")]
        if incidents.get(key) and None not in final and score == [int(x) for x in final]:
            matches.append((key, r, goals, score))
    print("matches", len(matches), "of", len(results))

    first, led, two = Counter(), Counter(), Counter()
    for _, _, goals, score in matches:
        if goals:
            mine, other = (score if goals[0][1] else score[::-1])
            first["win" if mine > other else "draw" if mine == other else "loss"] += 1
        now, one, nil = [0, 0], set(), set()
        for _, home in goals:
            now[0 if home else 1] += 1
            if abs(now[0] - now[1]) == 1:
                one.add(now[0] > now[1])
            if sorted(now) == [0, 2]:
                nil.add(now[0] > now[1])
        for found, count in ((one, led), (nil, two)):
            for home in found:
                mine, other = (score if home else score[::-1])
                count["win" if mine > other else "draw" if mine == other else "loss"] += 1
    for name, count in (("scores first", first), ("has led by one", led), ("has led 2-0", two)):
        n = sum(count.values())
        print(f"{name}: " + ", ".join(f"{k} {share(count[k], n)}" for k in ("win", "draw", "loss")))

    events = [(min(i["time"], 45 if i["time"] <= 45 else 90), i) for key, *_ in matches for i in incidents[key] if i.get("incidentType") == "goal"]
    quarters = Counter(min(int((t - 1) // 15), 5) for t, _ in events)
    print("goals per quarter: " + ", ".join(f"{15 * q + 1}-{15 * q + 15}: {share(quarters[q], len(events))}" for q in range(6)))

    minute = Counter(int(min(t, 95)) for _, _, goals, _ in matches for t, _ in goals)
    total = sum(minute.values())
    scored, played = Counter(), Counter()
    for _, r, _, score in matches:
        for team, n in ((r["home_team_key"], score[0]), (r["away_team_key"], score[1])):
            scored[team] += n
            played[team] += 1
    for whose in ("other", "same"):
        seen, expected = [], []
        for _, r, goals, _ in matches:
            a = b = 0.0
            for t, home in goals:
                if t > 85 or 40 < t <= 45:
                    continue
                side = home if whose == "same" else not home
                team = r["home_team_key"] if side else r["away_team_key"]
                a += sum(t < u <= t + 5 and h is side for u, h in goals)
                b += scored[team] / played[team] * sum(minute[m] for m in range(int(t) + 1, int(t) + 6)) / total
            if b:
                seen.append(a)
                expected.append(b)
        print(f"goal by the {whose} team within five minutes of a goal, seen / expected: {ratio(seen, expected)}")

    usable = {k: v for k, v in shots.items() if k in results and len(v) >= MIN_MATCH_SHOTS}
    clock = Counter(int(min(s["time"], 95)) for v in usable.values() for s in v)
    every, own, drawn, games = sum(clock.values()), Counter(), Counter(), Counter()
    for key, v in usable.items():
        r = results[key]
        for home, team, other in ((True, r["home_team_key"], r["away_team_key"]), (False, r["away_team_key"], r["home_team_key"])):
            n = sum(s["isHome"] is home for s in v)
            own[team] += n
            drawn[other] += n
            games[team] += 1
    base = every / (2 * len(usable))
    ten, eleven, both, exp = [], [], [], []
    for key, v in usable.items():
        reds = sorted((i["time"], i["isHome"]) for i in incidents.get(key, []) if i.get("incidentType") == "card" and i.get("incidentClass") in RED
                      and isinstance(i.get("isHome"), bool) and (i.get("player") or {}).get("id") is not None)
        if not reds or not 15 <= reds[0][0] <= 75:
            continue
        t, home = reds[0]
        until = next((u for u, h in reds[1:]), 200)
        left = sum(n for m, n in clock.items() if t < m <= until) / every
        r = results[key]
        teams = (r["home_team_key"], r["away_team_key"])
        short, full = teams if home else teams[::-1]
        for out, side, team, against in ((ten, home, short, full), (eleven, not home, full, short)):
            level = own[team] / games[team] * drawn[against] / games[against] / base
            out.append((sum(s["isHome"] is side and t < s["time"] <= until for s in v), level * left))
    for name, rows in (("team with ten men", ten), ("team with eleven men", eleven)):
        print(f"red card, shots by the {name}, seen / expected: {ratio([x[0] for x in rows], [x[1] for x in rows])}")
    print(f"red card, shots by both: {ratio([a[0] + b[0] for a, b in zip(ten, eleven)], [a[1] + b[1] for a, b in zip(ten, eleven)])}")

    state = {name: ([], []) for name in ("trails", "level", "leads")}
    for key, r, goals, _ in matches:
        v = usable.get(key)
        if not v or any(i.get("incidentType") == "card" and i.get("incidentClass") in RED for i in incidents[key]):
            continue
        for home, team, against in ((True, r["home_team_key"], r["away_team_key"]), (False, r["away_team_key"], r["home_team_key"])):
            level = own[team] / games[team] * drawn[against] / games[against] / base
            seen, expected, gap = Counter(), Counter(), 0
            marks = [(-1, None), *goals, (200, None)]
            for (t, side), (until, _) in zip(marks, marks[1:]):
                gap += 0 if side is None else 1 if side is home else -1
                name = "trails" if gap < 0 else "leads" if gap else "level"
                seen[name] += sum(s["isHome"] is home and t < s["time"] <= until for s in v)
                expected[name] += level * sum(n for m, n in clock.items() if t < m <= until) / every
            for name in expected:
                state[name][0].append(seen[name])
                state[name][1].append(expected[name])
    for name, (seen, expected) in state.items():
        print(f"shots while the team {name}, seen / expected: {ratio(seen, expected)} (team matches)")

    for stat in ("cornerKicks", "totalShots", "shotsOnGoal"):
        count = Counter()
        for key, _, _, score in matches:
            h, a = (stats[key].get((stat, "ALL", side)) for side in ("home", "away"))
            if h is not None and a is not None and h != a:
                mine, other = (score if h > a else score[::-1])
                count["win" if mine > other else "draw" if mine == other else "loss"] += 1
        n = sum(count.values())
        print(f"most {stat}: " + ", ".join(f"{k} {share(count[k], n)}" for k in ("win", "draw", "loss")))
    for stat in ("totalShots", "cornerKicks", "yellowCards"):
        pairs = np.array([(stats[k][stat, "ALL", "home"], stats[k][stat, "ALL", "away"]) for k, *_ in matches
                          if None not in (stats[k].get((stat, "ALL", "home")), stats[k].get((stat, "ALL", "away")))], float)
        gap = pairs[:, 0] - pairs[:, 1]
        print(f"venue {stat}: home {pairs[:, 0].mean():.2f}, away {pairs[:, 1].mean():.2f}, gap {gap.mean():+.2f} +-{1.96 * gap.std(ddof=1) / len(gap) ** .5:.2f}, matches {len(gap)}")
    wins = Counter("home" if s[0] > s[1] else "away" if s[1] > s[0] else "draw" for *_, s in matches)
    print("results: " + ", ".join(f"{k} {share(wins[k], len(matches))}" for k in ("home", "draw", "away")))


if __name__ == "__main__":
    main()
