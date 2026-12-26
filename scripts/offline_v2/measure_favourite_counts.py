"""Does a clear favourite get fewer cards and more corners and shots than its opponent, home advantage and league set aside? Read only.

The raw cards of favourites were seen in measure_match_kinds.py before this was written (1.57 against 2.15). The rest was not. Rule set before the run:
  Matches  the third with the largest expected goal difference before the match (0.69 goals or more, the limit from measure_match_kinds.py).
  Number   the count of the favourite minus the league's average at the same venue, the same for the opponent, and the first less the second.
  TRUE     the 99 % interval of that difference (matches drawn again) leaves out zero and the sign is the same before and after 2026-09-15.
  EXTRA    the same against what each team was expected to have from its own earlier matches: is the favourite's role more than the teams' habits?
Counted: yellow cards, fouls, corners, shots, shots on target and offsides. Goals are printed beside them and are no test: they choose the favourite.
Usage: python scripts/offline_v2/measure_favourite_counts.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_bets_together import SPLIT, add_expected, matches  # noqa: E402
from test_live_goals import before  # noqa: E402
from test_team_habits import load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

LIMIT = 0.69
RNG = np.random.default_rng(1)


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    rows = matches(database)
    for m in rows:
        if ("fouls", "home") in m["real"]:
            for side in ("home", "away"):
                m["real"].setdefault(("cards", side), 0.0)
                m["real"].setdefault(("offsides", side), 0.0)
    add_expected(rows)
    shots, _, results, _ = load(database)
    results = {k: r for k, r in results.items() if r.get("home_score") is not None and r.get("away_score") is not None}
    strength = before(sorted(results, key=lambda k: results[k]["start_time"]), results, shots, 0.8, 6)
    level = defaultdict(list)
    for m in rows:
        for (what, side), value in m["real"].items():
            level[m["league"], what, side].append(value)
    for what in ("cards", "fouls", "corners", "shots", "target", "offsides", "goals"):
        found = []
        for m in rows:
            if m["key"] not in strength or (what, "home") not in m["real"] or (what, "away") not in m["real"]:
                continue
            gap = strength[m["key"]][0][0] - strength[m["key"]][0][1]
            if abs(gap) < LIMIT:
                continue
            fav, dog = ("home", "away") if gap > 0 else ("away", "home")
            real = [m["real"][what, s] for s in (fav, dog)]
            usual = [np.mean(level[m["league"], what, s]) for s in (fav, dog)]
            own = [m["expected"].get((what, s), np.nan) for s in (fav, dog)]
            found.append((*real, *usual, *own, m["day"] >= SPLIT, fav == "home"))
        d = np.array(found, float)
        late, home = d[:, 6] > 0, d[:, 7] > 0
        for label, base in (("against the league", d[:, 2:4]), ("against the teams' own", d[:, 4:6])):
            use = ~np.isnan(base).any(axis=1)
            over = d[use, :2] - base[use]
            gap = over[:, 0] - over[:, 1]
            low, high = np.percentile([RNG.choice(gap, len(gap)).mean() for _ in range(6000)], [.5, 99.5])
            halves = [gap[part[use]].mean() for part in (~late, late)]
            true = (low > 0 or high < 0) and np.sign(halves[0]) == np.sign(halves[1])
            print(f"{what} {label}: favourite {over[:, 0].mean():+.2f}, opponent {over[:, 1].mean():+.2f}, gap {gap.mean():+.2f} [{low:+.2f}, {high:+.2f}], "
                  f"halves {halves[0]:+.2f} {halves[1]:+.2f}, {use.sum()} matches ->", "TRUE" if true else "NOT SHOWN")
        more = (d[:, 0] > d[:, 1]).mean(), (d[:, 0] == d[:, 1]).mean()
        print(f"   as they are {d[:, 0].mean():.2f} / {d[:, 1].mean():.2f}; favourite has more in {100 * more[0]:.0f} %, equal {100 * more[1]:.0f} %; "
              f"at home {d[home, 0].mean():.2f} / {d[home, 1].mean():.2f} ({home.sum()}), away {d[~home, 0].mean():.2f} / {d[~home, 1].mean():.2f} ({(~home).sum()}); "
              f"league {d[:, 2].mean():.2f} / {d[:, 3].mean():.2f}")
        for place, use in (("home", home), ("away", ~home)):  # the numbers on the site
            f, o = d[use, 0], d[use, 1]
            print(f"   site {place}: [{f.mean():.1f}, {o.mean():.1f}, {100 * (f > o).mean():.0f}, {100 * (f == o).mean():.0f}, {100 * (f < o).mean():.0f}] {use.sum()} matches")


if __name__ == "__main__":
    main()
