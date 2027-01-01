"""Which model the Backtest tab uses for each statistic, and the count it expects. Standard library only. Nothing is stored and no bet is placed here.

The best one in our tests is used, and the next only where the best cannot say anything about the match:
  shots            shots_blend_v1, which was better than 218 on bet365's own lines in 218 matches (413: log loss 34 +- 19 per 10,000 lower with the same kind of goal odds, not surely). 218 in other leagues and without bet365's lines
  shots on target  targets_blend_v1: 218 and the teams' form halfway to bet365's odds (413). 218 against Unibet's odds when bet365 has none
  corners          corners_blend_v1 with Pinnacle's lines (397). 218 without them
  corners by half  corner_halves_v1 (408), from whatever number the match has
  shots by half    shot_halves_v1 (412), from whatever number the match has
  the rest         none. No model of ours has beaten the odds on cards, offsides or fouls, so they have no value
One expected count gives one chance on each line, so the bookmaker that pays most is always worth most. None of it is proven on new matches.
least is the value a bet needs before the model's own rule takes it. None: the rule takes no bets there, or the model has not been tried against odds.
"""
from __future__ import annotations

from math import exp, log

from ullebets_v2.ev_model import average_model as am, bet365_model, corner_halves_model, shot_halves_model, team_corners_model, team_shots_model, team_target_model
from ullebets_v2.ev_model.count_bet_rules import AVERAGE, weights

STATS = ("totalShots", "shotsOnGoal", "cornerKicks")
ODDS, LEAST = (1.5, 4.), .02
HALF = {"first": "1ST", "second": "2ND"}
WHOLE = "ALL"

Ladder = list[dict]  # rows with line, over and under, where one of the two can be missing


def in_order(rows: Ladder) -> bool:
    """A higher line can never be an easier over or a harder under."""
    rows = sorted(rows, key=lambda r: r["line"])
    overs, unders = ([r[side] for r in rows if r.get(side)] for side in ("over", "under"))
    return overs == sorted(overs) and unders == sorted(unders, reverse=True)


def _average(stat: str, scope: str, books: dict, match: dict, learned: dict, goals, hours: float, stage: str) -> dict | None:
    """218 against bet365's odds, or against Unibet's."""
    spread = bet365_model.spread_of(learned, scope)
    ladder = books.get("bet365", {}).get((stat, WHOLE, scope)) or []
    if in_order(ladder) and (market := bet365_model.market_mean(ladder, learned, scope)):
        gap = log(am.expected_counts(match[stat], goals, hours)[scope] / market)
        mean = market * exp(.5 * gap) * (1 + min(1., max(-.5, learned["stages"][weights(stage)]["weight"] * gap)))
    else:
        ladder = [r for r in books.get("unibet", {}).get((stat, WHOLE, scope)) or [] if am.usable(stat, r)]
        found = am.scope_means({scope: ladder}, match[stat], learned, goals, hours, stage) if ladder and in_order(ladder) else {}
        if scope not in found:
            return None
        mean = found[scope]["mean"]
    return dict(model=AVERAGE, mean=mean, spread=spread, least=0. if stat in am.BET_STATS else None)


def expected(books: dict, average: dict | None, goals, ours: dict, pinnacle: dict, hours: float, stage: str, fresh=None) -> dict:
    """(statistic, period, scope) -> model, mean, spread and least.
    books: bookmaker -> (statistic, period, scope) -> rows. average: what 218 has stored about the match and what it has learned, or nothing.
    goals: expected goals of both teams. ours: statistic -> what the two teams' form says. pinnacle: (scope, line) -> over and under on corners.
    fresh: the goals that ours was worked out from. 218 gets the same where the two are weighed together, since the one with older odds looks worse than it is (413)."""
    out: dict = {}
    if ours.get("totalShots"):
        ladders = {(scope, r["line"]): r for scope in team_shots_model.PARTS for r in books.get("bet365", {}).get(("totalShots", WHOLE, scope)) or []}
        for scope, said in (team_shots_model.expected(ladders, ours["totalShots"]) or {}).items():
            out["totalShots", WHOLE, scope] = dict(model=team_shots_model.VERSION, mean=said["both"], spread=team_shots_model.SPREAD[scope], least=LEAST)
    if average and (fresh or goals):
        ladders = {(scope, r["line"]): r for scope in team_target_model.PARTS if in_order(rows := books.get("bet365", {}).get(("shotsOnGoal", WHOLE, scope)) or []) for r in rows}
        number = team_target_model.ours(am.expected_counts(average["match"]["shotsOnGoal"], fresh or goals, hours), ours.get("shotsOnGoal"))
        for scope, said in (team_target_model.expected(ladders, number) or {}).items():
            out["shotsOnGoal", WHOLE, scope] = dict(model=team_target_model.VERSION, mean=said["both"], spread=team_target_model.SPREAD[scope], least=LEAST)
    corners = team_corners_model.expected(pinnacle, ours.get("cornerKicks")) if "cornerKicks" in ours else None
    for scope, said in (corners or {}).items():
        out["cornerKicks", WHOLE, scope] = dict(model=team_corners_model.VERSION, mean=said["both"], spread=team_corners_model.SPREAD[scope], least=LEAST)
    for stat in STATS if average else ():
        for scope in ("all", "home", "away"):
            if (stat, WHOLE, scope) not in out and (found := _average(stat, scope, books, average["match"], average["stats"][stat], goals or average["match"].get("goals"), hours, stage)):
                out[stat, WHOLE, scope] = found
    whole = {stat: {scope: out[stat, WHOLE, scope]["mean"] for scope in ("all", "home", "away") if (stat, WHOLE, scope) in out} for stat in STATS}
    for stat in shot_halves_model.PARTS:
        for (half, scope), (mean, spread) in shot_halves_model.split(stat, whole[stat]).items():
            out[stat, half, scope] = dict(model=shot_halves_model.VERSION, mean=mean, spread=spread, least=None)
    if len(whole["cornerKicks"]) == 3:
        said = corners or {scope: dict(both=mean, pinnacle=mean) for scope, mean in whole["cornerKicks"].items()}
        for (half, scope), mean in corner_halves_model.split(said, corner_halves_model.first_half(pinnacle) if corners else None).items():
            if mean > 0:
                out["cornerKicks", HALF[half], scope] = dict(model=corner_halves_model.VERSION, mean=mean, spread=corner_halves_model.SPREAD[scope], least=LEAST if corners else None)
    return out
