"""Four common beliefs about kinds of matches, on our own results. Read only.

Written before the numbers were seen. Goals in a match are compared with the average of the league, so that a league with many goals does not decide.
  strong at home  a team's home edge is its goal difference at home minus away, halved, less the same number for the league. Every other home match and
                  every other away match of a team form one half, the rest the other. True if the halves agree: correlation above 0 with its 95 %
                  interval. "No" if the whole interval lies below 0.3. Teams with at least 10 home and 10 away matches. Goals, and shots.
                  (First written as before and after 2026-09-15. Only 13 teams had enough matches before, nothing was printed, so the halves were
                  chosen instead before any result was seen.)
  lunch           European leagues, kickoff before 14:00 local time, against later kickoffs the same league.
  after a break   both teams at least 12 days since their last match in the league, against both at most 9 days.
  top matches     both teams in the best quarter of the league by points a match so far (at least 8 matches each), against all other such matches.
The interval is 95 %, matches (teams for the first one) drawn again. A belief is true or false only if the interval leaves out no effect.
Otherwise: "no" if the whole interval lies within a quarter of a goal of nothing, "open" if it does not.
Usage: python scripts/offline_v2/measure_match_beliefs.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_bets_together import matches  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

ZONES = {"premier-league": "Europe/London", "championship": "Europe/London", "la-liga": "Europe/Madrid", "serie-a": "Europe/Rome",
         "bundesliga": "Europe/Berlin", "ligue-1": "Europe/Paris", "eredivisie": "Europe/Amsterdam"}
RNG = np.random.default_rng(1)


def again(values: np.ndarray) -> np.ndarray:
    return values[RNG.integers(0, len(values), len(values))]


def compare(name: str, rows: list[tuple[dict, bool]], level: dict, what: str = "goals") -> None:
    def total(m: dict) -> float | None:
        a, b = m["real"].get((what, "home")), m["real"].get((what, "away"))
        return None if a is None or b is None else a + b - level[m["league"], what]
    one = np.array([v for m, hit in rows if hit and (v := total(m)) is not None])
    other = np.array([v for m, hit in rows if not hit and (v := total(m)) is not None])
    if len(one) < 20:
        print(f"{name}, {what}: only {len(one)} matches")
        return
    low, high = np.percentile([again(one).mean() - again(other).mean() for _ in range(4000)], [2.5, 97.5])
    plain = [sum(m["real"][what, s] for s in ("home", "away")) for m, hit in rows if hit and (what, "home") in m["real"] and (what, "away") in m["real"]]
    print(f"{name}, {what}: {np.mean(plain):.2f} a match, {one.mean() - other.mean():+.2f} [{low:+.2f}, {high:+.2f}] against the others, {len(one)} / {len(other)} matches")


def home_edge(rows: list[dict], what: str) -> None:
    gaps: dict = defaultdict(lambda: {"home": [], "away": []})
    for m in rows:
        a, b = m["real"].get((what, "home")), m["real"].get((what, "away"))
        if a is not None and b is not None:
            gaps[m["league"], m["teams"]["home"]]["home"].append(a - b)
            gaps[m["league"], m["teams"]["away"]]["away"].append(b - a)
    raw = {team: [(np.mean(g["home"][half::2]) - np.mean(g["away"][half::2])) / 2 for half in (0, 1)] for team, g in gaps.items()
           if min(len(g["home"]), len(g["away"])) >= 10}
    level = {league: np.mean([v for (key, _), v in raw.items() if key == league], axis=0) for league, _ in raw}
    pairs = np.array([np.array(v) - level[league] for (league, _), v in raw.items()])

    def agree(p: np.ndarray) -> float:
        return float(np.corrcoef(p[:, 0], p[:, 1])[0, 1])
    low, high = np.percentile([agree(again(pairs)) for _ in range(4000)], [2.5, 97.5])
    best = pairs[pairs[:, 0] >= np.quantile(pairs[:, 0], 0.75)]
    print(f"strong at home, {what}: the halves agree {agree(pairs):+.2f} [{low:+.2f}, {high:+.2f}], {len(pairs)} teams; the strongest quarter in one half "
          f"{best[:, 0].mean():+.2f}, in the other {best[:, 1].mean():+.2f}; the league itself {np.mean([np.mean(v) for v in raw.values()]):+.2f}")


def main() -> None:
    rows = matches(get_database(V2Config.from_env(ROOT)))
    level = {(league, what): float(np.mean([m["real"][what, "home"] + m["real"][what, "away"] for m in rows if m["league"] == league
                                            and (what, "home") in m["real"] and (what, "away") in m["real"]] or [0]))
             for league in {m["league"] for m in rows} for what in ("goals", "shots", "corners")}
    print(len(rows), "matches")
    for what in ("goals", "shots"):
        home_edge(rows, what)
    lunch, rest, top = [], [], []
    last: dict = {}
    points: dict = defaultdict(list)
    for m in rows:
        at = m["at"].replace("Z", "+00:00").replace(" ", "T", 1)
        start = datetime.fromisoformat(at)
        start = start if start.tzinfo else start.replace(tzinfo=ZoneInfo("UTC"))
        if m["league"] in ZONES:
            lunch.append((m, start.astimezone(ZoneInfo(ZONES[m["league"]])).hour < 14))
        home, away = m["teams"]["home"], m["teams"]["away"]
        if home in last and away in last:
            days = [(start - last[t]).total_seconds() / 86400 for t in (home, away)]
            if min(days) >= 12 and max(days) <= 30:
                rest.append((m, True))
            elif max(days) <= 9:
                rest.append((m, False))
        # points so far this season: a gap of more than 45 days starts a new one
        for t in (home, away):
            if t in last and (start - last[t]).days > 45:
                points[m["league"], t] = []
        table = {t: float(np.mean(p)) for (league, t), p in points.items() if league == m["league"] and len(p) >= 8}
        if home in table and away in table and len(table) >= 12:
            limit = sorted(table.values(), reverse=True)[len(table) // 4 - 1]
            top.append((m, table[home] >= limit and table[away] >= limit))
        a, b = m["real"]["goals", "home"], m["real"]["goals", "away"]
        points[m["league"], home].append(3 if a > b else 1 if a == b else 0)
        points[m["league"], away].append(3 if b > a else 1 if a == b else 0)
        last[home] = last[away] = start
    for what in ("goals", "shots", "corners"):
        compare("lunch", lunch, level, what)
        compare("after a break", rest, level, what)
        compare("top matches", top, level, what)


if __name__ == "__main__":
    main()
