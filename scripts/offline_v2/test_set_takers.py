"""Does the player who took a team's last penalty take the next one, and the same for direct free kicks? Read only.

Only what was known before the match is used. A player counts as current if he had a shot in one of the team's last three matches with a shot map.
Several penalties in a match are all judged against the taker known before it.

Rules, written before the first run, judged on matches from 2026-09-15 on:
  penalty    forecast: the taker of the team's latest penalty, if current. Shown if the lower end of the 95 % interval (whole teams drawn again) of
             the share that he takes is at least 50 %, and the share before the split is at least 50 % too.
  free kick  forecast: the player with most of the team's last ten shots straight from a free kick (at least three of them), if current. Shown if
             the lower end is at least a third, and the share before the split is at least a third too.
Usage: python scripts/offline_v2/test_set_takers.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from measure_state_quality import SPLIT  # noqa: E402
from test_team_habits import load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

KEPT, LEAST = 10, 3


def forecast(kind: str, taken: list) -> object | None:
    if kind == "penalty":
        return taken[-1] if taken else None
    player, n = Counter(reversed(taken[-KEPT:])).most_common(1)[0] if taken else (None, 0)
    return player if n >= LEAST else None


def main() -> None:
    shots, _, results, _ = load(get_database(V2Config.from_env(ROOT)))
    taken, seen, judged, left = defaultdict(list), defaultdict(list), defaultdict(list), Counter()
    for key, r in sorted(results.items(), key=lambda item: (str(item[1]["start_time"]), item[0])):
        if not shots.get(key):
            continue
        late = str(r["start_time"])[:10] >= SPLIT
        for home, team in ((True, r["home_team_key"]), (False, r["away_team_key"])):
            own = [s for s in shots[key] if s.get("isHome") is home and (s.get("player") or {}).get("id") is not None]
            current = set().union(*seen[team][-3:]) if seen[team] else set()
            for kind in ("penalty", "free-kick"):
                now = [s["player"]["id"] for s in sorted(own, key=lambda s: (s.get("time") or 0, s.get("addedTime") or 0)) if s.get("situation") == kind]
                guess = forecast(kind, taken[kind, team])
                for player in now:
                    if guess is None:
                        left[kind, late, "nobody known"] += 1
                    elif guess not in current:
                        left[kind, late, "not current"] += 1
                    else:
                        judged[kind].append((late, team, player == guess))
                taken[kind, team] += now
            seen[team].append({s["player"]["id"] for s in own})
    rng = np.random.default_rng(1)
    for kind, rows in judged.items():
        for late in (False, True):
            teams = defaultdict(list)
            for part, team, hit in rows:
                if part is late:
                    teams[team].append(hit)
            sums = np.array([(sum(h), len(h)) for h in teams.values()], float)
            draws = [(lambda x: x[:, 0].sum() / x[:, 1].sum())(sums[rng.integers(0, len(sums), len(sums))]) for _ in range(2000)]
            print(f"{kind} {'after' if late else 'before'}: {sums[:, 0].sum():.0f} of {sums[:, 1].sum():.0f} = {100 * sums[:, 0].sum() / sums[:, 1].sum():.1f} % "
                  f"[{100 * np.percentile(draws, 2.5):.1f}, {100 * np.percentile(draws, 97.5):.1f}], {len(teams)} teams, left out",
                  {why: n for (k, part, why), n in left.items() if k == kind and part is late})


if __name__ == "__main__":
    main()
