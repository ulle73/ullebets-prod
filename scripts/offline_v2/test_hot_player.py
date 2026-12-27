"""Does a player who has done a lot in the last three matches go on, beyond what the last ten say? Read only.

Written before the only run. People bet on players in form. The site shows the last ten matches and counts them alike.
  Rows     a player with at least 30 minutes in the match and ten earlier matches with 30 minutes or more, all within 150 days.
  Own      the count per 90 minutes over the ten.  Hot: the count per 90 in the last three against the seven before them, both set against the league's mean
           for the position so that few matches do not make extremes: log((three + 1 match of the mean) / (seven + 1 match of the mean)).
  Rule     a Poisson count on own, position, the minutes played in the match and home, against the same with hot. Minutes played are known only afterwards:
           they are in both rules, so that a player who simply plays more now is not taken for one in form.
  Halves   matches in time order; learnt on the first half of the rows, judged on the second.
  Counts   shots, shots on target, fouls, being fouled, tackles, passes to a shot. Six, hence z 3 with the match as the unit.
  YES      z >= 3 better on the second half with a weight above 0.
  NO       z < 3 and the hottest fifth does less than 5 % more than the rule without hot says, with the whole 95 % interval below 10 %.
  OPEN     anything else.
  Size     the hottest fifth: what they did against the rule without hot. And, for the page, how much of the gap the last three had over the ten was left.
Usage: python scripts/offline_v2/test_hot_player.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_player_fouls import by_match  # noqa: E402
from test_pressure_spells import fit  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

FIELDS = {"shots": ("onTargetScoringAttempt", "shotOffTarget", "blockedScoringAttempt"), "on target": ("onTargetScoringAttempt",), "fouls": ("fouls",), "fouled": ("wasFouled",),
          "tackles": ("totalTackle",), "passes to a shot": ("keyPass",)}
POSITIONS, LEAST, DAYS = ("D", "M", "F"), 30, timedelta(days=150)


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    wanted = ("player_id", "position", "statistics.minutesPlayed", *(f"statistics.{f}" for fs in FIELDS.values() for f in fs))
    documents = sorted(database.raw_player_stats.find({}, {"_id": 0, "match_key": 1, "start_time": 1, **{f"{s}.{f}": 1 for s in ("home", "away") for f in wanted}}),
                       key=lambda r: (r["start_time"], r["match_key"]))
    past, mean, rows = defaultdict(list), {p: np.ones(7) for p in POSITIONS}, []
    for match, r in enumerate(documents):
        seen = []
        for s in ("home", "away"):
            for p in r[s]:
                stats, place = p.get("statistics") or {}, p.get("position")
                minutes = int(stats.get("minutesPlayed") or 0)
                if minutes < LEAST or place not in POSITIONS:
                    continue
                now = [sum(int(stats.get(f) or 0) for f in fs) for fs in FIELDS.values()]
                old = past[p["player_id"]][-10:]
                if len(old) == 10 and r["start_time"] - old[0][0] <= DAYS:
                    ten = np.array([x[1:] for x in old], float)
                    usual = mean[place][1:] / mean[place][0]  # per minute
                    rate = lambda part: (part[:, 1:].sum(0) + 90 * usual) / (part[:, 0].sum() + 90)  # noqa: E731
                    rows.append((match, *(place == q for q in POSITIONS), s == "home", np.log(minutes), *np.log(rate(ten)), *np.log(rate(ten[-3:]) / rate(ten[:7])),
                                 *np.log(rate(ten[-3:]) / rate(ten)), *now))
                seen.append((p["player_id"], place, (r["start_time"], minutes, *now)))
        for who, place, game in seen:
            past[who].append(game)
            mean[place] += game[1:]
    d = np.array(rows, float)
    n, half = len(FIELDS), len(d) // 2
    half = int(np.searchsorted(d[:, 0], d[half, 0]))  # never the same match on both sides
    late = d[half:]
    print(len(d), "rows in", len(np.unique(d[:, 0])), "matches | judged on", len(late), "in", len(np.unique(late[:, 0])))
    print("count | weight | z | hottest fifth: last three over the ten, real, rule without, more [95 %] | verdict")
    for k, name in enumerate(FIELDS):
        x, hot, gap, y = d[:, [1, 2, 3, 4, 5, 6 + k]], d[:, 6 + n + k], d[:, 6 + 2 * n + k], d[:, 6 + 3 * n + k]
        w0, w1 = fit(x[:half], y[:half]), fit(np.c_[x, hot][:half], y[:half])
        m0, m1 = np.exp(x[half:] @ w0), np.exp(np.c_[x, hot][half:] @ w1)
        real, match = y[half:], late[:, 0]
        z = by_match((m0 - real * np.log(m0)) - (m1 - real * np.log(m1)), match)
        top = hot[half:] >= np.quantile(hot[half:], 0.8)
        rest = real[~top].sum() / m0[~top].sum()  # the level of the season's second half is not form
        more = real[top].sum() / m0[top].sum() / rest - 1
        ids = [np.flatnonzero(match == g) for g in np.unique(match)]
        rng, drawn = np.random.default_rng(1), []
        for _ in range(500):
            i = np.concatenate([ids[g] for g in rng.integers(0, len(ids), len(ids))])
            a, b = i[top[i]], i[~top[i]]
            drawn.append(real[a].sum() / m0[a].sum() / (real[b].sum() / m0[b].sum()) - 1)
        low, high = np.quantile(drawn, [0.025, 0.975])
        verdict = "YES" if z >= 3 and w1[-1] > 0 else "NO" if z < 3 and more < 0.05 and high < 0.10 else "OPEN"
        print(f"{name} | {w1[-1]:+.3f} | {z:+.2f} | {100 * (np.exp(gap[half:][top].mean()) - 1):+.0f} %, {real[top].mean():.3f}, {m0[top].mean():.3f}, "
              f"{100 * more:+.1f} % [{100 * low:+.1f}, {100 * high:+.1f}] | {verdict}")


if __name__ == "__main__":
    main()
