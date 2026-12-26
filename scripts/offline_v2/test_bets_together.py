"""Do two bets on the same match go in together more often than their own chances say? Read only.

Written before the numbers were seen.
  Bets     over the half line next to what the team was expected to do, both teams over 2.5 goals, both teams score, a team wins.
  Expected the league's average at the venue, plus how far the team lies above it and how far the opponent lets others above it, from
           earlier matches only (the 20 last, pulled towards the league as if ten more average matches had been played). Five matches needed.
  Chance   a logistic curve on what was expected, fitted before 2026-09-15. Its level alone is moved to fit the later matches, so that a
           season with more shots is not mistaken for bets that belong together. Strong teams are therefore already in the chances.
  Factor   how often both went in, divided by the product of the two chances. 1 is no connection.
  Test     the factor from the matches before the date, used on the matches after it.
             TOGETHER / AGAINST  the factor describes the later matches better than no connection does (log score, 95 % interval, whole
                                 matches drawn again) and the later factor has the same direction
             NO CONNECTION       both factors lie within 0.93 and 1.07 and the later interval covers 1
             OPEN                anything else, not shown
Not tested against odds: Unibet's price for two bets together is not saved.
Usage: python scripts/offline_v2/test_bets_together.py
"""
from __future__ import annotations

import sys
from collections import defaultdict, deque
from math import floor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src")]

from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

SPLIT, LAST, PULL, LEAST, DRAWS = "2026-09-15", 20, 10, 5, 2000
STATS = {"totalShots": "shots", "shotsOnGoal": "target", "cornerKicks": "corners", "fouls": "fouls", "yellowCards": "cards",
         "offsides": "offsides", "goalkeeperSaves": "saves"}
NAMES = [*STATS.values(), "goals"]
# own: the team, opp: its opponent, match: both teams together
PAIRS = [
    ("own shots", "own corners"), ("own shots", "own target"), ("own target", "own corners"), ("own shots", "own goals"),
    ("own target", "own goals"), ("own corners", "own goals"), ("own shots", "own win"), ("own target", "own win"), ("own corners", "own win"),
    ("own fouls", "own cards"), ("own cards", "own win"), ("own fouls", "own win"), ("own offsides", "own shots"),
    ("own shots", "opp shots"), ("own corners", "opp corners"), ("own cards", "opp cards"), ("own target", "opp saves"),
    ("own shots", "opp cards"), ("own shots", "opp fouls"),
    ("match shots", "match corners"), ("match shots", "match over25"), ("match target", "match over25"), ("match corners", "match over25"),
    ("match cards", "match over25"), ("match fouls", "match cards"), ("match shots", "match cards"), ("match corners", "match cards"),
    ("match shots", "match btts"),
]


def matches(database) -> list[dict]:
    found = defaultdict(dict)
    for r in database.match_stats_canonical.find({"scope": {"$in": ["home", "away"]}, "period": "ALL", "stat_key": {"$in": [*STATS]}},
                                                 {"_id": 0, "match_key": 1, "stat_key": 1, "scope": 1, "actual_value": 1}):
        if isinstance(r["actual_value"], (int, float)):
            found[r["match_key"]][STATS[r["stat_key"]], r["scope"]] = float(r["actual_value"])
    out = []
    for r in database.match_results_canonical.find({}, {"_id": 0, "match_key": 1, "league_key": 1, "start_time": 1, "home_team_key": 1, "away_team_key": 1,
                                                        "home_score": 1, "away_score": 1}):
        if None in (r.get("home_score"), r.get("away_score"), r.get("start_time"), r.get("home_team_key"), r.get("away_team_key")):
            continue
        real = {**found.get(r["match_key"], {}), ("goals", "home"): float(r["home_score"]), ("goals", "away"): float(r["away_score"])}
        out.append({"key": r["match_key"], "league": r["league_key"], "day": str(r["start_time"])[:10], "at": str(r["start_time"]),
                    "teams": {"home": r["home_team_key"], "away": r["away_team_key"]}, "real": real})
    return sorted(out, key=lambda m: m["at"])


def add_expected(rows: list[dict]) -> None:
    league = defaultdict(lambda: [0.0, 0])
    gaps = defaultdict(lambda: deque(maxlen=LAST))
    for m in rows:
        m["expected"] = {}
        base = {(n, s): league[m["league"], n, s] for n in NAMES for s in ("home", "away")}
        for (n, s), (total, count) in base.items():
            other = "away" if s == "home" else "home"
            own, given = gaps[m["teams"][s], n, "for"], gaps[m["teams"][other], n, "against"]
            if count >= 30 and len(own) >= LEAST and len(given) >= LEAST:
                m["expected"][n, s] = max(total / count + sum(own) / (len(own) + PULL) + sum(given) / (len(given) + PULL), 0.1)
        for n in NAMES:
            if (n, "home") not in m["real"] or (n, "away") not in m["real"]:
                continue
            for s, other in (("home", "away"), ("away", "home")):
                total, count = base[n, s]
                if count >= 30:
                    gap = m["real"][n, s] - total / count
                    gaps[m["teams"][s], n, "for"].append(gap)
                    gaps[m["teams"][other], n, "against"].append(gap)
            for s in ("home", "away"):
                league[m["league"], n, s][0] += m["real"][n, s]
                league[m["league"], n, s][1] += 1


def bet(m: dict, name: str, side: str) -> tuple[list[float], bool] | None:
    """What was expected and whether the bet went in."""
    who, what = name.split()
    other = "away" if side == "home" else "home"
    real, expected = m["real"], m["expected"]
    if what in ("win", "over25", "btts"):
        if ("goals", "home") not in expected or ("goals", "away") not in expected:
            return None
        a, b = expected["goals", side], expected["goals", other]
        if what == "win":
            return [a - b, float(side == "home")], real["goals", side] > real["goals", other]
        if what == "over25":
            return [a + b, 0.0], real["goals", side] + real["goals", other] > 2.5
        return [min(a, b), a + b], min(real["goals", side], real["goals", other]) > 0
    sides = {"own": [side], "opp": [other], "match": ["home", "away"]}[who]
    if any((what, s) not in expected or (what, s) not in real for s in sides):
        return None
    mean = sum(expected[what, s] for s in sides)
    line = floor(mean) + 0.5
    return [(mean - line) / mean ** 0.5, mean ** -0.5], sum(real[what, s] for s in sides) > line


def curve(x: np.ndarray, y: np.ndarray, start: np.ndarray | None = None, level_only: bool = False) -> np.ndarray:
    full = np.c_[np.ones(len(x)), x]
    w = np.zeros(full.shape[1]) if start is None else start.copy()
    use = slice(0, 1) if level_only else slice(None)
    for _ in range(30):
        p = 1 / (1 + np.exp(-full @ w))
        z = full[:, use]
        w[use] += np.linalg.solve((z * (p * (1 - p))[:, None]).T @ z + 1e-6 * np.eye(z.shape[1]), z.T @ (y - p))
    return w


def chance(x: np.ndarray, w: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-(np.c_[np.ones(len(x)), x] @ w)))


def main() -> None:
    rows = matches(get_database(V2Config.from_env(ROOT)))
    add_expected(rows)
    print(len(rows), "matches,", sum(m["day"] >= SPLIT for m in rows), "after the split")
    for one, two in PAIRS:
        got = []
        for i, m in enumerate(rows):
            for side in (("home",) if one.startswith("match") else ("home", "away")):
                a, b = bet(m, one, side), bet(m, two, side)
                if a and b:
                    got.append((i, m["day"] >= SPLIT, *a, *b))
        late = np.array([g[1] for g in got])
        ids = np.array([g[0] for g in got])
        xa, xb = np.array([g[2] for g in got]), np.array([g[4] for g in got])
        ya, yb = np.array([g[3] for g in got], float), np.array([g[5] for g in got], float)
        wa, wb = curve(xa[~late], ya[~late]), curve(xb[~late], yb[~late])
        both, plain = ya * yb, np.zeros(len(got))
        plain[~late] = chance(xa[~late], wa) * chance(xb[~late], wb)
        plain[late] = chance(xa[late], curve(xa[late], ya[late], wa, True)) * chance(xb[late], curve(xb[late], yb[late], wb, True))
        before, after = both[~late].sum() / plain[~late].sum(), both[late].sum() / plain[late].sum()
        with_factor = np.clip(plain * before, 1e-4, 0.999)
        gain = both * np.log(with_factor / plain) + (1 - both) * np.log((1 - with_factor) / (1 - plain))
        where = defaultdict(list)
        for j in np.flatnonzero(late):
            where[ids[j]].append(j)
        groups = list(where.values())
        table = np.array([[gain[g].sum(), both[g].sum(), plain[g].sum(), len(g)] for g in groups])
        rng = np.random.default_rng(1)
        drawn = np.array([table[rng.integers(0, len(table), len(table))].sum(0) for _ in range(DRAWS)])
        g_low, g_high = np.percentile(drawn[:, 0] / drawn[:, 3], [2.5, 97.5])
        f_low, f_high = np.percentile(drawn[:, 1] / drawn[:, 2], [2.5, 97.5])
        if g_low > 0 and (before - 1) * (after - 1) > 0:
            verdict = "TOGETHER" if before > 1 else "AGAINST"
        elif all(0.93 <= f <= 1.07 for f in (before, after)) and f_low <= 1 <= f_high:
            verdict = "NO CONNECTION"
        else:
            verdict = "OPEN"
        yes, no = yb[ya == 1].mean(), yb[ya == 0].mean()
        print(f"{one:15} + {two:14} {verdict:13} factor {before:.2f} -> {after:.2f} [{f_low:.2f}, {f_high:.2f}]  gain {1000 * gain[late].mean():+.2f} "
              f"[{1000 * g_low:+.2f}, {1000 * g_high:+.2f}] /1000  second in when first in {100 * yes:.0f} %, else {100 * no:.0f} %  "
              f"n {(~late).sum()}/{late.sum()} in {len(set(ids[~late]))}/{len(groups)} matches")


if __name__ == "__main__":
    main()
