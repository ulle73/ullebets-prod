"""Learn what each player changes in the shots for and against, beyond 218. The model and its limits are in lineup_model.py, the test in 371."""
from __future__ import annotations

from collections import defaultdict

import numpy as np

from ullebets_v2.ev_model.lineup_model import FEWEST, PLAYER_SD, TEAM_SD, WINDOW


def by_team(lineups: list[dict]) -> dict[str, list[tuple]]:
    """team -> (start, match, set of starters), oldest first. lineups: match_key, start, team, eleven."""
    out = defaultdict(list)
    for row in lineups:
        out[row["team"]].append((row["start"], row["match_key"], frozenset(row["eleven"])))
    return {team: sorted(rows, key=lambda r: r[:2]) for team, rows in out.items()}


def usual(matches: list[tuple]) -> dict:
    share = defaultdict(float)
    for _, _, eleven in matches:
        for p in eleven:
            share[p] += 1 / len(matches)
    return dict(share)


def usual_now(teams: dict, now: float) -> dict:
    """The usual eleven of every team from its matches of the last 180 days."""
    out = {}
    for team, rows in teams.items():
        recent = [r for r in rows if now - WINDOW <= r[0] < now]
        if len(recent) >= FEWEST:
            out[team] = dict(matches=len(recent), usual={p: round(s, 4) for p, s in usual(recent).items()})
    return out


def trained_deviations(teams: dict) -> dict:
    """(match, team) -> player -> started less the share in the team's other matches within 180 days. All of them have been played."""
    out = {}
    for team, rows in teams.items():
        for start, match, eleven in rows:
            others = [r for r in rows if r[1] != match and abs(r[0] - start) <= WINDOW]
            if len(others) >= FEWEST:
                share = usual(others)
                out[match, team] = {p: (p in eleven) - share.get(p, 0.) for p in {*eleven, *share}}
    return out


def learn(rows: list[dict], found: dict, spread: float) -> tuple[dict, int]:
    """player -> own shots, shots conceded, as shares of the forecast. rows: one per match and team, with y and the mean of 218.

    A level for home and away and one number per team are learned beside them and left out, so that a team that has become better since
    the forecast was made is not put down to its players."""
    rows = [r for r in rows if (r["match_key"], r["team"]) in found and (r["match_key"], r["rival"]) in found and r["mean"] > 0]
    if not rows:
        return {}, 0
    names = sorted({p for r in rows for t in ("team", "rival") for p in found[r["match_key"], r[t]]})
    at, places = {p: i for i, p in enumerate(names)}, {t: i for i, t in enumerate(sorted({r[k] for r in rows for k in ("team", "rival")}))}
    own, rival = np.zeros((2, len(rows), len(names)))
    a, b = np.zeros((2, len(rows), len(places)))
    for i, r in enumerate(rows):
        for table, teams, t in ((own, a, r["team"]), (rival, b, r["rival"])):
            teams[i, places[t]] = 1
            for p, x in found[r["match_key"], t].items():
                table[i, at[p]] = x
    mean = np.array([r["mean"] for r in rows], float)
    error = np.array([r["y"] for r in rows], float) / mean - 1
    home = np.array([r["home"] for r in rows], float)
    known = np.outer(home, home) + np.outer(1 - home, 1 - home) + TEAM_SD ** 2 * (a @ a.T + b @ b.T) + PLAYER_SD ** 2 * (own @ own.T + rival @ rival.T)
    alpha = np.linalg.solve(known + np.diag(spread / mean), error)
    attack, defence = PLAYER_SD ** 2 * own.T @ alpha, PLAYER_SD ** 2 * rival.T @ alpha
    return {p: [round(float(x), 6), round(float(y), 6)] for p, x, y in zip(names, attack, defence)}, len(rows) // 2
