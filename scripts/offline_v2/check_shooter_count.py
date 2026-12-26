"""Does the published chance of a shot (on target) still hold when shots are counted as the official statistics do? Read only.

Own goals are no shots, and a shot cleared off the line is on target. The rules in teamprofiles/habits.py were fitted before that and are not refitted here.
Gate, set before the run and the same as when they were approved: on matches from 2026-09-15 every tenth of the forecasts with 200 rows or more is at
most 3 points off, and the log loss is not more than 0.001 above that of the same signs fitted again on earlier matches.
Usage: python scripts/offline_v2/check_shooter_count.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_shooter_opponent import MARKETS, losses, table  # noqa: E402
from test_team_habits import load, logistic  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402


def main() -> None:
    shots, _, results, _ = load(get_database(V2Config.from_env(ROOT)))
    clean = {key: [s for s in found if s.get("goalType") != "own"] for key, found in shots.items()}
    before = lambda s: s["shotType"] in ("goal", "save")  # noqa: E731
    for market, (keep, signs, published, trust) in MARKETS.items():
        for name, maps, count in (("counted as before", shots, keep if market == "shot" else before), ("counted as now", clean, keep)):
            data, _ = table(maps, results, count, trust)
            y, late = data[:, 6], data[:, 7] > 0
            chance = lambda w: 1 / (1 + np.exp(-(w[0] + data[late][:, signs] @ np.array(w[1:]))))  # noqa: B023, E731
            p, again = chance(published), chance(logistic(data[~late][:, signs], y[~late]))
            worse = losses(p, y[late]).mean() - losses(again, y[late]).mean()
            bands = [(100 * p[i].mean(), 100 * y[late][i].mean(), int(i.sum())) for low in np.arange(0, 1, .1) if (i := (p >= low) & (p < low + .1)).sum() >= 200]
            off = max(abs(a - b) for a, b, _ in bands)
            print(f"{market}, {name}: {late.sum()} rows, said {100 * p.mean():.1f} came {100 * y[late].mean():.1f}, worst band {off:.1f}, "
                  f"log loss {worse:+.5f} against a new fit ->", "HOLDS" if off <= 3 and worse <= 0.001 else "FAILS")
            print("  ", [f"{a:.1f}/{b:.1f} ({n})" for a, b, n in bands])


if __name__ == "__main__":
    main()
