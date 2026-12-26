"""Does a team shoot or score more after changing two players or more at once? Read only.

Written before the numbers were seen.
  Change   the first time a team makes two substitutions or more in the same minute, from the break to minute 75. Injuries are not counted.
           Changes at the break (45 or 46) count as minute 45.
  Next     the 15 minutes after it, added time as minute 90. Shots and goals, the team's own and the other team's.
  Against  the same minute, the same score (two down to two up) and equally strong teams that had not made such a change by then. A Poisson count from
           the minute, the score, both teams' goals, xG and shots so far this season, the shots both teams took in the 15 minutes before and
           earlier in the match, and whether the other team had already made such a change. A coach changes when it goes badly and it would often have
           got better anyway, hence the shots before. The answer is the ratio for the change.
  MORE     z 3 or more with the ratio above 1 in the matches before and after 2026-09-15. FEWER the same below 1.
  NO       z below 3 and the whole 95 % interval within 0.9 and 1.1 for shots, 0.8 and 1.25 for goals.
  OPEN     anything else.
Four numbers are looked at, hence z 3. The interval comes from drawing matches again. Beside it, for teams behind, level and ahead, only to be shown
if the whole passes. A last check that must fail: the same ratio for the 15 minutes before the change, without the shots before in the count.
Matches with a red card, a broken shot map or goals that do not add up are left out. Live odds are not saved, so nothing here says that a bet pays.
Usage: python scripts/offline_v2/measure_substitutions.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_live_goals import RED, before  # noqa: E402
from test_pressure_spells import MIX, TRUST, fit  # noqa: E402
from test_team_habits import SPLIT, goals_of, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import MIN_MATCH_SHOTS  # noqa: E402

MINUTES, AHEAD = range(45, 76), 15
RNG = np.random.default_rng(1)


def change_of(events: list[dict], home: bool) -> int | None:
    """The minute of the first change of two players or more."""
    minutes = Counter(45 if i["time"] in (45, 46) else int(i["time"]) for i in events
                      if i.get("incidentType") == "substitution" and not i.get("injury") and i.get("isHome") is home and i.get("time") is not None)
    return min((m for m, n in minutes.items() if n >= 2 and m >= 45), default=None)


def main() -> None:
    shots, incidents, results, _ = load(get_database(V2Config.from_env(ROOT)))
    results = {k: r for k, r in results.items() if r.get("home_score") is not None and r.get("away_score") is not None}
    order = sorted(results, key=lambda k: results[k]["start_time"])
    rates = before(order, results, shots, MIX, TRUST)
    cut = SPLIT.replace(tzinfo=None) if results[order[0]]["start_time"].tzinfo is None else SPLIT
    taken, allowed, rows, when = defaultdict(list), defaultdict(list), [], Counter()
    for n, key in enumerate(order):
        r, found, events = results[key], shots.get(key, []), incidents.get(key, [])
        teams = (r["home_team_key"], r["away_team_key"])
        if len(found) < MIN_MATCH_SHOTS:
            continue
        times = [np.array(sorted(min(int(s["time"]), 90) for s in found if s.get("isHome") is side)) for side in (True, False)]
        goals = goals_of(events)
        whole = (sum(h for _, h in goals), sum(not h for _, h in goals)) == (r["home_score"], r["away_score"])
        if whole and key in rates and not any(i.get("incidentClass") in RED for i in events) and min(len(taken[t]) for t in teams) >= 5:
            changed = [change_of(events, side) for side in (True, False)]
            scored = [np.array([min(t, 90) for t, home in goals if home is side]) for side in (True, False)]
            for i in (0, 1):
                strength = [np.log(rates[key][0][i]), np.log(rates[key][0][1 - i]),
                            *[np.log((np.mean(taken[teams[a]]) + np.mean(allowed[teams[1 - a]])) / 2) for a in (i, 1 - i)]]
                for m in MINUTES:
                    if changed[i] is not None and changed[i] < m:
                        break
                    count = lambda what, low, high: int(((what > low) & (what <= high)).sum())  # noqa: E731
                    lead = max(-2, min(2, count(scored[i], -1, m) - count(scored[1 - i], -1, m)))
                    hit = changed[i] == m
                    if hit:
                        when[m, lead] += 1
                    rows.append([n, r["start_time"] >= cut, hit, lead,
                                 count(times[i], m, m + AHEAD), count(scored[i], m, m + AHEAD), count(times[1 - i], m, m + AHEAD), count(scored[1 - i], m, m + AHEAD),
                                 count(times[i], m - AHEAD, m), count(times[1 - i], m - AHEAD, m),
                                 count(times[i], -1, m - AHEAD) / (m - AHEAD) * 15, count(times[1 - i], -1, m - AHEAD) / (m - AHEAD) * 15,
                                 changed[1 - i] is not None and changed[1 - i] <= m, *strength,
                                 *[lead == v for v in (-2, -1, 1, 2)], m == 45, (m - 60) / 15, ((m - 60) / 15) ** 2])
        for i in (0, 1):
            taken[teams[i]].append(len(times[i]))
            allowed[teams[1 - i]].append(len(times[i]))
    d = np.array(rows, float)
    match, late, hit, lead = d[:, 0], d[:, 1] == 1, d[:, 2] == 1, d[:, 3]
    print(len(set(match)), "matches,", int(hit.sum()), "changes, at the break", sum(v for (m, _), v in when.items() if m == 45),
          "| behind, level, ahead", [int((hit & w).sum()) for w in (lead < 0, lead == 0, lead > 0)])
    places = defaultdict(list)
    for at, m in enumerate(match):
        places[m].append(at)
    groups = [np.array(p) for p in places.values()]
    everything = np.c_[np.ones(len(d)), d[:, 8:]]
    without = np.c_[np.ones(len(d)), d[:, 10:]]

    def ratio(x: np.ndarray, y: np.ndarray, use: np.ndarray) -> float:
        """Real over expected after a change, where the expected is learnt from the moments without one."""
        w = fit(x[use & ~hit], y[use & ~hit])
        return float(y[use & hit].sum() / np.exp(x[use & hit] @ w).sum())

    def study(name: str, x: np.ndarray, y: np.ndarray, room: tuple[float, float] | None) -> None:
        every = np.ones(len(d), bool)
        whole = ratio(x, y, every)
        drawn = []
        for _ in range(200):
            i = np.concatenate([groups[g] for g in RNG.integers(0, len(groups), len(groups))])
            h = hit[i]
            w = fit(x[i][~h], y[i][~h])
            drawn.append(y[i][h].sum() / np.exp(x[i][h] @ w).sum())
        logs = np.log(drawn)
        z, (low, high) = np.log(whole) / logs.std(), np.exp(np.log(whole) + np.array([-1.96, 1.96]) * logs.std())
        early, after = ratio(x, y, ~late), ratio(x, y, late)
        verdict = "" if room is None else ("MORE" if z >= 3 and min(early, after) > 1 else "FEWER" if z <= -3 and max(early, after) < 1
                                           else "NO" if abs(z) < 3 and low > room[0] and high < room[1] else "OPEN")
        w = fit(x[~hit], y[~hit])
        said = np.exp(x @ w)
        states = ", ".join(f"{what} {y[hit & u].mean():.2f} against {said[hit & u].mean():.2f}" for what, u in (("behind", lead < 0), ("level", lead == 0), ("ahead", lead > 0)))
        print(f"{name}: {y[hit].mean():.3f} after, {said[hit].mean():.3f} expected, ratio {whole:.3f} [{low:.3f}, {high:.3f}] z {z:+.2f} | before {early:.2f} after {after:.2f} | {verdict} | {states}")
    study("own shots", everything, d[:, 4], (0.9, 1.1))
    study("own goals", everything, d[:, 5], (0.8, 1.25))
    study("shots against", everything, d[:, 6], (0.9, 1.1))
    study("goals against", everything, d[:, 7], (0.8, 1.25))
    study("check, own shots before the change", without, d[:, 8], None)
    study("check, shots against before the change", without, d[:, 9], None)


if __name__ == "__main__":
    main()
