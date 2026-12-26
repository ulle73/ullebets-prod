"""Does the live count of shots get better when it knows that one player has been sent off?

Read only. The live rule of test_live_shots.py is fitted on earlier matches without a red card. Two numbers are added, fitted on earlier
matches after a single red card: how much less the team that is short shoots, and how much more the other team. Rows: clocks 15 to 80 with
exactly one player sent off so far.

Gate, set before the first run, for matches from 2026-09-15 on, all three:
  1. lower log loss than the live rule that ignores the card, z >= 3 with one number per match
  2. shots left / forecast between 0.85 and 1.15 for both teams, and the 95 % interval over matches holds 1
  3. the chance of "over" at most 8 points off in every third of the forecasts (few matches, so thirds instead of tenths)
Usage: python scripts/offline_v2/test_live_red_card.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_live_shots import chance_over, fit, forecasts, loss, rows_for  # noqa: E402
from test_team_habits import load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402


def factors(rows: list[dict], f: dict) -> dict[int, float]:
    mean, men, left = forecasts(rows, f)["full rule"], np.array([r["men"] for r in rows]), np.array([r["left"] for r in rows])
    return {m: float(left[men == m].sum() / mean[men == m].sum()) for m in (-1, 1)}


def by_match(rows: list[dict], values: np.ndarray) -> np.ndarray:
    return np.bincount(np.unique([r["match"] for r in rows], return_inverse=True)[1], values)


def study(stat: str, data: tuple) -> None:
    rows = rows_for(stat, *data, one_red=True)
    early, late = [r for r in rows if not r["late"]], [r for r in rows if r["late"]]
    f = fit([r for r in early if not r["men"]])
    before, after = [r for r in early if r["men"]], [r for r in late if r["men"]]
    k = factors(before, f)
    old = forecasts(after, f)["full rule"]
    men, left = np.array([r["men"] for r in after]), np.array([r["left"] for r in after])
    new = old * np.array([k[m] for m in men])
    print(f"\n{stat}: fitted on {len({r['match'] for r in before})} matches, checked on {len({r['match'] for r in after})} matches, {len(after)} rows; short {k[-1]:.3f}, full {k[1]:.3f}")
    gain = by_match(after, loss(old, left, f["spread"]) - loss(new, left, f["spread"]))
    z = gain.mean() / gain.std(ddof=1) * len(gain) ** .5
    print(f"  log loss {loss(old, left, f['spread']).mean():.4f} -> {loss(new, left, f['spread']).mean():.4f}, z {z:.2f}")
    fair, rng = True, np.random.default_rng(1)
    for m, name in ((-1, "short"), (1, "full")):
        part = [r for r in after if r["men"] == m]
        a, b = by_match(part, left[men == m].astype(float)), by_match(part, new[men == m])
        low, high = np.percentile([a[i].sum() / b[i].sum() for i in (rng.integers(0, len(a), len(a)) for _ in range(4000))], [2.5, 97.5])
        ratio = a.sum() / b.sum()
        fair &= bool(0.85 <= ratio <= 1.15 and low <= 1 <= high)
        print(f"  {name}: shots left / forecast {ratio:.3f} [{low:.3f}, {high:.3f}], ignoring the card {a.sum() / old[men == m].sum():.3f}")
    p, hit = np.array([(chance_over(m, f["spread"], line), y > line) for m, y in zip(new, left) for step in (-2, -1, 0, 1, 2)
                       for line in [np.floor(m) + 0.5 + step] if line > 0], float).T
    worst = 0.0
    for part in np.array_split(np.argsort(p, kind="stable"), 3):
        worst = max(worst, abs(100 * (p[part].mean() - hit[part].mean())))
        print(f"  over: forecast {100 * p[part].mean():.1f}, real {100 * hit[part].mean():.1f}, lines {len(part)}")
    print("  PASSED" if z >= 3 and fair and worst <= 8 else "  FAILED")
    everything = factors([r for r in rows if r["men"]], fit([r for r in rows if not r["men"]]))
    print(f"  on all matches: short {everything[-1]:.3f}, full {everything[1]:.3f}")


def main() -> None:
    shots, incidents, results, _ = load(get_database(V2Config.from_env(ROOT)))
    for stat in ("totalShots", "shotsOnGoal"):
        study(stat, (shots, incidents, results))


if __name__ == "__main__":
    main()
