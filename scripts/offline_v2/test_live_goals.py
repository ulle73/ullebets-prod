"""Can the minute, the score and the teams' earlier matches give a fair chance of 1X2 and of more goals? Read only.

Each team scores at its own pace: goals before the match (earlier goals and xG against the league at the same venue, times what the
opponent gives away), more per minute late in the match, and another pace when leading or trailing. Everything is fitted on matches
before 2026-09-15 and checked on later ones, at minute 15, 30, 45, 60 and 75. Matches with a red card are left out.
Gate, set before the first run, on the later matches, for 1X2 and for "at least one more goal", each on its own:
  1. lower log loss than the same count with two average teams, z >= 3 with the match as the unit;
  2. every tenth of the forecasts with 150 rows or more at most 5 points off.
Usage: python scripts/offline_v2/test_live_goals.py
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from itertools import product
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_team_habits import SPLIT, goals_of, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import MIN_MATCH_SHOTS  # noqa: E402

MINUTES, MOST = (15, 30, 45, 60, 75), 9
RED = ("red", "yellowRed")


def pace(late: float) -> np.ndarray:
    """Share of a team's goals in each of the 90 minutes. Added time counts in the last one."""
    each = 1 + late * np.arange(90) / 90
    each[44] += 1.5 * each[44]
    each[89] += 5 * each[89]
    return each / each.sum()


def final(start: tuple[int, int], minute: int, rate: tuple[float, float], share: np.ndarray, state: tuple[float, float]) -> np.ndarray:
    """Chance of every number of further goals for each team."""
    grid = np.zeros((MOST, MOST))
    grid[0, 0] = 1
    lead = start[0] - start[1] + np.subtract.outer(np.arange(MOST), np.arange(MOST))
    home = np.where(lead > 0, state[0], np.where(lead < 0, state[1], 1.0)) * rate[0]
    away = np.where(lead < 0, state[0], np.where(lead > 0, state[1], 1.0)) * rate[1]
    for part in share[minute:]:
        h, a = grid * home * part, grid * away * part
        h[-1], a[:, -1] = 0, 0
        grid = grid - h - a
        grid[1:] += h[:-1]
        grid[:, 1:] += a[:, :-1]
    return grid


def chances(grid: np.ndarray, start: tuple[int, int]) -> tuple[np.ndarray, float]:
    lead = start[0] - start[1] + np.subtract.outer(np.arange(MOST), np.arange(MOST))
    return np.array([grid[lead > 0].sum(), grid[lead == 0].sum(), grid[lead < 0].sum()]), float(1 - grid[0, 0])


def before(order: list, results: dict, shots: dict, mix: float, trust: int) -> dict:
    """match -> (goals before the match for each team, league mean for each side), from earlier matches only."""
    level, scored, given, out = defaultdict(lambda: [1.5 * 20, 1.2 * 20, 20]), defaultdict(lambda: [0.0, 0.0]), defaultdict(lambda: [0.0, 0.0]), {}
    for key in order:
        r = results[key]
        teams, base = (r["home_team_key"], r["away_team_key"]), level[r["league_key"]]
        mean = (base[0] / base[2], base[1] / base[2])
        ratio = lambda past: (past[0] + trust) / (past[1] + trust)  # noqa: E731
        if min(scored[t][1] for t in teams) >= 5:
            out[key] = tuple(mean[i] * ratio(scored[teams[i]]) * ratio(given[teams[1 - i]]) for i in (0, 1)), mean
        real = (r["home_score"], r["away_score"])
        own = [[s["xg"] for s in shots.get(key, []) if s.get("isHome") is side and s.get("xg") is not None] for side in (True, False)]
        for i in (0, 1):
            value = real[i] if len(own[0]) + len(own[1]) < MIN_MATCH_SHOTS else (1 - mix) * real[i] + mix * sum(own[i])
            for past, team in ((scored, teams[i]), (given, teams[1 - i])):
                past[team][0] += value / mean[i]
                past[team][1] += 1
            base[i] += real[i]
        base[2] += 1
    return out


def by_match(gain: dict) -> float:
    each = np.array([sum(v) for v in gain.values()])
    return float(each.mean() / each.std(ddof=1) * np.sqrt(len(each)))


def main() -> None:
    shots, incidents, results, _ = load(get_database(V2Config.from_env(ROOT)))
    results = {k: r for k, r in results.items() if r.get("home_score") is not None and r.get("away_score") is not None}
    order = sorted(results, key=lambda k: results[k]["start_time"])
    paths, dropped = {}, defaultdict(int)
    for key in order:
        r = results[key]
        if key not in incidents:
            dropped["no events"] += 1
        elif any(i.get("incidentClass") in RED for i in incidents[key]):
            dropped["red card"] += 1
        else:
            goals = goals_of(incidents[key])
            if (sum(h for _, h in goals), sum(not h for _, h in goals)) != (r["home_score"], r["away_score"]):
                dropped["goals do not add up"] += 1
            else:
                paths[key] = goals
    cut = SPLIT.replace(tzinfo=None) if results[order[0]]["start_time"].tzinfo is None else SPLIT
    early = lambda k: results[k]["start_time"] < cut  # noqa: E731
    print(len(results), "matches,", len(paths), "with a full goal path,", sum(map(early, paths)), "of them before the split; left out", dict(dropped))

    best = None
    for mix, trust in product((0.0, 0.5, 0.8), (6, 12, 20)):
        rates = before(order, results, shots, mix, trust)
        fit = [k for k in rates if early(k)]
        loss = np.mean([sum(rates[k][0][i] - results[k][s] * np.log(rates[k][0][i]) for i, s in enumerate(("home_score", "away_score"))) for k in fit])
        best = min(best or (9e9,), (float(loss), mix, trust))
    rates = before(order, results, shots, *best[1:])
    print("strength fitted on", len([k for k in rates if early(k)]), "matches: xG share", best[1], "trust", best[2])

    def path_loss(key: str, late: float, state: tuple[float, float], share: np.ndarray) -> float:
        goals, total, at = paths[key], 0.0, 0
        score = [0, 0]
        stops = [*((min(t, 90), h) for t, h in goals), (90, None)]
        for minute, home in stops:
            for i in (0, 1):
                lead = score[i] - score[1 - i]
                total += rates[key][0][i] * share[at:minute].sum() * (state[0] if lead > 0 else state[1] if lead < 0 else 1)
            if home is not None:
                i = 0 if home else 1
                lead = score[i] - score[1 - i]
                total -= np.log(rates[key][0][i] * share[minute - 1] * (state[0] if lead > 0 else state[1] if lead < 0 else 1))
                score[i] += 1
            at = minute
        return total

    fit = [k for k in paths if k in rates and early(k)]
    options = [(sum(path_loss(k, late, (up, down), pace(late)) for k in fit), late, up, down)
               for late in (0, .3, .6) for up in (.8, .9, 1, 1.1, 1.2) for down in (.8, .9, 1, 1.1, 1.2, 1.3)]
    _, late, up, down = min(options)
    share = pace(late)
    print("pace fitted on", len(fit), "matches: late", late, "leading", up, "trailing", down)

    gains, rows = {"1X2": defaultdict(list), "more": defaultdict(list)}, {"1X2": [], "more": []}
    tested = [k for k in paths if k in rates and not early(k)]
    for key in tested:
        r, (own, mean) = results[key], rates[key]
        result = 0 if r["home_score"] > r["away_score"] else 1 if r["home_score"] == r["away_score"] else 2
        for minute in MINUTES:
            start = tuple(sum(t <= minute and h is side for t, h in paths[key]) for side in (True, False))
            more = r["home_score"] + r["away_score"] > sum(start)
            (p, q), (p0, q0) = (chances(final(start, minute, rate, share, (up, down)), start) for rate in (own, mean))
            gains["1X2"][key].append(np.log(p[result] / p0[result]))
            gains["more"][key].append(np.log(q / q0) if more else np.log((1 - q) / (1 - q0)))
            rows["1X2"] += [(p[i], i == result, minute) for i in range(3)]
            rows["more"].append((q, more, minute))
    print(len(tested), "later matches checked")
    for name in rows:
        table, z, worst = np.array(rows[name], float), by_match(gains[name]), 0.0
        bands = []
        for low in np.arange(0, 1, .1):
            i = (table[:, 0] >= low) & (table[:, 0] < low + .1 + (low > .85))
            if i.sum() >= 150:
                bands.append((round(100 * table[i, 0].mean(), 1), round(100 * table[i, 1].mean(), 1), int(i.sum())))
                worst = max(worst, 100 * abs(table[i, 0].mean() - table[i, 1].mean()))
        print(name, "forecast, real, rows", json.dumps(bands))
        print("  by minute", {m: (round(100 * table[table[:, 2] == m, 0].mean(), 1), round(100 * table[table[:, 2] == m, 1].mean(), 1)) for m in MINUTES})
        print("  PASSED" if z >= 3 and worst <= 5 else "  failed", f"z {z:.2f}, worst band {worst:.1f}")


if __name__ == "__main__":
    main()
