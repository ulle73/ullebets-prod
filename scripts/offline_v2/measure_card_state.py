"""Yellow cards by score and by time of the match. Read only, describes, no forecast.

Matches whose goal events add up to the result, whose card events add up to the stored statistic (cards to players, a second yellow
counts) and that have no red card. A card belongs to the score before it. Expected cards are the team's own average times what the opponent
draws, spread over the match as all cards are (clock by the minute).

Rules, written before the first run:
  state  "teams that trail are booked more" is true if the 95 % interval of seen / expected is above 1 and matches before and after
         2026-09-15 are both above 1. It is false if the interval is wholly below 1.10, so that ten percent more is ruled out. Else no verdict.
  time   "the cards come late" is true if the last quarter of an hour, stoppage time included, has more than a sixth of the cards, with
         the interval, before and after the same date. The same is said about the first half hour the other way round.
Matches are drawn again as whole matches.
Usage: python scripts/offline_v2/measure_card_state.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from measure_beliefs import RED  # noqa: E402
from measure_state_quality import SPLIT, ratio  # noqa: E402
from test_team_habits import goals_of, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402


def show(name: str, rows: list[tuple]) -> None:
    t = np.array(rows, float)
    ids = np.unique(t[:, 0], return_inverse=True)[1]
    whole = ratio(t[:, 2], t[:, 3], ids)
    half = [t[t[:, 1] == part, 2].sum() / t[t[:, 1] == part, 3].sum() for part in (0, 1)]
    print(f"{name}: {whole[0]:.3f} [{whole[1]:.3f}, {whole[2]:.3f}], before {half[0]:.3f}, after {half[1]:.3f}, seen {t[:, 2].sum():.0f}, matches {ids.max() + 1}")


def main() -> None:
    _, incidents, results, stats = load(get_database(V2Config.from_env(ROOT)))
    games, dropped = {}, Counter()
    for key, r in results.items():
        events, real = incidents.get(key, []), [stats[key].get(("yellowCards", "ALL", side)) for side in ("home", "away")]
        if not events or (None in real and ("cornerKicks", "ALL", "home") not in stats[key]):
            dropped["no events or statistic"] += 1
            continue
        if real == [None, None]:  # the source leaves out yellow cards when nobody got one
            real = [0, 0]
        goals = goals_of(events)
        if [sum(h for _, h in goals), sum(not h for _, h in goals)] != [r.get("home_score"), r.get("away_score")]:
            dropped["goals do not add up"] += 1
            continue
        cards = [i for i in events if i.get("incidentType") == "card" and not i.get("rescinded") and isinstance(i.get("isHome"), bool)]
        times = [(i["time"], i["isHome"]) for i in cards if i.get("incidentClass") in ("yellow", "yellowRed") and (i.get("player") or {}).get("id") is not None]
        if [sum(h for _, h in times), sum(not h for _, h in times)] != real:
            dropped["cards do not add up"] += 1
            continue
        if any(i.get("incidentClass") in RED for i in cards):
            dropped["red card"] += 1
            continue
        games[key] = goals, times
    own, drawn, clock = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0]), Counter()
    for key, (_, times) in games.items():
        teams = (results[key]["home_team_key"], results[key]["away_team_key"])
        for home, mine, other in ((True, *teams), (False, *teams[::-1])):
            n = sum(h is home for _, h in times)
            for cell in (own[mine], drawn[other]):
                cell[0] += n
                cell[1] += 1
        clock.update(int(min(t, 95)) for t, _ in times)
    every = sum(clock.values())
    base = every / (2 * len(games))
    print(len(games), "matches,", every, "cards,", f"{base:.3f} per team, left out", dict(dropped))

    rows, part = defaultdict(list), defaultdict(list)
    for number, (key, (goals, times)) in enumerate(games.items()):
        r = results[key]
        late = str(r["start_time"])[:10] >= SPLIT
        for home, team, other in ((True, r["home_team_key"], r["away_team_key"]), (False, r["away_team_key"], r["home_team_key"])):
            level = own[team][0] / own[team][1] * drawn[other][0] / drawn[other][1] / base
            gap, marks = 0, [(-1, None), *goals, (200, None)]
            for (start, side), (until, _) in zip(marks, marks[1:]):
                gap += 0 if side is None else 1 if side is home else -1
                row = (number, late, sum(h is home and start < t <= until for t, h in times), level * sum(n for m, n in clock.items() if start < m <= until) / every)
                rows["trails" if gap < 0 else "leads" if gap else "level"].append(row)
                if gap:
                    rows[f"{'trails' if gap < 0 else 'leads'} by {'one' if abs(gap) == 1 else 'two or more'}"].append(row)
        for quarter in range(6):
            seen = sum(min(int((t - 1) // 15), 5 if t > 45 else 2) == quarter for t, _ in times)
            part[quarter].append((number, late, seen, len(times) / 6))
        part["first half hour"].append((number, late, sum(t <= 30 for t, _ in times), len(times) / 3))
    for name in ("trails", "level", "leads", "trails by one", "trails by two or more", "leads by one", "leads by two or more"):
        show(name, rows[name])
    for quarter in range(6):
        share = sum(x[2] for x in part[quarter]) / every
        show(f"minute {15 * quarter + 1}-{15 * quarter + 15}, {100 * share:.1f} % of the cards, against a sixth", part[quarter])
    show("first half hour against a third", part["first half hour"])


if __name__ == "__main__":
    main()
