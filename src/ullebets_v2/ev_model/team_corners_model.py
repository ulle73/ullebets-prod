"""Paper bets on corners at bet365, where our own number for the two teams is weighed together with Pinnacle's. Standard library only.

Written on 31 December 2026 before the first decision. The numbers were frozen the same day by research tests 397 and 400, and are not changed for what the bets give.
  why      397: beside both of Pinnacle's ways of saying how many corners a team gets, our model of the teams (team_form.py) had the weight .73 +- .14 on 2,772 matches,
           and the two together guessed better than Pinnacle alone (z -2.8). 3,764 bets at bet365 gave +6.9 percent +- 2.8, against +3.1 +- 2.9 for the rule of
           corner_lines_model.py. All of it on old matches, and the weight was lower in November and December (.36 +- .22). No profit is shown on new ones
  pinnacle a team's corners twice: from its own line, and from the match's lines and the corner handicap. The mean of their logs. Without its own line, the ladders alone
  ours     team_form.py with Pinnacle's own goal odds at that moment
  both     pinnacle * exp(level of the side + SLOPE * (log pinnacle - 1.5) + OWN * (log ours - log pinnacle)). The match gets what its teams do together.
           If one of the teams plays another match before this one, ours is left out and the weights for Pinnacle alone are used, as in the tests
  market   as fresh_corners_model.py: the match, the home team and the away team, whole match, lines that end in .5, from the same answers and without a call more
  bets     odds 1.5 to 4 and worth at least 2 percent more than they cost, one unit. One bet on each part: the first time there is one, the one worth most there
  judged   in research test 400, which plays the same rule through every new match afterwards at sixteen moments and decides whether the model holds. The page sees each
           match once or twice, since the calls are few, so its bets are fewer and not the same. Here: Topplistan at 100 and 300, and the profit at 300
399 found more bets with Unibet, Betsson and Coolbet as well. They are not here, since each bookmaker costs a call more for every reading.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from math import exp, log
from statistics import NormalDist

from ullebets_v2.ev_model import corner_lines_model, goals_model as gm
from ullebets_v2.ev_model.count_math import implied_mean, over
from ullebets_v2.ev_model.fresh_goals_model import EARLIEST, LATEST  # noqa: F401  the same window

VERSION, STAT, NEEDED = "corners_blend_v1", "cornerKicks", gm.NEEDED
PARTS = ("all", "home", "away")
SHARP = (*PARTS, "gap")  # what is read at Pinnacle
FIRST, LAST = datetime(2027, 1, 1, tzinfo=UTC), datetime(2027, 7, 1, tzinfo=UTC)  # kickoff. The matches before taught the weights, and next season the teams must be frozen anew
RESTED = timedelta(hours=27)  # after the midnight before a team's last match, its result is known
bet365_prices, pinnacle_prices = corner_lines_model.bet365_prices, corner_lines_model.pinnacle_prices  # for the last odds, as the other models

# From docs/research/resultat/397-last.json and 400-last.json
SIDE, SLOPE, OWN, CENTRE = {"home": -0.01530352726376469, "away": -0.003486579161849625}, 0.06803710130844044, 0.5964164404182303, 1.5
ALONE = dict(home=-0.008383565880049506, away=0.006119623420416343, slope=0.08633438882116218)
LINE_OVER_LADDERS = {"home": -0.005166787543918229, "away": -0.021192337069085077}
SPREAD = {"all": 1.1378551448988934, "home": 1.3744802338839088, "away": 1.3744802338839088}
LADDER, GAP = 1.2, 3.75  # the shape of Pinnacle's own ladders
SAID = (.15, .85)  # lines with chances outside say little


def _implied(line: float, chance: float) -> float:
    if line % 1:
        return implied_mean(line, chance, LADDER)
    low, high = .1, 40.  # the chance of more than the line, given that it is not hit exactly
    for _ in range(50):
        middle = (low + high) / 2
        up, down = over(line + .5, middle, LADDER), 1 - over(line - .5, middle, LADDER)
        low, high = (low, middle) if up / (up + down) > chance else (middle, high)
    return (low + high) / 2


def means(lines: dict) -> dict:
    """What Pinnacle expects: scope -> corners, and gap -> how many more the home team gets. lines: (scope, line) -> over and under, over in gap being the home side."""
    size, total = {}, {}
    for (scope, line), two in lines.items():
        if line % .5 or not two.get("over") or not two.get("under"):
            continue
        chance = .5 + (1 / two["over"] - 1 / two["under"]) / 2
        if not SAID[0] <= chance <= SAID[1]:
            continue
        w = chance * (1 - chance)
        mean = GAP * NormalDist().inv_cdf(chance) - line if scope == "gap" else _implied(line, chance)
        size[scope], total[scope] = size.get(scope, 0.) + w, total.get(scope, 0.) + w * mean
    return {scope: total[scope] / size[scope] for scope in size}


def expected(lines: dict, ours: tuple[float, float] | None) -> dict | None:
    """scope -> the mean number of corners by Pinnacle, by our own model and by both. ours: from team_form, or nothing when it may not be used."""
    m = means(lines)
    if "all" not in m or "gap" not in m or abs(m["gap"]) >= m["all"]:
        return None
    out = {}
    for n, side in enumerate(("home", "away")):
        ladders = log((m["all"] + (1, -1)[n] * m["gap"]) / 2)
        pin = (ladders + (log(m[side]) if side in m else ladders + LINE_OVER_LADDERS[side])) / 2
        both = pin + (SIDE[side] + SLOPE * (pin - CENTRE) + OWN * (log(ours[n]) - pin) if ours else ALONE[side] + ALONE["slope"] * (pin - CENTRE))
        out[side] = dict(pinnacle=exp(pin), ours=ours[n] if ours else None, both=exp(both))
    share = m["all"] / (out["home"]["pinnacle"] + out["away"]["pinnacle"])
    out["all"] = dict(pinnacle=m["all"], ours=sum(ours) if ours else None, both=share * (out["home"]["both"] + out["away"]["both"]))
    return out


def compared(ours: dict, sharp: dict, said: dict, ours_at, sharp_at) -> list[dict]:
    """Every side of every line at bet365, as a bet. ours and sharp: (scope, line) -> side -> dict(odds, changed). said: from expected."""
    out = []
    for (scope, line), two in sorted(ours.items()):
        if scope not in PARTS or line % 1 != .5 or len(two) != 2:
            continue
        above, same = over(line, said[scope]["both"], SPREAD[scope]), sharp.get((scope, line)) or {}
        for side, c in (("over", above), ("under", 1 - above)):
            if c > 0:
                theirs = same.get(side) or {}
                out.append(dict(scope=scope, side=side, line=line, book=gm.BOOK, against=gm.JUDGE, odds=two[side]["odds"], other_odds=theirs.get("odds"), probability=c, fair_odds=1 / c, ev=c * two[side]["odds"] - 1,
                                corners=said[scope], read_at={gm.BOOK: ours_at, gm.JUDGE: sharp_at}, changed_at={gm.BOOK: two[side]["changed"], gm.JUDGE: theirs.get("changed")}))
    return out


def busy(match: dict, others: list[dict], now: datetime) -> bool:
    """Whether one of the teams has a league match before this one that is not over and counted. others: the matches of the same league."""
    teams = {match["home"], match["away"]}
    return any(o["match_key"] != match["match_key"] and teams & {o["home"], o["away"]} and o["start"] < match["start"]
               and o["start"].replace(hour=0, minute=0, second=0, microsecond=0) + RESTED > now for o in others)
