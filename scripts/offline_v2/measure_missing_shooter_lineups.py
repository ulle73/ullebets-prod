"""How much less does a team shoot when its most frequent shooter does not play, and who takes the shots? Read only.

Written before the numbers were seen. measure_missing_shooter.py was BLOCKED: only 10 absences could be told from the match events. The statistics per player
say who played, so the question is asked again with the same shooter, the same counts and the same limits.
  Shooter  the player with most shots in the team's last 10 matches, all within 120 days, who played in at least 7 of them and had 15 % of the shots or more.
  Away     no minutes in the match. Compared with the matches the same kind of shooter started. Matches where the shooter came on are left out.
  Count    the team's shots, shots on target, xG and goals (sums over the players) against the same ten matches before, what the opponent has allowed in its last
           ten, and home or away. The answer is the ratio to the matches the shooter started, from a Poisson count learnt on those.
  Mates    the shots of all the others against what they had in the ten matches, and the same for the one with next most shots among those who play.
  FEWER    z -3 or less with the ratio below 1 in the matches before and after 2026-09-15. MORE the same above 1.
  NO       |z| below 3 and the whole 95 % interval within 0.9 and 1.1.
  OPEN     anything else.
Six numbers are judged, hence z 3. The interval comes from drawing teams again. A check that must find nothing: the last match the shooter started before being away.
Red cards are left in. Whoever is away may be so because the coach rests many: the number says what usually happens, not what the player alone is worth.
Nothing here is tested against odds: Unibet knows who is missing too.
Usage: python scripts/offline_v2/measure_missing_shooter_lineups.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from datetime import UTC, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_pressure_spells import fit  # noqa: E402
from test_team_habits import SPLIT  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

WINDOW, DAYS, SEEN, SHARE = 10, timedelta(days=120), 7, 0.15
NAMES = ("shots", "on target", "xG", "goals")
TARGET, WIDE, BLOCKED = "onTargetScoringAttempt", "shotOffTarget", "blockedScoringAttempt"
RNG = np.random.default_rng(1)


def side(players: list[dict]) -> tuple[Counter, dict, list[float]]:
    """Shots per player, who played and whether from the start, and the four counts of the team."""
    shots, who, team = Counter(), {}, np.zeros(4)
    for p in players:
        s = p.get("statistics") or {}
        if not s.get("minutesPlayed"):
            continue
        n = sum(int(s.get(f) or 0) for f in (TARGET, WIDE, BLOCKED))
        shots[p["player_id"]] += n
        who[p["player_id"]] = not p.get("substitute")
        team += [n, int(s.get(TARGET) or 0), float(s.get("expectedGoals") or 0), int(s.get("goals") or 0)]
    return shots, who, team.tolist()


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    fields = ("player_id", "substitute", *(f"statistics.{f}" for f in ("minutesPlayed", TARGET, WIDE, BLOCKED, "expectedGoals", "goals")))
    documents = sorted(database.raw_player_stats.find({}, {"_id": 0, "match_key": 1, "start_time": 1, "home_team_key": 1, "away_team_key": 1,
                                                           **{f"{s}.{f}": 1 for s in ("home", "away") for f in fields}}), key=lambda r: (r["start_time"], r["match_key"]))
    games = defaultdict(list)
    for r in documents:
        sides, teams = [side(r["home"]), side(r["away"])], (r["home_team_key"], r["away_team_key"])
        start = r["start_time"] if r["start_time"].tzinfo else r["start_time"].replace(tzinfo=UTC)
        for i in (0, 1):
            games[teams[i]].append((r["match_key"], start, i == 0, *sides[i], sides[1 - i][2], teams[1 - i]))
    allowed = {(row[0], team): np.mean([x[6] for x in rows[max(0, n - WINDOW):n]], axis=0) if n >= 5 else None for team, rows in games.items() for n, row in enumerate(rows)}
    rows, people, ahead, came_on = [], set(), [], 0
    for t, (team, own) in enumerate(sorted(games.items())):
        for n in range(WINDOW, len(own)):
            past, g = own[n - WINDOW:n], own[n]
            other = allowed[g[0], g[7]]
            if g[1] - past[0][1] > DAYS or other is None or min(other) <= 0:
                continue
            total = sum((x[3] for x in past), Counter())
            who, most = min(total.items(), key=lambda p: (-p[1], p[0]))
            base = np.mean([x[5] for x in past], axis=0)
            if sum(who in x[4] for x in past) < SEEN or most < SHARE * sum(x[5][0] for x in past) or base.min() <= 0:
                continue
            if g[4].get(who) is False:
                came_on += 1
                continue
            away = who not in g[4]
            second = min(((-total[p], p) for p in g[4] if p != who and total[p]), default=(0, None))
            if second[1] is None:
                continue
            if away:
                people.add((team, who))
            ahead.append(not away and n + 1 < len(own) and who not in own[n + 1][4])
            rows.append([t, g[1] >= SPLIT, away, most / WINDOW, g[5][0] - g[3][who], base[0] - most / WINDOW, g[2], g[3][second[1]], -second[0] / WINDOW,
                         *g[5], *np.log(base), *np.log(other)])
    d, ahead = np.array(rows, float), np.array(ahead)
    team, late, hit = d[:, 0], d[:, 1] == 1, d[:, 2] == 1
    print(len(d), "rows,", len(games), "teams,", int(hit.sum()), "matches without the shooter,", len(people), "shooters,", int(ahead.sum()), "last before one,", came_on, "came on, left out")
    places = [np.flatnonzero(team == t) for t in np.unique(team)]

    def ratio(x, y, of, rest):
        return y[of].sum() / np.exp(x[of] @ fit(x[rest], y[rest])).sum()

    def study(name, x, y, mark, judge):
        use = ~hit | mark
        whole = ratio(x, y, mark, use & ~mark)
        drawn = []
        for _ in range(300):
            i = np.concatenate([places[p] for p in RNG.integers(0, len(places), len(places))])
            m, u = mark[i], use[i]
            drawn.append(ratio(x[i], y[i], m, u & ~m))
        sd = np.log(drawn).std()
        z, (low, high) = np.log(whole) / sd, np.exp(np.log(whole) + np.array([-1.96, 1.96]) * sd)
        parts = [ratio(x, y, mark & half, use & ~mark) for half in (~late, late)]
        verdict = "check" if not judge else "FEWER" if z <= -3 and max(parts) < 1 else "MORE" if z >= 3 and min(parts) > 1 else "NO" if abs(z) < 3 and low > 0.9 and high < 1.1 else "OPEN"
        print(f"{name}: {y[mark].mean():.3f}, ratio {whole:.3f} [{low:.3f}, {high:.3f}] z {z:+.2f} | before {parts[0]:.2f} after {parts[1]:.2f} | {verdict}")
        return whole

    shared = np.c_[np.ones(len(d)), d[:, 6]]
    for k, name in enumerate(NAMES):
        x = np.c_[shared, d[:, 13 + k], d[:, 17 + k], d[:, 13], d[:, 17]] if k else np.c_[shared, d[:, 13], d[:, 17]]
        study(name, x, d[:, 9 + k], hit, True)
        study("  last match before", x, d[:, 9 + k], ahead, False)
    for name, count, usual in (("the others' shots", 4, 5), ("the next shooter's shots", 7, 8)):
        x = np.c_[shared, np.log(d[:, usual]), d[:, 17]]
        lift = study(name, x, d[:, count], hit, True)
        study("  last match before", x, d[:, count], ahead, False)
        print(f"  {d[hit, count].mean():.2f} a match, {d[hit, count].mean() / lift:.2f} expected; the one away used to take {d[hit, 3].mean():.2f}")


if __name__ == "__main__":
    main()
