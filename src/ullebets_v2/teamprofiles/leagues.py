"""What a match looks like in a league: goals, results, shots, corners and cards per match, and which leagues differ."""
from __future__ import annotations

from math import sqrt
from typing import Any

STATS = ("totalShots", "shotsOnGoal", "cornerKicks", "yellowCards", "fouls")
# Nine leagues and ten numbers are compared at once, so a gap has to be three standard errors to be called clear.
CLEAR = 3.0


def league_numbers(results: list[dict[str, Any]], stats: dict[tuple[str, str, str, str], float]) -> dict[str, Any] | None:
    """Mean per match and its standard error. `stats` must hold the zeros the source leaves out (habits.with_zeros)."""
    played = [r for r in results if r.get("home_score") is not None and r.get("away_score") is not None]
    if len(played) < 2:
        return None
    goals = [(r["home_score"], r["away_score"]) for r in played]
    columns = {
        "goals": [h + a for h, a in goals], "over25": [h + a > 2.5 for h, a in goals], "bothScore": [h > 0 and a > 0 for h, a in goals],
        "homeWin": [h > a for h, a in goals], "draw": [h == a for h, a in goals],
    }
    for stat in STATS:
        sides = [(stats.get((str(r.get("match_key")), stat, "ALL", "home")), stats.get((str(r.get("match_key")), stat, "ALL", "away"))) for r in played]
        columns[stat] = [h + a for h, a in sides if h is not None and a is not None]
    numbers = {}
    for name, values in columns.items():
        if len(values) < 2:
            continue
        mean = sum(values) / len(values)
        numbers[name] = [round(mean, 4), round(sqrt(sum((v - mean) ** 2 for v in values) / (len(values) - 1) / len(values)), 5)]
    return {"matches": len(played), "from": min(str(r.get("source_date")) for r in played), "stats": numbers}


def compare(leagues: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Each number beside the mean of the other leagues: 1 clearly higher, -1 clearly lower, 0 could be chance."""
    out = {}
    for key, league in leagues.items():
        stats = {}
        for stat, (mean, error) in league["stats"].items():
            others = [other["stats"][stat] for name, other in leagues.items() if name != key and stat in other["stats"]]
            gap = mean - sum(m for m, _ in others) / len(others) if others else 0.0
            noise = sqrt(error**2 + sum(e**2 for _, e in others) / len(others) ** 2) if others else 0.0
            stats[stat] = {"value": mean, "clear": (1 if gap > 0 else -1) if noise and abs(gap) >= CLEAR * noise else 0}
        out[key] = {**league, "stats": stats}
    return out
