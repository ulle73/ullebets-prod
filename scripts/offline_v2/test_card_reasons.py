"""Why teams get their yellow cards: fouls, arguing and time wasting. Read only.

Cards shown to a player. Fouls are "Foul", "Persistent fouling", "Off the ball foul", "Handball", "Simulation" and "Dangerous play". Cards without a
reason count among all cards only. Matches with a red card are left out of the first part.

Rules, written before the first run:
  score   cards while behind, level and ahead against what the same team would get in the same minutes: the rate of that minute, home or away, times the
          team's own level for that reason (pulled toward the mean by three cards). Shown if the difference is at least 10 %, the 99.5 % interval
          (whole matches drawn again, nine tries) leaves out zero difference, and the sign is the same before and after 2026-09-15.
  team    cards for arguing, for fouls and for time wasting per match, the team's own and its opponents', six tries. The method of test_team_habits.py:
          z of 4 or more, the same sign before and after, at least 1,000 team matches.
Usage: python scripts/offline_v2/test_card_reasons.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from datetime import UTC
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from measure_state_quality import SPLIT, STATES  # noqa: E402
from test_team_habits import goals_of, lasting, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

GROUPS = {"Argument": "arguing", "Time wasting": "time wasting",
          **dict.fromkeys(("Foul", "Persistent fouling", "Off the ball foul", "Handball", "Simulation", "Dangerous play"), "fouls")}
KINDS, LAST, PULL = ("all", "fouls", "arguing", "time wasting"), 90, 3


def main() -> None:
    _, incidents, results, _ = load(get_database(V2Config.from_env(ROOT)))
    rows, matches, left = defaultdict(list), [], Counter()
    for key, r in sorted(results.items(), key=lambda item: str(item[1]["start_time"])):
        events = incidents.get(key) or []
        cards = [i for i in events if i.get("incidentType") == "card" and not i.get("rescinded")]
        if not any(i.get("incidentType") == "substitution" for i in events) or any(i.get("time") is None for i in cards):
            left["no events"] += 1
            continue
        start = r["start_time"] if r["start_time"].tzinfo else r["start_time"].replace(tzinfo=UTC)
        yellow = [(min(int(i["time"]), LAST), i["isHome"], GROUPS.get(i.get("reason"))) for i in cards
                  if i.get("incidentClass") == "yellow" and (i.get("player") or {}).get("id") is not None and i["time"] >= 1]
        left["yellow cards not to a player"] += sum(i.get("incidentClass") == "yellow" and (i.get("player") or {}).get("id") is None for i in cards)
        for side, home in (("home", True), ("away", False)):
            other = "away" if home else "home"
            for kind in KINDS[1:]:
                n = float(sum(h is home and g == kind for _, h, g in yellow))
                for whose, team in (("for", side), ("against", other)):
                    rows[f"{kind}:{whose}"].append((r["league_key"], r[f"{team}_team_key"], start, n, 1.0, home))
        if any(i.get("incidentClass") != "yellow" for i in cards):
            left["red card"] += 1
            continue
        goals = goals_of(events)
        if len(goals) != (r.get("home_score") or 0) + (r.get("away_score") or 0):
            left["goals missing"] += 1
            continue
        for home in (True, False):
            lead = np.array([sum(1 if h is home else -1 for t, h in goals if t < m) for m in range(1, LAST + 1)])
            counted = {kind: np.zeros(LAST) for kind in KINDS}
            for m, h, group in yellow:
                if h is home:
                    counted["all"][m - 1] += 1
                    if group:
                        counted[group][m - 1] += 1
            matches.append((key, r["home_team_key" if home else "away_team_key"], home, str(start)[:10] >= SPLIT, np.sign(lead) + 1, counted))
    print(len(matches) // 2, "matches without a red card, left out:", dict(left))
    rng = np.random.default_rng(1)
    late, order = np.array([m[3] for m in matches]), np.array([m[0] for m in matches])
    keys, index = np.unique(order, return_inverse=True)
    for kind in KINDS:
        rate = {home: np.mean([m[5][kind] for m in matches if m[2] is home], axis=0) for home in (True, False)}
        own = defaultdict(lambda: np.zeros(2))
        for _, team, home, _, _, counted in matches:
            own[team] += counted[kind].sum(), rate[home].sum()
        level = {team: (seen + PULL) / (usual + PULL) for team, (seen, usual) in own.items()}
        for number, state in enumerate(STATES):
            seen = np.array([m[5][kind][m[4] == number].sum() for m in matches])
            usual = np.array([rate[m[2]][m[4] == number].sum() * level[m[1]] for m in matches])
            by = np.c_[np.bincount(index, seen), np.bincount(index, usual)]
            draws = [(lambda x: x[0] / x[1])(by[rng.integers(0, len(keys), len(keys))].sum(0)) for _ in range(4000)]
            low, high = np.percentile(draws, [.25, 99.75])
            whole, parts = seen.sum() / usual.sum(), [seen[late == part].sum() / usual[late == part].sum() for part in (False, True)]
            passed = kind != "all" and abs(whole - 1) >= .1 and not low <= 1 <= high and (parts[0] - 1) * (parts[1] - 1) > 0
            print("PASS" if passed else "    " if kind == "all" else "fail", f"{kind:13}{state:8}{seen.sum():6.0f} cards, {whole:.2f} [{low:.2f}, {high:.2f}], "
                  f"before {parts[0]:.2f}, after {parts[1]:.2f}")
    for name, data in rows.items():
        v = lasting(data)
        print("PASS" if v["matches"] >= 1000 and v.get("z", 0) >= 4 and v["before"] > 0 and v["after"] > 0 else "fail", f"{name:22}", v)


if __name__ == "__main__":
    main()
