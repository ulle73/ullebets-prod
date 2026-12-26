"""Can yellow cards left in a match be foretold live from the clock, the score and the cards so far? Read only.

Same steps, clocks and split as test_live_shots.py, for each team's yellow cards. Before the match: league mean at the venue times the
team's own earlier cards and those its opponent draws, with the weights of teamprofiles/habits.py (30 and 20). Matches with a red card
before the clock time are left out, and those whose card events do not add up to the stored statistic.
The statistic counts a second yellow but no cards to coaches, and so does this. The first run did neither and lost 257 matches; it failed too.
Gate, set before the first run, on matches from 2026-09-15 on, everything fitted on earlier ones:
  1. the full rule has lower log loss than the forecast from before kickoff, z >= 3 with the match as the unit;
  2. the chance of over is at most 3 points off in every tenth with more than 50 rows;
  3. the score itself helps: lower log loss than clock and cards so far without the score, z >= 2. Otherwise the score is not used.
Usage: python scripts/offline_v2/test_live_cards.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_live_shots import CLOCKS, study  # noqa: E402
from test_team_habits import SPLIT, goals_of, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import NEXT_COUNTS  # noqa: E402

RED = ("red", "yellowRed")


def rows_for(incidents: dict, results: dict, stats: dict) -> tuple[list[dict], Counter]:
    trusts = dict(zip(("for", "against"), NEXT_COUNTS["yellowCards"]))
    venue, teams, rows, dropped = defaultdict(lambda: [0.0, 0]), defaultdict(lambda: [0.0, 0.0]), [], Counter()
    for key, r in sorted(results.items(), key=lambda kv: kv[1]["start_time"]):
        events = incidents.get(key, [])
        real = [stats[key].get(("yellowCards", "ALL", side)) for side in ("home", "away")]
        if not events or None in real:
            dropped["no events or statistic"] += 1
            continue
        cards = [i for i in events if i.get("incidentType") == "card" and not i.get("rescinded") and isinstance(i.get("isHome"), bool)]
        times = {home: [min(i["time"], 95) for i in cards if i["isHome"] is home and i.get("incidentClass") in ("yellow", "yellowRed")
                        and (i.get("player") or {}).get("id") is not None] for home in (True, False)}
        if [len(times[True]), len(times[False])] != [int(x) for x in real]:
            dropped["cards do not add up"] += 1
            continue
        goals, reds = goals_of(events), [i["time"] for i in cards if i.get("incidentClass") in RED]
        sides = {True: r["home_team_key"], False: r["away_team_key"]}
        for home, team in sides.items():
            level = venue[r["league_key"], home]
            own, other = teams[team, "for"], teams[sides[not home], "against"]
            if level[1] >= 30 and own[1] >= 5 and other[1] >= 5:
                pre = level[0] / level[1]
                for (seen, n), trust in ((own, trusts["for"]), (other, trusts["against"])):
                    pre *= (seen + trust) / (n + trust)
                for clock in CLOCKS:
                    if not any(t <= clock for t in reds):
                        lead = sum(1 if h is home else -1 for t, h in goals if t <= clock)
                        rows.append({"match": key, "late": r["start_time"].replace(tzinfo=SPLIT.tzinfo) >= SPLIT, "clock": clock, "pre": pre,
                                     "lead": int(np.clip(lead, -2, 2)), "sofar": sum(t <= clock for t in times[home]),
                                     "left": sum(t > clock for t in times[home]), "times": times[home]})
        for home, team in sides.items():
            level = venue[r["league_key"], home]
            if level[1] >= 10:
                for name in ((team, "for"), (sides[not home], "against")):
                    teams[name][0] += len(times[home]) / (level[0] / level[1])
                    teams[name][1] += 1
        for home in sides:
            venue[r["league_key"], home][0] += len(times[home])
            venue[r["league_key"], home][1] += 1
    return rows, dropped


def main() -> None:
    _, incidents, results, stats = load(get_database(V2Config.from_env(ROOT)))
    rows, dropped = rows_for(incidents, results, stats)
    out = study("yellowCards", rows)
    print("left out", dict(dropped))
    print(json.dumps(out, ensure_ascii=False))
    helps = out["z"]["shots so far only"] >= 2
    print("rule", "PASSED" if out["passed"] else "failed", "| the score", "helps" if helps else "does not help")


if __name__ == "__main__":
    main()
