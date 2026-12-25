"""Can the final number of corners be foretold at half-time from the score and the corners so far? Read-only.

Team: corners expected before kickoff x the share that comes after the break, moved by the corners so far, x one number per
half-time lead. Match: the two teams added. Everything is learned on matches before 2026-09-15.
Gate, set before the first run, on matches from 2026-09-15, for the team and for the match separately: lower log loss than
the forecast from before kickoff for the second half (z >= 3 by match), and the chance of "over" at five lines round the
forecast at most 3 points off for the team and 4 for the match (half as many rows) in every fifth of the chances.
Matches with a red card in either half are left out.
Result: failed for both, so the page gives no chance or odds for corners at half-time.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_half_time import load  # noqa: E402
from test_live_shots import WEIGHTS, chance_over, loss  # noqa: E402
from test_team_habits import GATE_Z, SPLIT  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

STAT, LEADS = "cornerKicks", (-2, -1, 0, 1, 2)
# Matches of league average mixed in. Chosen before the run; the page uses 20 and 45, from fit_team_habit_trust.py.
TRUST = {"for": 7, "against": 20}
LINES = (-2, -1, 0, 1, 2)


def rows_for(matches: list[dict]) -> list[dict]:
    venue, teams, out = defaultdict(lambda: [0.0, 0]), defaultdict(lambda: [0.0, 0]), []
    for m in matches:
        halves = [[m["counts"].get((STAT, period, side)) for period in ("1ST", "2ND")] for side in ("home", "away")]
        if any(v is None for pair in halves for v in pair):
            continue
        for i, (first, second) in enumerate(halves):
            level, own, other = venue[m["league"], i], teams[m["teams"][i], "for"], teams[m["teams"][1 - i], "against"]
            if level[1] >= 20 and own[1] >= 5 and other[1] >= 5:
                pre = level[0] / level[1]
                for (seen, n), trust in ((own, TRUST["for"]), (other, TRUST["against"])):
                    pre *= (seen + trust) / (n + trust)
                out.append({"match": m["key"], "late": m["start"] >= SPLIT, "pre": pre, "sofar": int(first), "left": int(second),
                            "lead": int(np.clip(m["lead"] * (1 if i == 0 else -1), -2, 2))})
        for i, pair in enumerate(halves):
            level = venue[m["league"], i]
            if level[1] >= 10:
                for name in ((m["teams"][i], "for"), (m["teams"][1 - i], "against")):
                    teams[name][0] += sum(pair) / (level[0] / level[1])
                    teams[name][1] += 1
        for i, pair in enumerate(halves):
            venue[m["league"], i][0] += sum(pair)
            venue[m["league"], i][1] += 1
    return out


def columns(rows: list[dict]) -> tuple[np.ndarray, ...]:
    return tuple(np.array([r[k] for r in rows]) for k in ("pre", "sofar", "left", "lead"))


def fit(rows: list[dict]) -> dict:
    pre, sofar, left, lead = columns(rows)
    share = float(left.sum() / (left.sum() + sofar.sum()))
    best = None
    for weight in WEIGHTS:
        base = pre * share * (weight + sofar) / (weight + pre * (1 - share))
        pace = {g: float(left[lead == g].sum() / base[lead == g].sum()) for g in LEADS}
        mean = base * np.array([pace[g] for g in lead])
        spread = max(1.01, float(np.mean((left - mean) ** 2 / mean)))
        score = loss(mean, left, spread).mean()
        if best is None or score < best[0]:
            best = (score, {"weight": weight, "pace": pace, "spread": spread})
    f = {"share": share, "level": float(left.sum() / (pre * share).sum()), **best[1]}
    both, real = pair(rows, forecast(rows, f)), pair(rows, left)
    f["matchSpread"] = max(1.01, float(np.mean((real - both) ** 2 / both)))
    return f


def forecast(rows: list[dict], f: dict) -> np.ndarray:
    pre, sofar, _, lead = columns(rows)
    return pre * f["share"] * (f["weight"] + sofar) / (f["weight"] + pre * (1 - f["share"])) * np.array([f["pace"][g] for g in lead])


def pair(rows: list[dict], values: np.ndarray) -> np.ndarray:
    """Sum of the two teams, for matches where both have a forecast."""
    total: dict = defaultdict(list)
    for r, v in zip(rows, values):
        total[r["match"]].append(v)
    return np.array([sum(v) for v in total.values() if len(v) == 2])


def judge(name: str, mean: np.ndarray, plain: np.ndarray, left: np.ndarray, spread: float, ids: np.ndarray, most: float) -> dict:
    gain = np.bincount(ids, loss(plain, left, spread) - loss(mean, left, spread))
    z = float(gain.mean() / gain.std(ddof=1) * np.sqrt(len(gain)))
    pairs = np.array([(chance_over(m, spread, line), y > line) for m, y in zip(mean, left) for step in LINES for line in [np.floor(m) + 0.5 + step] if line > 0], float)
    fifths = [pairs[(pairs[:, 0] >= b / 5) & (pairs[:, 0] < (b + 1) / 5)] for b in range(5)]
    table = [[len(p), round(100 * p[:, 0].mean(), 1), round(100 * p[:, 1].mean(), 1)] for p in fifths if len(p) > 50]
    passed = z >= GATE_Z and all(abs(a - b) <= most for _, a, b in table)
    return {"passed": passed, "z": round(z, 2), "matches": len(gain), "forecast": round(float(mean.mean()), 2), "real": round(float(left.mean()), 2), "chance over: rows, said, was": table}


def main() -> None:
    rows = rows_for(load(get_database(V2Config.from_env(ROOT))))
    early, late = [r for r in rows if not r["late"]], [r for r in rows if r["late"]]
    f = fit(early)
    pre, _, left, _ = columns(late)
    mean, plain = forecast(late, f), pre * f["share"] * f["level"]
    ids = np.unique([r["match"] for r in late], return_inverse=True)[1]
    both = pair(late, left).astype(int)
    print(json.dumps({
        "learned on": len(early), "learned": f,
        "team": judge("team", mean, plain, left, f["spread"], ids, 3),
        "match": judge("match", pair(late, mean), pair(late, plain), both, f["matchSpread"], np.arange(len(both)), 4),
        "use this, learned on all": fit(rows)}, indent=1))


if __name__ == "__main__":
    main()
