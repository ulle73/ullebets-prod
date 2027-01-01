"""How many corners, shots and shots on target two teams should get: the goal odds, the league's level and how the teams have played. Standard library only.

Model L of research tests 376 to 378, learned on 77,000 matches from 2005 on and frozen on 31 December 2026. Nothing is learned here but the form:
  shape    how shots, shots on target and corners follow the expected goals of both teams
  runs     for each of the three counts and two lengths of memory, the league's level and every team's attack and defence, one day of matches at a time.
           The matches of a day are all forecast before any of them is counted. A new season keeps the teams' form
  corners  shape * level * the twelve signals of form, weighed as learned on the seasons before 2026. Shots and shots on target the same, with weights of their own
team_form.json holds the numbers as they stood when season 2025 was over, made by scripts/research/e401_team_corners_in_the_app.py. The season after is played
through again from its first day each time, so that the form depends on the results alone and not on when it was worked out.
"""
from __future__ import annotations

from collections import defaultdict
from functools import cache
import json
from math import exp, log
from pathlib import Path

SEASON = 2026
STATS = ("totalShots", "shotsOnGoal", "cornerKicks")
MEMORY = (10, 40)  # matches after which a result counts half
# How long the league's level remembers, what it keeps over the summer, and how much of the other leagues' common movement it takes over at once
LEVEL = {"totalShots": (240, .6, 0.), "shotsOnGoal": (480, 1., 1.), "cornerKicks": (480, 1., 0.)}
PRIOR = 5.  # average matches that every team starts with
# The weights of the twelve signals for shots, two for each count and memory in the order of STATS and MEMORY: the team's attack and the opponent's defence. Those for corners are in
# team_form.json. Both are from the same model, by scripts/research/e410_shots_in_the_app.py
SHOTS = (0.48659890624105934, 0.6585330109834627, 0.25439443962338704, 0.24676739122626104, -0.13708486564845707, -0.1307433416953404,
         0.05152584461369314, -0.023900539080005757, 0.0010815314569061006, 0.020751508869115875, -0.031229257929433166, -0.018707828459414776)
# For shots on target, by scripts/research/e413_lock.py
TARGETS = (0.27548493948240826, 0.3696123092582871, 0.09717086171450809, 0.07082250873979397, -0.13284868348401624, 0.0012895675255198353,
           0.31438032304945046, 0.06852574279010797, 0.025088285543904954, 0.04834191053678541, -0.03070809375460831, -0.046772633481034144)
SAME = .39  # a league where a larger share of the shots is on target counts shots in another way


@cache
def frozen() -> dict:
    return json.loads(Path(__file__).with_name("team_form.json").read_text(encoding="utf-8"))


def country(league: str) -> str:
    """Teams keep their form when they move between the divisions of a country."""
    return league.rstrip("0123456789")


def base(stat: str, goals: tuple[float, float]) -> tuple[float, float]:
    """What the goal odds alone say about the count of both teams."""
    own, other, at_home, bend = frozen()["shape"][stat]
    a, b = log(goals[0]), log(goals[1])
    return exp(own * a + other * b + at_home + bend * a * a), exp(own * b + other * a + bend * b * b)


def comparable(matches: list[dict]) -> list[dict]:
    """The matches of the leagues that count shots as the others do."""
    shots, target = defaultdict(float), defaultdict(float)
    for m in matches:
        shots[m["league"]] += sum(m["counts"]["totalShots"])
        target[m["league"]] += sum(m["counts"]["shotsOnGoal"])
    return [m for m in matches if sum(m["counts"]["totalShots"]) > 0 and target[m["league"]] / shots[m["league"]] < SAME]


def played(run: dict, stat: str, memory: int, matches: list[dict], mean: float, bases=None) -> tuple[dict, list]:
    """The run after these matches, and the forecast of each. run: level (league -> two sums) and teams (country -> name -> four sums).
    matches: league, season, day, home, away and counts, in any order. bases: what the odds say about each match, if not by the frozen shape."""
    half, summer, world = LEVEL[stat]
    dl, dt, prior = .5 ** (1 / half), .5 ** (1 / memory), PRIOR * mean
    level = {league: [*v, 0] for league, v in run["level"].items()}
    teams = {land: {name: list(v) for name, v in names.items()} for land, names in run["teams"].items()}
    season_of, start, out = {}, {}, [None] * len(matches)
    order = sorted(range(len(matches)), key=lambda i: (matches[i]["day"], matches[i]["league"], matches[i]["home"]))
    i = 0
    while i < len(order):
        j = i
        while j < len(order) and matches[order[j]]["day"] == matches[order[i]]["day"]:
            j += 1
        today, i = order[i:j], j
        season, shift, done = matches[today[0]]["season"], {}, []
        if world:
            now = {x: log(v[0] / v[1]) - start[x] for x, v in level.items() if season_of.get(x) == season}
            size = {x: level[x][2] for x in now}
            for league in {matches[r]["league"] for r in today}:
                others = [(now[x] * size[x] / (size[x] + 40), size[x] / (size[x] + 40)) for x in now if x != league]
                mine = level[league][2] if season_of.get(league) == season else 0
                shift[league] = world * sum(v for v, _ in others) / (sum(w for _, w in others) + 1) * 60 / (60 + mine) if others else 0.
        for r in today:
            m, league = matches[r], matches[r]["league"]
            b = bases[r] if bases is not None else base(stat, m["goals"])
            if league not in level:
                level[league] = [mean * 20, sum(b) / 2 * 20, 0]
            if season_of.get(league) != season:
                v = level[league]
                season_of[league], start[league] = season, log(v[0] / v[1])
                level[league] = [v[0] * summer, v[1] * summer, 0]
            at = level[league][0] / level[league][1] * exp(shift.get(league, 0.))
            home, away = (teams.setdefault(country(league), {}).setdefault(m[side], [0., 0., 0., 0.]) for side in ("home", "away"))
            (ah, dh), (aa, da) = (ratios(x, prior) for x in (home, away))
            mh, ma = b[0] * at, b[1] * at
            out[r] = dict(count=(mh * ah * da, ma * aa * dh), level=at, form=(ah, dh, aa, da))
            done.append((r, league, home, away, b, mh, ma, ah, dh, aa, da))
        for r, league, home, away, b, mh, ma, ah, dh, aa, da in done:
            y, v = matches[r]["counts"][stat], level[league]
            effect = sum(out[r]["count"]) / (mh + ma)
            v[0], v[1], v[2] = v[0] * dl + sum(y), v[1] * dl + sum(b) * effect, v[2] + 1
            for x, at, got, expected in ((home, 0, y[0], mh * da), (away, 0, y[1], ma * dh), (away, 2, y[0], mh * ah), (home, 2, y[1], ma * aa)):
                x[at], x[at + 1] = x[at] * dt + got, x[at + 1] * dt + expected
    return dict(level={league: v[:2] for league, v in level.items()}, teams=teams), out


def ratios(sums, prior: float) -> tuple[float, float]:
    """Attack and defence of a team against what was expected. One is as expected."""
    return (sums[0] + prior) / (sums[1] + prior), (sums[2] + prior) / (sums[3] + prior)


def form(matches: list[dict]) -> dict:
    """What the season so far says: league -> level of corners, and (country, name) -> what the team's own form and its opponents' add, in logs. shots and targets: the same for shots and for shots on target."""
    f, matches = frozen(), comparable(matches)
    runs = {(stat, memory): played(f["runs"][f"{stat}|{memory}"], stat, memory, matches, f["mean"][stat])[0] for stat in STATS for memory in MEMORY}
    names = {(land, name) for run in runs.values() for land, names in run["teams"].items() for name in names}
    now = {m["league"] for m in matches}  # a league without a match this season, or that counts shots in another way, says nothing

    def weighed(counted: str, weights) -> dict:
        teams = {}
        for land, name in names:
            attack = defence = 0.
            for n, (stat, memory) in enumerate((stat, memory) for stat in STATS for memory in MEMORY):
                a, d = ratios(runs[stat, memory]["teams"].get(land, {}).get(name, (0., 0., 0., 0.)), PRIOR * f["mean"][stat])
                attack, defence = attack + weights[2 * n] * log(a), defence + weights[2 * n + 1] * log(d)
            teams[land, name] = attack, defence
        return dict(level={league: v[0] / v[1] for league, v in runs[counted, MEMORY[-1]]["level"].items() if league in now}, teams=teams)
    return {**weighed("cornerKicks", f["weights"]), "shots": weighed("totalShots", SHOTS), "targets": weighed("shotsOnGoal", TARGETS)}


def _count(stat: str, said: dict, league: str, home: str, away: str, goals: tuple[float, float]) -> tuple[float, float] | None:
    h, a = (said["teams"].get((country(league), name)) for name in (home, away))
    if league not in said["level"] or h is None or a is None:
        return None
    plain, level = base(stat, goals), said["level"][league]
    return plain[0] * level * exp(h[0] + a[1]), plain[1] * level * exp(a[0] + h[1])


def corners(said: dict, league: str, home: str, away: str, goals: tuple[float, float]) -> tuple[float, float] | None:
    """Our own expected corners of both teams. said: from form. Nothing for a league or a team it has never seen."""
    return _count("cornerKicks", said, league, home, away, goals)


def shots(said: dict, league: str, home: str, away: str, goals: tuple[float, float]) -> tuple[float, float] | None:
    """The same for shots."""
    return _count("totalShots", said["shots"], league, home, away, goals)


def targets(said: dict, league: str, home: str, away: str, goals: tuple[float, float]) -> tuple[float, float] | None:
    """The same for shots on target."""
    return _count("shotsOnGoal", said["targets"], league, home, away, goals)
