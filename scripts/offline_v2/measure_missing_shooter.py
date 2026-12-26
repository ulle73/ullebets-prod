"""How much less does a team shoot when its most frequent shooter is away? Read only.

Written before the numbers were seen. Lineups are only saved from 26 December, so being away is read from the match events.
  Shooter  the player with most shots in the team's last 10 matches, all within 120 days, seen in at least 7 of them and with 15 % of the shots or more.
  Away     no trace (shot, goal, assist, card or substitution) in three matches of the team in a row or more, starting with the match after those 10.
           One or two matches without a trace are left among the others, since a player on the pitch can go unseen: it makes the answer a little small.
           The first five matches away are used.
  Count    the team's shots, shots on target, xG and goals against the same ten matches before, what the opponent has allowed in its last ten,
           home or away and how old the ten matches are (0 to 4 matches). The answer is the ratio to matches where the shooter was not away,
           from a Poisson count learnt on those.
  FEWER    z -3 or less with the ratio below 1 in the matches before and after 2026-09-15. MORE the same above 1.
  NO       |z| below 3 and the whole 95 % interval within 0.9 and 1.1.
  OPEN     anything else.
Four numbers are looked at, hence z 3. The interval comes from drawing teams again. Shown beside it only if shots or xG gets an answer: the shots the
shooter used to take and how many of them the teammates took over. A check that must find nothing: the three matches before the player went away.
Red cards are left in. Nothing here is tested against odds: Unibet knows who is missing too.
Usage: python scripts/offline_v2/measure_missing_shooter.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_pressure_spells import fit  # noqa: E402
from test_team_habits import SPLIT, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import MIN_MATCH_SHOTS  # noqa: E402

WINDOW, DAYS, SEEN, SHARE, RUN, OLD = 10, timedelta(days=120), 7, 0.15, 3, 5
NAMES = ("shots", "on target", "xG", "goals")
RNG = np.random.default_rng(1)


def played(found: list[dict], events: list[dict], home: bool) -> tuple[Counter, set, list[float]]:
    """Shots per player, everyone with a trace, and the four counts of the team."""
    own = [s for s in found if s.get("isHome") is home]
    shots = Counter((s.get("player") or {}).get("id") for s in own)
    seen = {i[k]["id"] for i in events for k in ("player", "playerIn", "playerOut", "assist1", "assist2") if isinstance(i.get(k), dict) and i[k].get("id")}
    return shots, seen | set(shots), [len(own), sum(s.get("shotType") in ("goal", "save") for s in own), sum(s.get("xg") or 0 for s in own),
                                      sum(s.get("shotType") == "goal" for s in own)]


def main() -> None:
    shots, incidents, results, _ = load(get_database(V2Config.from_env(ROOT)))
    order = sorted(results, key=lambda k: results[k]["start_time"])
    cut = SPLIT.replace(tzinfo=None) if results[order[0]]["start_time"].tzinfo is None else SPLIT
    games = defaultdict(list)
    for key in order:
        r, found = results[key], shots.get(key, [])
        if len(found) < MIN_MATCH_SHOTS or not incidents.get(key):
            continue
        sides = [played(found, incidents[key], home) for home in (True, False)]
        for i, team in enumerate((r["home_team_key"], r["away_team_key"])):
            games[team].append((key, r["start_time"], i == 0, *sides[i], sides[1 - i][2], (r["home_team_key"], r["away_team_key"])[1 - i]))
    allowed = {}
    for team, rows in games.items():
        for n, row in enumerate(rows):
            allowed[row[0], team] = np.mean([x[6] for x in rows[max(0, n - WINDOW):n]], axis=0) if n >= 5 else None
    rows, people, before = [], set(), []
    for t, (team, all_games) in enumerate(sorted(games.items())):
        for n in range(WINDOW, len(all_games)):
            past = all_games[n - WINDOW:n]
            if all_games[n - 1][1] - past[0][1] > DAYS:
                continue
            total = sum((g[3] for g in past), Counter())
            total.pop(None, None)
            if not total:
                continue
            who, most = min(total.items(), key=lambda p: (-p[1], p[0]))
            base = np.mean([g[5] for g in past], axis=0)
            if sum(who in g[4] for g in past) < SEEN or most < SHARE * sum(g[5][0] for g in past) or base.min() <= 0:
                continue
            gone = 0
            while n + gone < len(all_games) and who not in all_games[n + gone][4]:
                gone += 1
            for old in range(OLD):
                if n + old >= len(all_games) or all_games[n + old][1] - past[-1][1] > DAYS:
                    break
                g = all_games[n + old]
                away = gone >= RUN and old < gone
                other = allowed[g[0], g[7]]
                if other is None or min(other) <= 0 or (gone >= RUN and not away):
                    continue
                # The three matches before the player went away, seen from the same ten matches.
                ahead = next((k for k in range(1, 4) if n + old + k + RUN <= len(all_games)
                              and all(who not in x[4] for x in all_games[n + old + k:n + old + k + RUN]) and who in all_games[n + old + k - 1][4]), None)
                if away:
                    people.add((team, who, n))
                before.append(not away and ahead is not None)
                rows.append([t, g[1] >= cut, away, most / WINDOW, sum(g[5][:1]) - g[3][who], base[0] - most / WINDOW, g[2], *[old == k for k in range(1, OLD)],
                             *g[5], *np.log(base), *np.log(other)])
    d, ahead = np.array(rows, float), np.array(before)
    team, late, hit = d[:, 0], d[:, 1] == 1, d[:, 2] == 1
    print(len(d), "rows,", len(games), "teams,", int(hit.sum()), "matches without the shooter,", len(people), "absences,", int(ahead.sum()), "rows just before one")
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
        verdict = "" if not judge else "FEWER" if z <= -3 and max(parts) < 1 else "MORE" if z >= 3 and min(parts) > 1 else "NO" if abs(z) < 3 and low > 0.9 and high < 1.1 else "OPEN"
        print(f"{name}: {y[mark].mean():.3f}, ratio {whole:.3f} [{low:.3f}, {high:.3f}] z {z:+.2f} | before {parts[0]:.2f} after {parts[1]:.2f} | {verdict}")
        return whole

    shared = np.c_[np.ones(len(d)), d[:, 6:11]]
    for k, name in enumerate(NAMES):
        x = np.c_[shared, d[:, 15 + k], d[:, 19 + k], d[:, 15], d[:, 19]] if k else np.c_[shared, d[:, 15], d[:, 19]]
        study(name, x, d[:, 11 + k], hit, True)
        study(f"  check, before the absence, {name}", x, d[:, 11 + k], ahead, False)
    x = np.c_[shared, np.log(d[:, 5]), d[:, 19]]
    lift = study("the teammates' shots", x, d[:, 4], hit, False)
    usual, mates = d[hit, 3].mean(), d[hit, 4].mean()
    print(f"the shooter used to take {usual:.2f} a match, the teammates now take {mates:.2f}, {mates - mates / lift:+.2f} against expected")


if __name__ == "__main__":
    main()
