"""Do teams keep changing their starting eleven, taking off starters early, spreading their shots and throwing long? And do they rest players? Read only.

Written before the only run. Same method as test_team_habits.py: earlier matches must foretell the next one against the league at the same venue.
  new starters      players in the starting eleven who did not start the team's match before (at most 21 days earlier)
  off before 60     starters with fewer than 60 minutes. Red cards and injuries are in it, for the player statistics do not tell them apart
  different shooters players of the team with a shot, as a share of the team's shots
  long throws       shots that the source marks as coming from a throw-in set piece
  Gate     four are tried: z >= 3, the same sign before and after 2026-09-15, and at least 1,000 team matches.
  Rest     new starters when the match before was 4 days ago or less against 6 to 8 days, for the same team: the mean over teams of the difference, teams with
           at least two matches of each. Teams drawn again for the interval. YES if the whole 95 % interval is above 0, NO if it is within -0.5 and 0.5.
  Trust    added after the lines above had been seen, before its own run: the matches needed before a team's own mean weighs as much as the league's, chosen on
           the matches before 2026-09-15 as in fit_team_habit_trust.py. On the later ones it must beat the league's mean with z >= 3 and not lose to the raw mean.
Cup and European matches are not stored, so some of the long rests are shorter than they look. That makes the answer about rest too small, not too large.
Usage: python scripts/offline_v2/test_squad_habits.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from fit_team_habit_trust import CHOICES  # noqa: E402
from test_team_habits import SPLIT, lasting, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import MIN_MATCH_SHOTS  # noqa: E402


def trust(data: list[tuple]) -> str:
    league, team, found = defaultdict(lambda: [0.0, 0.0]), defaultdict(lambda: [0.0, 0]), []
    for key, name, start, counted, base, home in sorted(data, key=lambda r: r[2]):
        level, past, value = league[key, home], team[name], counted / base
        if level[1] > 40 and past[1] >= 5:
            found.append((past[0], past[1], value - level[0] / level[1], start >= SPLIT))
        if level[1]:
            past[0] += value - level[0] / level[1]
            past[1] += 1
        level[0] += value
        level[1] += 1
    total, count, real, late = (np.array(x) for x in zip(*found))
    late = late.astype(bool)
    loss = lambda keep, use: (real[use] - total[use] / (count[use] + keep)) ** 2  # noqa: E731
    best = min(CHOICES, key=lambda keep: loss(keep, ~late).mean())
    gain = real[late] ** 2 - loss(best, late)
    z = gain.mean() / gain.std() * np.sqrt(len(gain))
    raw = loss(0, late).mean() - loss(best, late).mean()
    return f"trust {best} on {int((~late).sum())} | later {int(late.sum())}: z {z:.1f} against the league, {raw:+.3f} against the raw mean | {'USE' if z >= 3 and raw >= 0 else 'DO NOT USE'}"


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    shots, _, _, _ = load(database)
    fields = ("player_id", "substitute", "statistics.minutesPlayed")
    documents = sorted(database.raw_player_stats.find({}, {"_id": 0, "match_key": 1, "league_key": 1, "start_time": 1, "home_team_key": 1, "away_team_key": 1,
                                                           **{f"{s}.{f}": 1 for s in ("home", "away") for f in fields}}), key=lambda r: (r["start_time"], r["match_key"]))
    rows, before, rest = defaultdict(list), {}, defaultdict(lambda: ([], []))
    for r in documents:
        found = shots.get(r["match_key"], [])
        for side in ("home", "away"):
            team, start, home = r[f"{side}_team_key"], r["start_time"], side == "home"
            eleven = {p["player_id"]: int((p.get("statistics") or {}).get("minutesPlayed") or 0) for p in r[side] if not p.get("substitute")}
            if len(eleven) != 11:
                before.pop(team, None)
                continue
            add = lambda name, counted, base=1.0: rows[name].append((r["league_key"], team, start, float(counted), float(base), home))  # noqa: B023, E731
            if team in before and (days := (start - before[team][0]).total_seconds() / 86400) <= 21:
                new = len(set(eleven) - before[team][1])
                add("new starters", new)
                if days <= 4.5 or 5.5 <= days <= 8.5:
                    rest[team][days > 5].append(new)
            before[team] = (start, set(eleven))
            add("off before 60", sum(minutes < 60 for minutes in eleven.values()))
            own = [s for s in found if s.get("isHome") is home]
            if len(found) >= MIN_MATCH_SHOTS and own:
                add("different shooters", len({(s.get("player") or {}).get("id") for s in own}), len(own))
                add("long throws", sum(s.get("situation") == "throw-in-set-piece" for s in own))
    for name, data in rows.items():
        v = lasting(data)
        means = defaultdict(list)
        for row in data:
            means[row[1]].append(row[3] / row[4])
        teams = np.sort([np.mean(m) for m in means.values() if len(m) >= 8])
        print("PASSED" if v["matches"] >= 1000 and v.get("z", 0) >= 3 and v["before"] > 0 and v["after"] > 0 else "FAILED", name, v,
              f"| mean {np.mean([row[3] / row[4] for row in data]):.2f}, teams from {teams[0]:.2f} to {teams[-1]:.2f}")
        print("  ", trust(data))
    gaps = np.array([np.mean(short) - np.mean(long) for short, long in rest.values() if min(len(short), len(long)) >= 2])
    rng = np.random.default_rng(1)
    low, high = np.quantile(rng.choice(gaps, (4000, len(gaps))).mean(1), [0.025, 0.975])
    verdict = "YES" if low > 0 else "NO" if low > -0.5 and high < 0.5 else "OPEN"
    every = [np.mean([x for pair in rest.values() for x in pair[i]]) for i in (0, 1)]
    print(f"rest: {len(gaps)} teams, {gaps.mean():+.2f} [{low:+.2f}, {high:+.2f}] {verdict} | new starters after 4 days or less {every[0]:.2f} ({sum(len(p[0]) for p in rest.values())}), after 6 to 8 {every[1]:.2f} ({sum(len(p[1]) for p in rest.values())})")


if __name__ == "__main__":
    main()
