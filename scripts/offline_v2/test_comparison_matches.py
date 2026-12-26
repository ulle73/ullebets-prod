"""Which matches should the match page's comparison be built on: the venue's, as today, or all matches of the team? Read only.

Written before the numbers were seen.
  Today    the home team's average at home and the away team's average away, for and against, over every stored match.
  All      the league's average at the venue plus how far the team lies above its league in all its matches, home and away.
  Forecast of a team's number in a match: the league's average at the venue, plus the team's gap for, plus the opponent's gap against. Only
           earlier matches. Both ways use the same matches: at least five earlier ones at the venue for both teams. Nothing is pulled or fitted,
           because the page shows plain averages.
  Test     mean squared error from 2026-09-15 on. The change in percent, 95 % interval, whole matches drawn again. Earlier matches are printed too.
  Switch   if All is better with its whole interval for at least half of the numbers, and worse with its whole interval for none.
Usage: python scripts/offline_v2/test_comparison_matches.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

import test_bets_together as shared  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

MORE = {"expectedGoals": "xg", "totalShotsInsideBox": "shots inside the box", "touchesInOppBox": "touches in the box", "passes": "passes",
        "accuratePasses": "accurate passes", "ballPossession": "possession", "bigChanceCreated": "big chances", "totalTackle": "tackles",
        "freeKicks": "free kicks", "throwIns": "throw-ins", "goalKicks": "goal kicks"}
LEAST, DRAWS = 5, 4000


def main() -> None:
    shared.STATS.update(MORE)
    rows = shared.matches(get_database(V2Config.from_env(ROOT)))
    rng = np.random.default_rng(1)
    better = worse = tested = 0
    print("change in squared error with all matches instead of the venue's, before / after the split")
    for name in [*shared.STATS.values(), "goals"]:
        league: dict = defaultdict(list)
        seen: dict = defaultdict(list)
        got = []
        for m in rows:
            if (name, "home") not in m["real"] or (name, "away") not in m["real"]:
                continue
            for side, other in (("home", "away"), ("away", "home")):
                base = league[m["league"], side]
                # `where` is the venue of the team whose number it is
                own, given = (m["league"], m["teams"][side], "for"), (m["league"], m["teams"][other], "against")
                if len(base) < 30 or min(len(seen[*own, side]), len(seen[*given, side])) < LEAST:
                    continue
                now = np.mean(base)
                venue = now + np.mean(seen[*own, side]) - now + np.mean(seen[*given, side]) - now
                gaps = []
                for key in (own, given):
                    gaps.append(np.mean([v - np.mean(league[m["league"], s]) for s in ("home", "away") for v in seen[*key, s]]))
                every = now + sum(gaps)
                real = m["real"][name, side]
                got.append((m["key"], m["day"] >= shared.SPLIT, (real - venue) ** 2, (real - every) ** 2))
            for side, other in (("home", "away"), ("away", "home")):
                value = m["real"][name, side]
                league[m["league"], side].append(value)
                seen[m["league"], m["teams"][side], "for", side].append(value)
                seen[m["league"], m["teams"][other], "against", side].append(value)
        parts = []
        for late in (False, True):
            by = defaultdict(lambda: np.zeros(2))
            for key, after, a, b in got:
                if after == late:
                    by[key] += (a, b)
            if len(by) < 100:
                parts.append(f"only {len(by)} matches")
                continue
            sums = np.array(list(by.values()))
            drawn = np.array([sums[rng.integers(0, len(sums), len(sums))].sum(axis=0) for _ in range(DRAWS)])
            low, high = np.percentile(100 * (drawn[:, 1] / drawn[:, 0] - 1), [2.5, 97.5])
            a, b = sums.sum(axis=0)
            parts.append(f"{100 * (b / a - 1):+5.1f} % [{low:+.1f}, {high:+.1f}] {len(by)} matches")
            if late:
                tested, better, worse = tested + 1, better + (high < 0), worse + (low > 0)
        print(f"{name:22}", " | ".join(parts))
    print(f"after the split: {tested} numbers, better {better}, worse {worse}:", "SWITCH" if tested and better >= tested / 2 and not worse else "KEEP")


if __name__ == "__main__":
    main()
