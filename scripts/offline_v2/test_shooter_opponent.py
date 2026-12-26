"""Do the opponent and the venue sharpen a player's chance of a shot in the next match? Read only.

Added to the rule in teamprofiles/habits.py (same signs, fitted again): at home or away, and how many shots (for the second
market shots on target) the opponent has given away in earlier matches against the league at the same venue, pulled toward it.
Fitted before 2026-09-15, checked on later matches only.
Gate, set before the first run, for each market on the later matches: lower log loss than the same rule without the two,
z >= 3 with the match as the unit, and every tenth of the forecasts with 200 rows or more at most 3 points off.
Usage: python scripts/offline_v2/test_shooter_opponent.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_team_habits import SPLIT, load, logistic  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import MIN_MATCH_SHOTS, NEXT_ON_TARGET, NEXT_SHOT, ON_TARGET, STAT_HABITS  # noqa: E402

MARKETS = {"shot": (lambda s: True, [0, 1, 2], NEXT_SHOT, STAT_HABITS["shotsAgainst"][2]),
           "onTarget": (lambda s: s["shotType"] in ON_TARGET, [0, 1, 2, 3], NEXT_ON_TARGET, STAT_HABITS["onTargetAgainst"][2])}


def table(shots: dict, results: dict, keep, trust: int) -> tuple[np.ndarray, np.ndarray]:
    """One row per player and team match, from earlier matches only. Columns: the four old signs, home, opponent, hit, late."""
    history, taken = defaultdict(lambda: defaultdict(list)), defaultdict(lambda: defaultdict(list))
    played, gap, level = Counter(), defaultdict(lambda: [0.0, 0]), defaultdict(lambda: [0.0, 0])
    rows, match = [], []
    order = sorted((k for k in results if len(shots.get(k, [])) >= MIN_MATCH_SHOTS), key=lambda k: results[k]["start_time"])
    for number, key in enumerate(order):
        r, after = results[key], []
        for home in (True, False):
            team, other = (r[f"{side}_team_key"] for side in (("home", "away") if home else ("away", "home")))
            own = [s for s in shots[key] if s["isHome"] is home and (s.get("player") or {}).get("id")]
            shot, hit = Counter(s["player"]["id"] for s in own), Counter(s["player"]["id"] for s in own if keep(s))
            total, seen = level[r["league_key"], home]
            mean = total / seen if seen else 0.0
            given = np.log(max(0.2, 1 + gap[other][0] / (gap[other][1] + trust) / mean)) if seen >= 40 and gap[other][1] >= 5 else None
            if played[team] >= 10 and given is not None:
                for player in {*history[team], *shot}:
                    if any(taken[team][player][-3:]):
                        past, tries = (([0] * 10 + side[team][player])[-10:] for side in (history, taken))
                        rows.append((sum(v > 0 for v in past) / 10, np.log1p(np.mean(past)), sum(v > 0 for v in tries[-3:]) / 3,
                                     np.log1p(np.mean(tries)), home - 0.5, given, hit[player] > 0, r["start_time"] >= SPLIT))
                        match.append(number)
            after.append((team, other, home, shot, hit, mean if seen >= 40 else None))
        for team, other, home, shot, hit, mean in after:
            for player in {*history[team], *shot}:
                history[team][player].append(hit[player])
                taken[team][player].append(shot[player])
            played[team] += 1
            count = sum(hit.values())
            if mean is not None:
                gap[other][0] += count - mean
                gap[other][1] += 1
            level[r["league_key"], home][0] += count
            level[r["league_key"], home][1] += 1
    return np.array(rows, float), np.array(match)


def losses(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    return -np.where(y > 0, np.log(p), np.log(1 - p))


def by_match(gain: np.ndarray, match: np.ndarray) -> float:
    each = np.array([gain[match == m].sum() for m in np.unique(match)])
    return float(each.mean() / each.std(ddof=1) * np.sqrt(len(each)))


def main() -> None:
    shots, _, results, _ = load(get_database(V2Config.from_env(ROOT)))
    for market, (keep, old, published, trust) in MARKETS.items():
        data, match = table(shots, results, keep, trust)
        y, late = data[:, 6], data[:, 7] > 0
        rules = {"old": old, "venue": [*old, 4], "opponent": [*old, 5], "both": [*old, 4, 5]}
        weights = {name: logistic(data[~late][:, use], y[~late]) for name, use in rules.items()}
        chance = {name: 1 / (1 + np.exp(-(weights[name][0] + data[late][:, use] @ weights[name][1:]))) for name, use in rules.items()}
        chance["published"] = 1 / (1 + np.exp(-(published[0] + data[late][:, old] @ np.array(published[1:]))))
        loss = {name: losses(p, y[late]) for name, p in chance.items()}
        print(f"\n{market}: {(~late).sum()} rows to fit, {late.sum()} to check in {len(np.unique(match[late]))} matches")
        print("log loss", {k: round(float(v.mean()), 5) for k, v in loss.items()})
        print("z against old", {k: round(by_match(loss["old"] - loss[k], match[late]), 2) for k in ("venue", "opponent", "both")})
        print("weights both", [round(float(v), 3) for v in weights["both"]], "| all matches", [round(float(v), 3) for v in logistic(data[:, rules["both"]], y)])
        worst = 0.0
        for name in ("published", "both"):
            bands = []
            for low in np.arange(0, 1, .1):
                i = (chance[name] >= low) & (chance[name] < low + .1)
                if i.sum() >= 200:
                    bands.append((round(100 * chance[name][i].mean(), 1), round(100 * y[late][i].mean(), 1), int(i.sum())))
            print(f"forecast, real, rows ({name})", json.dumps(bands))
            worst = max(abs(a - b) for a, b, _ in bands)
        spread = 100 * np.abs(chance["both"] - chance["old"])
        print(f"changes the chance by {spread.mean():.1f} points on average, {np.quantile(spread, .95):.1f} for one in twenty")
        z = by_match(loss["old"] - loss["both"], match[late])
        print("PASSED" if z >= 3 and worst <= 3 else "failed", f"z {z:.2f}, worst band {worst:.1f}")


if __name__ == "__main__":
    main()
