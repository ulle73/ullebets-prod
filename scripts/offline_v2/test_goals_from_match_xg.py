"""Goals to expect where there is no shot map: is the xG of the whole match a better base than the goals alone? Read only.

`goal_rates` in teamprofiles/habits.py takes xG from the shot map and falls back on goals only. Championship and Eredivisie have no shot
maps, but both teams' xG is among the match statistics. Weights as in habits.py (xG .8, trust 6), nothing is fitted here.
Loss: the Poisson loss of both teams' goals in the match, from earlier matches only.
Gate, set before the first run:
  1. Championship and Eredivisie: match xG has lower loss than goals alone, z >= 2 with the match as the unit;
  2. the seven first leagues from 2026-09-15: match xG where the map is missing does not have higher loss than now;
  3. Championship and Eredivisie, the better of the two: lower loss than the league mean, z >= 2, and every fifth of the forecasts at
     most 10 % or 2.5 standard errors off. If this fails the goals, and the live 1X2 built on them, are hidden in the two leagues.
Usage: python scripts/offline_v2/test_goals_from_match_xg.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_live_goals import before  # noqa: E402
from test_team_habits import SPLIT, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.support.added_leagues import ADDED_LEAGUES  # noqa: E402
from ullebets_v2.teamprofiles.habits import GOAL_TRUST, GOALS_FROM_XG, MIN_MATCH_SHOTS  # noqa: E402


def score(gain: list[float]) -> str:
    each = np.array(gain)
    return f"n {len(each)}, gain {each.mean():+.4f}, z {each.mean() / each.std(ddof=1) * np.sqrt(len(each)):+.2f}"


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    shots, _, results, _ = load(database)
    results = {k: r for k, r in results.items() if r.get("home_score") is not None and r.get("away_score") is not None}
    order = sorted(results, key=lambda k: results[k]["start_time"])
    xg: dict[str, dict] = defaultdict(dict)
    for r in database.match_stats_canonical.find({"stat_key": "expectedGoals", "period": "ALL", "scope": {"$in": ["home", "away"]}},
                                                 {"_id": 0, "match_key": 1, "scope": 1, "actual_value": 1}):
        if r["actual_value"] is not None:
            xg[r["match_key"]][r["scope"]] = float(r["actual_value"])
    mapped = {k for k, rows in shots.items() if sum(s.get("xg") is not None for s in rows) >= MIN_MATCH_SHOTS}
    # The whole match as eight equal shots a side, which `before` adds up to the same number.
    filled = {**shots, **{k: [{"isHome": side == "home", "xg": v[side] / 8} for side in ("home", "away") for _ in range(8)]
                          for k, v in xg.items() if k in results and k not in mapped and len(v) == 2}}
    goals, matched = (before(order, results, s, GOALS_FROM_XG, GOAL_TRUST) for s in (shots, filled))
    cut = SPLIT.replace(tzinfo=None) if results[order[0]]["start_time"].tzinfo is None else SPLIT
    real = lambda k: (results[k]["home_score"], results[k]["away_score"])  # noqa: E731
    loss = lambda k, rate: sum(m - y * np.log(m) for m, y in zip(rate, real(k)))  # noqa: E731
    added = [k for k in goals if results[k]["league_key"] in ADDED_LEAGUES]
    first = [k for k in goals if results[k]["league_key"] not in ADDED_LEAGUES and results[k]["start_time"] >= cut]
    print("without a shot map but with match xG:", sum(k not in mapped and len(xg.get(k, {})) == 2 for k in results), "of", len(results))
    print("1. two leagues, match xG against goals alone:", score([loss(k, goals[k][0]) - loss(k, matched[k][0]) for k in added]))
    print("2. seven leagues, match xG against now:", score([loss(k, goals[k][0]) - loss(k, matched[k][0]) for k in first]))
    for name, rates in (("goals alone", goals), ("match xG", matched)):
        print(f"3. two leagues, {name} against the league mean:", score([loss(k, rates[k][1]) - loss(k, rates[k][0]) for k in added]))
        mean, scored = np.array([x for k in added for x in rates[k][0]]), np.array([x for k in added for x in real(k)], float)
        bands, fits = [], True
        for i in np.array_split(np.argsort(mean), 5):
            off, error = scored[i].mean() - mean[i].mean(), scored[i].std(ddof=1) / np.sqrt(len(i))
            fits &= bool(abs(off) <= max(.1 * mean[i].mean(), 2.5 * error))
            bands.append(f"{mean[i].mean():.2f}/{scored[i].mean():.2f}")
        print("   fifths forecast/real", " ".join(bands), "| fits" if fits else "| off")


if __name__ == "__main__":
    main()
