"""Paper bets of 218 with its forecast moved by who starts. Standard library only.

Written on 28 December 2026 before the first decision. The idea FAILED on old matches (docs/research/resultat/371.md): real line-ups did not
make the forecast better, and small differences between players could neither be seen nor ruled out. It plays on paper because the owner
wants to see whether that changes as more matches with line-ups are stored. A good spell here is no proof.
  learned  every night, from every match with line-ups and a forecast of 218: one number per player for the team's own shots and one for
           the shots it concedes, both pulled hard towards nothing (standard deviation 5 percent)
  line-up  a player counts as started, 1 or 0, less how often he has started in the team's matches of the last 180 days. So a team that
           plays its usual eleven changes nothing
  when     once per match and statistic, on the first odds of Unibet after the confirmed line-up, about an hour before kickoff
  needs    both confirmed elevens, at least four earlier line-ups of both teams, the forecast of 218 and the goal odds. If anything is
           missing there is no bet, and the match is left out of the comparison with 218 too
  bets     the rule of 218: only over on shots and shots on goal, odds 1.5 to 4, the line worth most
  beside   what 218 without line-ups says on exactly the same odds. The two are compared at 300 graded bets
218 itself is not touched, and these bets are never added to its own.
"""
from __future__ import annotations

from datetime import timedelta
from math import log

from ullebets_v2.ev_model import average_model
from ullebets_v2.ev_model.average_model import BET_STATS

VERSION = "lineup_v1"
WINDOW = 180 * 86400
FEWEST = 4            # matches with line-ups a team needs before its usual eleven is known
PLAYER_SD = TEAM_SD = .05
LIMITS = (.7, 1.4)    # no line-up moves a team's count further than this
REGULAR = .5
FRESH = timedelta(minutes=15)
NEEDED = 300


def starters(payload: dict) -> dict[str, list[str]]:
    return {side: [str(p["player"]["id"]) for p in payload[side]["players"] if not p.get("substitute")] for side in ("home", "away")}


def deviations(team: dict | None, eleven: list[str]) -> dict[str, float] | None:
    """player -> started less usual share. None when too few matches of the team are known."""
    if team is None or team["matches"] < FEWEST:
        return None
    usual = team["usual"]
    return {p: (p in eleven) - usual.get(p, 0.) for p in {*eleven, *usual}}


def shift(effects: dict, home: dict, away: dict) -> dict[str, float]:
    """What the line-ups multiply each team's expected count by. effects: player -> own shots, shots conceded."""
    def moved(own, rival):
        change = sum(x * effects[p][0] for p, x in own.items() if p in effects) + sum(x * effects[p][1] for p, x in rival.items() if p in effects)
        return min(LIMITS[1], max(LIMITS[0], 1 + change))
    return dict(home=moved(home, away), away=moved(away, home))


def moved(saved: dict, by: dict[str, float]) -> dict:
    """The stored relations of 218 for one match and statistic, with both counts multiplied."""
    pair = by["home"], by["away"]
    return dict(none=[v * m for v, m in zip(saved["none"], pair)], **{k: [[row[0] + log(m), *row[1:]] for row, m in zip(saved[k], pair)] for k in ("early", "late")})


def absent(team: dict, eleven: list[str], names: dict[str, str]) -> list[str]:
    """The regular starters who do not start, the most regular first."""
    gone = sorted((-share, p) for p, share in team["usual"].items() if share >= REGULAR and p not in eleven)
    return [names.get(p) or "Okänd spelare" for _, p in gone]


def decide(stat: str, rows: list[dict], match: dict, learned: dict, goals, hours: float, stage: str, by: dict[str, float] | None) -> dict:
    """The decision with line-ups, and beside it that of 218 on the same odds. by is None when a team is unknown. Without it, or without goal odds, there is no bet."""
    base = average_model.decide(stat, rows, match, learned, goals, hours, stage)
    beside = dict(bet=base["bet"], quotes=base["quotes"])
    if by is None or goals is None:
        return dict(quotes=[], bet=None, reason="too_few_lineups" if by is None else "no_goal_odds", goals=base["goals"], shift=None, base=beside)
    said = average_model.decide(stat, rows, {**match, stat: moved(match[stat], by)}, learned, goals, hours, stage)
    if said["bet"]:
        said["bet"]["book"] = "unibet"  # the grading looks for the last price at the bookmaker named here
    return dict(said, shift=by, base=beside)


__all__ = ["BET_STATS", "FRESH", "NEEDED", "VERSION", "absent", "decide", "deviations", "shift", "starters"]
