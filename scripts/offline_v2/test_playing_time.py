"""Do substitutions say who will be on the pitch next time? Read only.

The players are those the site lists as shooters: a shot in one of the team's last three matches, counted over the team's last ten matches that have
both a shot map and events. Off: taken off before minute 85, injuries included. On: came on as a substitute. Only earlier matches are used.

Rules, written before the first run, judged on matches from 2026-09-15 on (95 % intervals, whole teams drawn again):
  off     taken off in at least 5 of 10. Shown if at least a third (lower end) are taken off in the next match and the share is at least twice that of
          players taken off at most twice (lower end of the ratio at least 1.5), and both shares say the same before the split.
  on      came on in at least 4 of 10. The same limits, against players who came on at most once.
  minute  players taken off at least 4 times: the minute of the next time against their usual (median). Shown if the error is smaller than when the
          usual minute of the position is used, lower end above zero, both before and after the split.
  chance  no gate, a check of what the site says today: the chance of a shot in the next match against what happened, for players who often come on,
          often go off, and the rest. A fault if it is off by more than 3 points with |z| of 3 or more both before and after the split.
  bench   added after the first run, before its own: the match page gives the full chance to a player who is on the bench in a confirmed lineup. The
          chance against what happened for players who did come on, the kindest case, for some never come on. The chance is hidden for the bench if
          it is more than 10 points too high, lower end of the gap above 5, both before and after the split. On target the same.
Usage: python scripts/offline_v2/test_playing_time.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from measure_state_quality import SPLIT  # noqa: E402
from test_team_habits import load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import ON_TARGET, _shooters  # noqa: E402

KEPT, LATE, OFTEN_OFF, OFTEN_ON = 10, 85, 5, 4
rng = np.random.default_rng(1)


def spread(teams: dict, value) -> tuple[float, float, float]:
    """The value over all rows, and the 95 % interval when whole teams are drawn again."""
    keys = list(teams)
    whole = value([row for key in keys for row in teams[key]])
    draws = [value([row for i in rng.integers(0, len(keys), len(keys)) for row in teams[keys[i]]]) for _ in range(1000)]
    return whole, *np.nanpercentile(draws, [2.5, 97.5])


def share(rows: list, field: str, group: str) -> float:
    picked = [row[field] for row in rows if row["group"][field] == group]
    return sum(picked) / len(picked) if picked else float("nan")


def main() -> None:
    shots, incidents, results, _ = load(get_database(V2Config.from_env(ROOT)))
    past, rows, minutes = defaultdict(list), defaultdict(list), defaultdict(list)
    usual = defaultdict(list)  # position -> minutes off so far
    for key, r in sorted(results.items(), key=lambda item: (str(item[1]["start_time"]), item[0])):
        events = incidents.get(key)
        if not shots.get(key) or not events:
            continue
        late = str(r["start_time"])[:10] >= SPLIT
        for home, team in ((True, r["home_team_key"]), (False, r["away_team_key"])):
            own = [s for s in shots[key] if s.get("isHome") is home]
            subs = [i for i in events if i.get("incidentType") == "substitution" and i.get("isHome") is home]
            off = {(i.get("playerOut") or {}).get("id"): i.get("time") for i in subs}
            on = {(i.get("playerIn") or {}).get("id"): i.get("time") for i in subs}
            shooters = {(s.get("player") or {}).get("id") for s in own}
            accurate = {(s.get("player") or {}).get("id") for s in own if s.get("shotType") in ON_TARGET}
            before = past[team][-KEPT:]
            if len(before) == KEPT and subs:
                for row in _shooters([{"own": m["own"]} for m in before], True):
                    pid = row["playerId"]
                    went = [m["off"][pid] for m in before if m["off"].get(pid) is not None and m["off"][pid] < LATE]
                    came = sum(pid in m["on"] for m in before)
                    left = off.get(pid) is not None and off[pid] < LATE
                    rows[late, team].append({
                        "off": left, "on": pid in on, "shot": pid in shooters, "chance": row["nextShot"],
                        "target": pid in accurate, "targetChance": row["nextOnTarget"],
                        "group": {"off": "often" if len(went) >= OFTEN_OFF else "seldom" if len(went) <= 2 else "between",
                                  "on": "often" if came >= OFTEN_ON else "seldom" if came <= 1 else "between"}})
                    general = usual[row["position"]]
                    if left and len(went) >= 4 and len(general) >= 50:
                        minutes[late, team].append((abs(off[pid] - median(general)), abs(off[pid] - median(went))))
            past[team].append({"own": own, "off": off, "on": on})
            for i in subs:
                if (i.get("time") or 99) < LATE:
                    usual[(i.get("playerOut") or {}).get("position")].append(i["time"])
    for late in (False, True):
        part = "after" if late else "before"
        teams = {team: r for (when, team), r in rows.items() if when is late}
        everyone = [row for r in teams.values() for row in r]
        print(f"\n{part}: {len(everyone)} player matches, {len(teams)} teams")
        for field in ("off", "on"):
            print(f"  {field}:", Counter(row["group"][field] for row in everyone))
            for group in ("often", "between", "seldom"):
                print(f"    {group:8}", "{:.3f} [{:.3f}, {:.3f}]".format(*spread(teams, lambda x: share(x, field, group))))
            print("    ratio   ", "{:.2f} [{:.2f}, {:.2f}]".format(*spread(teams, lambda x: share(x, field, "often") / share(x, field, "seldom"))))
        gone = {team: r for (when, team), r in minutes.items() if when is late}
        print(f"  minute: {sum(map(len, gone.values()))} times, error with the position's minute, with the player's own",
              np.mean([row for r in gone.values() for row in r], axis=0).round(2),
              "gain {:.2f} [{:.2f}, {:.2f}]".format(*spread(gone, lambda x: float(np.mean([a - b for a, b in x])))))
        for name, pick in (("often on", lambda g: g["on"] == "often"), ("often off", lambda g: g["off"] == "often" and g["on"] != "often"),
                           ("the rest", lambda g: g["off"] != "often" and g["on"] != "often")):
            some = [row for row in everyone if pick(row["group"])]
            said, was = np.mean([row["chance"] for row in some]), np.mean([row["shot"] for row in some])
            z = (was - said) * len(some) / np.sqrt(sum(row["chance"] * (1 - row["chance"]) for row in some))
            print(f"  chance, {name:9}: {len(some):5}, said {said:.3f}, was {was:.3f}, z {z:.1f}")
        bench = {team: [row for row in r if row["on"]] for team, r in teams.items()}
        for field, chance in (("shot", "chance"), ("target", "targetChance")):
            some = [row for r in bench.values() for row in r]
            print(f"  bench, {field}: {len(some)} came on, said {np.mean([row[chance] for row in some]):.3f}, was {np.mean([row[field] for row in some]):.3f}, gap",
                  "{:.3f} [{:.3f}, {:.3f}]".format(*spread(bench, lambda x: float(np.mean([row[chance] - row[field] for row in x])))))


if __name__ == "__main__":
    main()
