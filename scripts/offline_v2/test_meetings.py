"""When a team that does much of something meets one that lets much of it through, does it get more than it usually has? Read only.

Written before the numbers were seen.
  Habit    how far a team lies above the league's average at the venue in its earlier matches (the 20 last, at least 8): for its own count and for
           what its opponents do against it. CLEAR when the mean gap is at least two standard errors from zero, as on the site.
  Meeting  HIGH  the team is clearly high and the opponent clearly lets many through
           LOW   the team is clearly low and the opponent clearly lets few through
  Usual    the league's average at the venue plus the team's own mean gap: what a reader of the team's average would expect.
  Beyond   the count in the match less the usual.
  HOLDS    HIGH beyond above zero and LOW beyond below zero, each with z >= 3 and the same sign before and after 2026-09-15.
           One kind of meeting may hold alone. With fewer than 40 cases it is OPEN.
Counted: shots, shots on target, corners, goals, fouls (own against drawn). Ten questions.
Usage: python scripts/offline_v2/test_meetings.py
"""
from __future__ import annotations

import sys
from collections import defaultdict, deque
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_bets_together import SPLIT, matches  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

LAST, LEAST = 20, 8


def clear(gaps) -> tuple[float, int]:
    x = np.array(gaps)
    mean, error = x.mean(), x.std(ddof=1) / np.sqrt(len(x))
    return float(mean), int(np.sign(mean)) if abs(mean) >= 2 * error else 0


def main() -> None:
    rows = matches(get_database(V2Config.from_env(ROOT)))
    for what in ("shots", "target", "corners", "goals", "fouls"):
        league, gaps, found = defaultdict(lambda: [0.0, 0]), defaultdict(lambda: deque(maxlen=LAST)), defaultdict(list)
        for m in rows:
            if (what, "home") not in m["real"] or (what, "away") not in m["real"]:
                continue
            for s, o in (("home", "away"), ("away", "home")):
                total, count = league[m["league"], s]
                own, given = gaps[m["teams"][s], "own"], gaps[m["teams"][o], "given"]
                if count >= 30 and len(own) >= LEAST and len(given) >= LEAST:
                    (mean, first), (_, second) = clear(own), clear(given)
                    if first and first == second:
                        found[first].append((m["real"][what, s], total / count + mean, m["day"] >= SPLIT, total / count))
            for s, o in (("home", "away"), ("away", "home")):
                total, count = league[m["league"], s]
                if count >= 30:
                    gaps[m["teams"][s], "own"].append(m["real"][what, s] - total / count)
                    gaps[m["teams"][o], "given"].append(m["real"][what, s] - total / count)
            for s in ("home", "away"):
                league[m["league"], s][0] += m["real"][what, s]
                league[m["league"], s][1] += 1
        for sign, name in ((1, "HIGH"), (-1, "LOW")):
            a = np.array(found[sign], float)
            if len(a) < 40:
                print(what, name, len(a), "cases, fewer than 40 -> OPEN")
                continue
            beyond, late = a[:, 0] - a[:, 1], a[:, 2] > 0
            z = beyond.mean() / (beyond.std(ddof=1) / np.sqrt(len(a)))
            halves = [beyond[p].mean() if p.any() else 0 for p in (~late, late)]
            holds = z * sign >= 3 and min(np.array(halves) * sign) > 0
            print(f"{what} {name}: {len(a)} cases, was {a[:, 0].mean():.2f}, usual {a[:, 1].mean():.2f}, league {a[:, 3].mean():.2f}; beyond {beyond.mean():+.2f}, z {z:+.1f}, "
                  f"halves {halves[0]:+.2f} ({(~late).sum()}) {halves[1]:+.2f} ({late.sum()}); beyond the usual in {100 * (beyond * sign > 0).mean():.0f} % -> {'HOLDS' if holds else 'NOT SHOWN'}")


if __name__ == "__main__":
    main()
