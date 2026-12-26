"""Can a team's habit and its opponent's habit together foretell fouls, offsides and yellow cards in a match? Read-only.

Forecast = league mean at the venue + a * the team's earlier gap + b * the gap of the opponent's earlier opponents, both
pulled toward the league. a, b and the spread are fitted before 2026-09-15 and checked on later matches only.
Gate, set before the first run, on the later matches for each team count: lower log loss than the league mean with
z >= 3, and over chances at most 3 points off in every fifth of the forecasts. Totals follow the same gate.

Since 2026-12-26 a match without a row for yellow cards or offsides counts as zero, which is what the source means by it.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.stats import nbinom, poisson

from ullebets_v2.config import V2Config
from ullebets_v2.storage.mongo import get_database

SPLIT = datetime(2026, 9, 15, tzinfo=UTC)
TRUST = {"fouls": (7, 14), "offsides": (45, 10), "yellowCards": (30, 20)}
LEAST = 5


def chances(mean: np.ndarray, spread: float, counts: np.ndarray) -> np.ndarray:
    """P(count); spread is the extra variance: var = mean + spread * mean^2, 0 is Poisson."""
    return poisson.pmf(counts, mean) if spread < 1e-6 else nbinom.pmf(counts, 1 / spread, 1 / (1 + spread * mean))


def above(mean: np.ndarray, spread: float, line: np.ndarray) -> np.ndarray:
    return poisson.sf(line, mean) if spread < 1e-6 else nbinom.sf(line, 1 / spread, 1 / (1 + spread * mean))


def fit_spread(mean: np.ndarray, counts: np.ndarray) -> float:
    return float(minimize_scalar(lambda s: -np.log(chances(mean, s, counts)).sum(), bounds=(0, 1), method="bounded").x)


def rows_for(matches: list[dict], stat: str) -> np.ndarray:
    """One row per match and side: match number, late, league mean, own gap, opponent gap, count."""
    league = defaultdict(lambda: [0.0, 0])
    own, drawn = defaultdict(lambda: [0.0, 0]), defaultdict(lambda: [0.0, 0])
    keep, against = TRUST[stat]
    out = []
    for number, m in enumerate(matches):
        sides, ready = [], True
        for side, other in (("home", "away"), ("away", "home")):
            level = league[m["league"], side]
            a, b = own[m[side]], drawn[m[other]]
            ready = ready and level[1] >= 40 and a[1] >= LEAST and b[1] >= LEAST
            sides.append((side, other, level[0] / level[1] if level[1] else None, a[0] / (a[1] + keep), b[0] / (b[1] + against)))
        if ready:
            out += [(number, m["start"] >= SPLIT, mean, a, b, m[stat, side]) for side, _, mean, a, b in sides]
        for side, other, mean, _, _ in sides:
            if mean is not None:
                for past in (own[m[side]], drawn[m[other]]):
                    past[0] += m[stat, side] - mean
                    past[1] += 1
            league[m["league"], side][0] += m[stat, side]
            league[m["league"], side][1] += 1
    return np.array(out, float)


def judge(name: str, late: dict[str, np.ndarray], early: dict[str, np.ndarray], per_match: bool) -> None:
    spread, plain = fit_spread(early["mean"], early["count"]), fit_spread(early["level"], early["count"])
    gain = np.log(chances(late["mean"], spread, late["count"])) - np.log(chances(late["level"], plain, late["count"]))
    if per_match:
        gain = gain.reshape(-1, 2).sum(1)
    z = gain.mean() / gain.std(ddof=1) * np.sqrt(len(gain))
    line = np.floor(late["level"])  # the half line nearest the league mean, so that it does not follow the forecast
    chance, hit = above(late["mean"], spread, line), late["count"] > line
    order = np.array_split(np.argsort(late["mean"]), 5)
    off = [100 * (hit[i].mean() - chance[i].mean()) for i in order]
    error = 100 * np.sqrt(.25 / len(order[0]))
    print(f"  {name}: n {len(late['mean'])}, spread {spread:.3f}, gain {gain.mean():+.4f}, z {z:+.2f}, mean forecast {late['mean'].mean():.2f} real {late['count'].mean():.2f}")
    print("    fifths: forecast " + " ".join(f"{late['mean'][i].mean():.2f}" for i in order) + " | real " + " ".join(f"{late['count'][i].mean():.2f}" for i in order))
    print("    over: points off " + " ".join(f"{x:+.1f}" for x in off) + f" (noise +-{error:.1f}) | {'PASSED' if z >= 3 and max(map(abs, off)) <= 3 else 'failed'}")


def main() -> None:
    database = get_database(V2Config.from_env())
    counts: dict[str, dict] = defaultdict(dict)
    for r in database.match_stats_canonical.find(
            {"stat_key": {"$in": list(TRUST)}, "period": "ALL", "scope": {"$in": ["home", "away"]}},
            {"_id": 0, "match_key": 1, "stat_key": 1, "scope": 1, "actual_value": 1}):
        if r["actual_value"] is not None:
            counts[r["match_key"]][r["stat_key"], r["scope"]] = float(r["actual_value"])
    for found in counts.values():
        for stat in ("yellowCards", "offsides"):
            if (stat, "home") not in found and (stat, "away") not in found:
                found[stat, "home"] = found[stat, "away"] = 0.0
    matches = [{"league": r["league_key"], "home": r["home_team_key"], "away": r["away_team_key"], "start": r["start_time"].replace(tzinfo=r["start_time"].tzinfo or UTC),
                **counts[r["match_key"]]}
               for r in database.match_results_canonical.find({}, {"_id": 0, "match_key": 1, "league_key": 1, "home_team_key": 1, "away_team_key": 1, "start_time": 1})
               if r.get("start_time") and r.get("home_team_key") and r["match_key"] in counts and ("fouls", "home") in counts[r["match_key"]]]
    matches.sort(key=lambda m: m["start"])
    for stat in TRUST:
        data = rows_for([m for m in matches if (stat, "home") in m and (stat, "away") in m], stat)
        late = data[:, 1] == 1
        x, y = data[:, 3:5], data[:, 5] - data[:, 2]
        weights = np.linalg.lstsq(x[~late], y[~late], rcond=None)[0]
        print(f"\n{stat}: {(~late).sum() // 2} matches to fit, {late.sum() // 2} to check")
        for used in (weights, np.ones(2)):  # fitted, and simply both gaps added, which is what the site shows
            print(f" weights own {used[0]:.2f} opponent {used[1]:.2f}")
            mean = np.clip(data[:, 2] + x @ used, 0.2, None)
            parts = {when: {"mean": mean[i], "level": data[i, 2], "count": data[i, 5]} for when, i in (("early", ~late), ("late", late))}
            judge("team", parts["late"], parts["early"], True)
            judge("total", *({k: v.reshape(-1, 2).sum(1) for k, v in parts[when].items()} for when in ("late", "early")), False)


if __name__ == "__main__":
    main()
