"""Are some teams better than their strength says at holding a lead, or at saving a match they trail? Read only.

A strong team holds more leads because it is strong. So every match is held against the chance that the teams' earlier matches, the
score and the minute already give (test_live_goals.py, fitted on matches before 2026-09-15). One checkpoint, minute 60, one row per
match. Holding = the leading team wins. Saving = the trailing team does not lose. Matches with a red card are left out.
Written before the first run:
  habit    the team's earlier surplus foretells the next match: z >= 3 and the same sign before and after 2026-09-15 (lasting()).
  spread   is the spread between the teams larger than luck gives? 4,000 draws from the forecast chances, teams with 8 matches or more.
  A habit that passes is shown per team. If it fails, "some teams are better at holding a lead" may be called false only if the spread is
  inside the 95 % that luck gives and a real difference of 8 points (SD between teams) would have been seen in 80 % of the draws or more.
  Otherwise the answer is that the matches are too few.
Usage: python scripts/offline_v2/test_holding_leads.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_live_goals import RED, before, chances, final, pace  # noqa: E402
from test_team_habits import goals_of, lasting, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

MIX, TRUST, LATE, UP, DOWN = 0.8, 6, 0.6, 1.0, 1.0  # as fitted by test_live_goals.py
MINUTE, LEAST, DRAWS, REAL = 60, 8, 4000, 0.08


def spread(teams: list[np.ndarray], chance: list[np.ndarray]) -> float:
    """Mean over the teams of (surplus)^2 / its variance under luck. Around 1 when luck is all there is."""
    return float(np.mean([(w.sum() - p.sum()) ** 2 / (p * (1 - p)).sum() for w, p in zip(teams, chance)]))


def main() -> None:
    shots, incidents, results, _ = load(get_database(V2Config.from_env(ROOT)))
    results = {k: r for k, r in results.items() if r.get("home_score") is not None and r.get("away_score") is not None}
    order = sorted(results, key=lambda k: results[k]["start_time"])
    rates, share = before(order, results, shots, MIX, TRUST), pace(LATE)
    rows: dict = {"holding": [], "saving": []}
    for key in rates:
        if key not in incidents or any(i.get("incidentClass") in RED for i in incidents[key]):
            continue
        r, goals = results[key], goals_of(incidents[key])
        score = (r["home_score"], r["away_score"])
        if (sum(h for _, h in goals), sum(not h for _, h in goals)) != score:
            continue
        start = tuple(sum(t <= MINUTE and h is side for t, h in goals) for side in (True, False))
        if start[0] == start[1]:
            continue
        p, _ = chances(final(start, MINUTE, rates[key][0], share, (UP, DOWN)), start)
        home = start[0] > start[1]
        won = float(p[0 if home else 2])
        held = score[0] > score[1] if home else score[1] > score[0]
        leader, chaser = (r["home_team_key"], r["away_team_key"]) if home else (r["away_team_key"], r["home_team_key"])
        rows["holding"].append((r["league_key"], leader, r["start_time"], float(held), won, home))
        rows["saving"].append((r["league_key"], chaser, r["start_time"], float(not held), 1 - won, not home))
    rng = np.random.default_rng(1)
    for name, data in rows.items():
        real, given = np.array([d[3] for d in data]), np.array([d[4] for d in data])
        print(f"\n{name}: {len(data)} matches, real {100 * real.mean():.1f} %, forecast {100 * given.mean():.1f} %")
        found = lasting([(league, team, start, won - p + 0.5, 1.0, home) for league, team, start, won, p, home in data])
        # Hits are moved to the real level first, so that a forecast that is off for everyone is not read as a difference between teams.
        given = np.clip(given + real.mean() - given.mean(), .01, .99)
        by = defaultdict(list)
        for i, d in enumerate(data):
            by[d[1]].append(i)
        groups = [np.array(v) for v in by.values() if len(v) >= LEAST]
        p = [given[g] for g in groups]
        seen = spread([real[g] for g in groups], p)
        luck = [spread([rng.random(len(q)) < q for q in p], p) for _ in range(DRAWS)]
        high = float(np.percentile(luck, 95))
        shown = [spread([rng.random(len(q)) < np.clip(q + rng.normal(0, REAL), .01, .99) for q in p], p) for _ in range(DRAWS)]
        print("  habit", found, "PASSED" if found.get("z", 0) >= 3 and found["before"] > 0 and found["after"] > 0 else "failed")
        print(f"  spread {seen:.2f}, luck 95 % below {high:.2f}, teams {len(groups)}, a real {100 * REAL:.0f} points would be seen in {100 * np.mean(np.array(shown) > high):.0f} %")
        each = sorted(((100 * (real[v].mean() - given[v].mean()), t, len(v)) for t, v in by.items() if len(v) >= LEAST), reverse=True)
        print("  most", each[:3], "least", each[-3:])


if __name__ == "__main__":
    main()
