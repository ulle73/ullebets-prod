"""Does who referees say anything about the cards and the fouls of the next match? Read only.

Walks forward in time. Before each match: the league's mean per match so far, times both teams' own and drawn counts (the weights of
teamprofiles/habits.py), and on top the referee: counted in the referee's earlier matches with us against what those matches were expected to have,
pulled toward 1 by a number of matches. The career counts from the source are not used, since they include later matches.
Matches where the referee has at least three earlier ones with us are judged. The pull (3, 5, 10, 20, 40 or 80 matches) and the spread are chosen on
matches before 2026-09-15 and judged on later ones only.

Rules, written before any count per referee was seen. Two tries, yellow cards and fouls:
  helps   the forecast with the referee has lower Poisson loss than without on the later matches, z >= 3 with the match as the unit, and the
          gain is positive in both halves of them. Then the referee's own number may be shown as something that lasts.
  level   the chance of over the middle line, five equal groups by chance: none further from what happened than 2.5 standard errors. Needed,
          together with "helps", for showing a chance or for letting the referee change one we show.
Also told, no rule: the fifth of the matches with the strictest against the mildest referees, and the same with one count per referee.
Usage: python scripts/offline_v2/test_referees.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from datetime import UTC
from pathlib import Path

import numpy as np
from scipy.stats import nbinom

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_team_habits import SPLIT, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import NEXT_COUNTS  # noqa: E402

PULLS, EARLIER, LEAGUE, TEAM = (3, 5, 10, 20, 40, 80), 3, 30, 5
LINES = {"yellowCards": 3.5, "fouls": 23.5}


def loss(seen: np.ndarray, mean: np.ndarray) -> np.ndarray:
    return mean - seen * np.log(mean)


def walk(stat: str, results: dict, stats: dict, named: dict) -> tuple[list[dict], Counter]:
    own_trust, drawn_trust = NEXT_COUNTS[stat]
    venue, teams, referees = defaultdict(lambda: [0.0, 0]), defaultdict(lambda: [0.0, 0]), defaultdict(list)
    rows, dropped = [], Counter()
    for key, r in sorted(results.items(), key=lambda item: (item[1]["start_time"], item[0])):
        real = [stats[key].get((stat, "ALL", side)) for side in ("home", "away")]
        if ("cornerKicks", "ALL", "home") not in stats[key] or (stat == "fouls" and None in real):
            dropped["no statistic"] += 1
            continue
        real = [float(x or 0) for x in real]  # the source leaves out yellow cards when nobody got one
        sides = (("home", r["home_team_key"], r["away_team_key"]), ("away", r["away_team_key"], r["home_team_key"]))
        ready = all(venue[r["league_key"], side][1] >= LEAGUE and teams[team, "own"][1] >= TEAM and teams[team, "drawn"][1] >= TEAM for side, team, _ in sides)
        if ready:
            mean = 0.0
            for side, team, other in sides:
                level = venue[r["league_key"], side]
                part = level[0] / level[1]
                for (seen, n), trust in ((teams[team, "own"], own_trust), (teams[other, "drawn"], drawn_trust)):
                    part *= (seen + trust) / (n + trust)
                mean += part
            who = named.get(key)
            if who is None:
                dropped["no referee"] += 1
            else:
                before = referees[who]
                if len(before) >= EARLIER:
                    start = r["start_time"] if r["start_time"].tzinfo else r["start_time"].replace(tzinfo=UTC)
                    rows.append({"late": start >= SPLIT, "time": start.timestamp(), "who": who, "n": len(before), "seen": sum(real), "mean": mean,
                                 "had": sum(x for x, _ in before), "due": sum(x for _, x in before)})
                else:
                    dropped["few earlier matches"] += 1
                before.append((sum(real), mean))
        else:
            dropped["league or team too new"] += 1
        for number, (side, team, other) in enumerate(sides):
            level = venue[r["league_key"], side]
            if level[1] >= 10:
                for name in ((team, "own"), (other, "drawn")):
                    teams[name][0] += real[number] / (level[0] / level[1])
                    teams[name][1] += 1
        for number, (side, _, _) in enumerate(sides):
            venue[r["league_key"], side][0] += real[number]
            venue[r["league_key"], side][1] += 1
    return rows, dropped


def study(stat: str, rows: list[dict]) -> None:
    t = {name: np.array([row[name] for row in rows], float) for name in ("late", "time", "n", "seen", "mean", "had", "due")}
    who, late = np.array([row["who"] for row in rows]), t["late"] == 1
    usual = t["due"] / t["n"]
    factor = {pull: (t["had"] + pull * usual) / (t["due"] + pull * usual) for pull in PULLS}
    pull = min(PULLS, key=lambda p: loss(t["seen"][~late], (t["mean"] * factor[p])[~late]).mean())
    # The forecast is set to the earlier matches' level, with and without the referee alike.
    level = {name: t["seen"][~late].sum() / m[~late].sum() for name, m in (("without", t["mean"]), ("with", t["mean"] * factor[pull]))}
    plain, full = t["mean"] * level["without"], t["mean"] * factor[pull] * level["with"]
    gain = (loss(t["seen"], plain) - loss(t["seen"], full))[late]
    z = gain.mean() / (gain.std(ddof=1) / np.sqrt(len(gain)))
    half = np.argsort(np.argsort(t["time"][late])) < late.sum() / 2
    parts = [gain[half].mean(), gain[~half].mean()]
    helps = z >= 3 and min(parts) > 0
    print(f"{stat}: {(~late).sum()} matches to fit on, {late.sum()} judged, {len(set(who[late]))} referees, earlier matches per referee {np.median(t['n'][late]):.0f} in the middle")
    print(f"  pull {pull}, gain per match {gain.mean():.5f}, z {z:.2f}, halves {parts[0]:.5f} {parts[1]:.5f} -> helps {'PASSED' if helps else 'FAILED'}")
    spread = max((((t["seen"] - full)[~late] ** 2 - full[~late]) / full[~late] ** 2).mean(), 1e-6)
    over = nbinom.sf(np.floor(LINES[stat]), 1 / spread, 1 / (1 + spread * full[late]))
    hit = t["seen"][late] > LINES[stat]
    worst = 0.0
    for group in np.array_split(np.argsort(over), 5):
        error = np.sqrt((over[group] * (1 - over[group])).sum()) / len(group)
        off = (hit[group].mean() - over[group].mean()) / error
        worst = max(worst, abs(off))
        print(f"  over {LINES[stat]}: said {100 * over[group].mean():.1f} %, was {100 * hit[group].mean():.1f} %, {off:+.1f} errors")
    print(f"  worst {worst:.1f} errors -> level {'PASSED' if worst <= 2.5 else 'FAILED'}")
    order = np.argsort(factor[pull][late])
    fifth = len(order) // 5
    for name, group in (("mildest fifth", order[:fifth]), ("strictest fifth", order[-fifth:])):
        print(f"  {name}: {t['seen'][late][group].mean():.2f} a match, {plain[late][group].mean():.2f} expected without the referee, {full[late][group].mean():.2f} with")
    one = {name: (t["seen"][late & (who == name)].sum() / plain[late & (who == name)].sum(), t["had"][late & (who == name)][0] / t["due"][late & (who == name)][0])
           for name in set(who[late]) if (late & (who == name)).sum() >= 3}
    pairs = np.array(list(one.values()))
    # Added after the verdict and decides nothing: only 27 matches were there to choose the pull on, so would any pull have passed?
    ids, rng = np.where(late)[0], np.random.default_rng(1)
    tried = []
    for p in (*PULLS, 160, 320):
        model = t["mean"] * (t["had"] + p * usual) / (t["due"] + p * usual)
        g = [loss(t["seen"][ids], m[ids] * t["seen"][ids].sum() / m[ids].sum()) for m in (t["mean"], model)]
        g = g[0] - g[1]
        tried.append(f"{p}: {g.mean() / (g.std(ddof=1) / np.sqrt(len(g))):+.2f}")
    print("  after the verdict, z for every pull, set to the judged matches' level:", ", ".join(tried))
    ranked = ids[np.argsort((t["had"] / t["due"])[ids])]
    rate = lambda group: t["seen"][group].sum() / t["mean"][group].sum()  # noqa: E731
    draws = [rate(rng.choice(ranked[-fifth:], fifth)) / rate(rng.choice(ranked[:fifth], fifth)) for _ in range(4000)]
    low, high = np.percentile(draws, [2.5, 97.5])
    print(f"  after the verdict, strictest fifth against mildest, given the teams: {rate(ranked[-fifth:]) / rate(ranked[:fifth]):.3f} [{low:.3f}, {high:.3f}]")
    print(f"  {len(pairs)} referees with three or more judged matches: before against after, correlation {np.corrcoef(pairs.T)[0, 1]:.2f}")


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    _, _, results, stats = load(database)
    named = {row["match_key"]: row["referee_id"] for row in database.match_referees.find({}, {"_id": 0, "match_key": 1, "referee_id": 1})}
    print(len(results), "matches,", len(named), "with a referee")
    for stat in LINES:
        rows, dropped = walk(stat, results, stats, named)
        print("left out", dict(dropped))
        study(stat, rows)


if __name__ == "__main__":
    main()
