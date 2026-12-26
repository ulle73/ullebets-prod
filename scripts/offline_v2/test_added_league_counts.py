"""Do the expected counts of the site hold in Championship and Eredivisie, which had no part in choosing them? Read only.

The weights are those of teamprofiles/habits.py, chosen on the seven first leagues. Nothing is fitted here.
Gate, set before the first run, on every match where both teams have enough earlier ones:
  1. all nine statistics together: lower squared error than the league mean, z >= 3 with the match as the unit;
  2. a statistic stays on the pages of these leagues only if its own squared error is lower than that of the league mean, and
     the mean count in every fifth of its forecasts is at most 6 % or 2.5 standard errors off, whichever is larger.
Usage: python scripts/offline_v2/test_added_league_counts.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import UTC
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

import test_match_counts as counts  # noqa: E402
from test_more_match_counts import gain  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.support.added_leagues import ADDED_LEAGUES  # noqa: E402
from ullebets_v2.teamprofiles.habits import NEXT_COUNTS, STAT_HABITS  # noqa: E402

TRUST = {**NEXT_COUNTS, **{stat: (STAT_HABITS[own][2], STAT_HABITS[drawn][2]) for stat, own, drawn in (
    ("totalShots", "shots", "shotsAgainst"), ("shotsOnGoal", "onTarget", "onTargetAgainst"), ("cornerKicks", "corners", "cornersAgainst"))}}


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    leagues = list(ADDED_LEAGUES)
    fields = {"_id": 0, "match_key": 1, "league_key": 1, "home_team_key": 1, "away_team_key": 1, "start_time": 1}
    results = {r["match_key"]: r for r in database.match_results_canonical.find({"league_key": {"$in": leagues}}, fields)
               if r.get("start_time") and r.get("home_team_key") and r.get("away_team_key")}
    found: dict[str, dict] = defaultdict(dict)
    for r in database.match_stats_canonical.find({"match_key": {"$in": list(results)}, "period": "ALL", "scope": {"$in": ["home", "away"]}},
                                                 {"_id": 0, "match_key": 1, "stat_key": 1, "scope": 1, "actual_value": 1}):
        if r["stat_key"] in TRUST and r["actual_value"] is not None:
            found[r["match_key"]][r["stat_key"], r["scope"]] = float(r["actual_value"])
    matches = sorted(({"key": key, "league": r["league_key"], "home": r["home_team_key"], "away": r["away_team_key"],
                       "start": r["start_time"].replace(tzinfo=r["start_time"].tzinfo or UTC), **found[key]}
                      for key, r in results.items() if key in found), key=lambda m: m["start"])
    print({league: sum(m["league"] == league for m in matches) for league in leagues}, "matches with counts")
    together: dict[str, list[float]] = defaultdict(list)
    for stat, trust in TRUST.items():
        chosen = [m for m in matches if (stat, "home") in m and (stat, "away") in m]
        if not chosen:
            print(f"{stat}: no counts stored")
            continue
        counts.TRUST[stat] = trust
        data = counts.rows_for(chosen, stat)
        each = gain(data)
        for number, value in zip(data[::2, 0].astype(int), each / each.std(ddof=1)):
            together[chosen[number]["key"]].append(value)
        mean, real = data[:, 2:5].sum(1), data[:, 5]
        fifths, fits = [], True
        for i in np.array_split(np.argsort(mean), 5):
            off, error = real[i].mean() - mean[i].mean(), real[i].std(ddof=1) / np.sqrt(len(i))
            fits &= bool(abs(off) <= max(.06 * mean[i].mean(), 2.5 * error))
            fifths.append(f"{mean[i].mean():.2f}/{real[i].mean():.2f}")
        share = 1 - ((real - mean) ** 2).sum() / ((real - data[:, 2]) ** 2).sum()
        z = each.mean() / each.std(ddof=1) * np.sqrt(len(each))
        print(f"{stat}: {len(each)} matches, z {z:.2f}, {100 * share:.1f} % less squared error, fifths forecast/real {' '.join(fifths)} | "
              f"{'stays' if share > 0 and fits else 'HIDE'}")
    total = np.array([sum(v) for v in together.values()])
    z = total.mean() / total.std(ddof=1) * np.sqrt(len(total))
    print(f"together: {len(total)} matches, z {z:.2f} | {'PASSED' if z >= 3 else 'failed'}")


if __name__ == "__main__":
    main()
