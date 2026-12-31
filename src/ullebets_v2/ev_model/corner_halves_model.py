"""Paper bets on corners in each half at bet365, from the number of corners of team_corners_model.py. Standard library only.

Written on 31 December 2026 before the first decision. The rule is the one of research test 408 and is not changed for what the bets give.
  why      408: on old matches from August to December 1,021 bets in 471 matches gave +7.8 percent +- 4.7 where +5.9 was promised. Where the model and bet365 differ, the model
           had .92 +- .26 of the truth. The away team's halves gave -3.3 +- 7.3 and October -10.5. bet365's own last odds valued the bets at -7.3. No profit is shown on new matches
  whole    the corners of the match and of each team in the whole match, as team_corners_model.py has them
  halves   a team's number times the part of its corners that comes before half time (SHARE). When Pinnacle sells the match's first half, that line sets the level there,
           moved as much as our number moves Pinnacle's for the whole match. What is left is the second half, and the teams share each half as their own numbers do
  spread   half the extra spread of the whole match
  market   the match, the home team and the away team in each half, lines that end in .5, from the same answers and without a call more
  bets     odds 1.5 to 4 and worth at least 2 percent more than they cost, one unit. One bet on each of the six: the first time there is one, the one worth most there
  not so   408 also asked that the bet was worth taking 20 minutes earlier. Here there is only one reading
  no last  the answers read near kickoff do not hold these lines, so a bet is never measured against last odds. In Alla modeller it can be dropped, but not called promising
  judged   by the three demands of 408 on new matches alone: at least 300 bets, the model has at least half of the truth where it and bet365 differ (from probability and
           their_chance, with the match as the unit) at 2 standard errors or more, and money above zero. No when that part is under .25, or the money more than one standard error below zero
  not two  927 of the 1,021 bets were on the same team and side as a bet of corners_blend_v1 on the whole match. Both going well is one piece of evidence, and one stake
"""
from __future__ import annotations

from ullebets_v2.ev_model import goals_model as gm, team_corners_model as whole_match
from ullebets_v2.ev_model.count_math import implied_mean, over
from ullebets_v2.ev_model.team_corners_model import EARLIEST, FIRST, LAST, LATEST, NEEDED, SAID, STAT, busy  # noqa: F401  the same matches, window and statistic

VERSION = "corner_halves_v1"
HALVES = ("first", "second")
PARTS = tuple(f"{half}_{scope}" for half in HALVES for scope in whole_match.PARTS)
SHARP = (*whole_match.SHARP, "first_all")  # what is read at Pinnacle

SHARE = {"home": 0.4697800172053582, "away": 0.46315466134234373}  # 7,450 matches before 1 August 2026
SPREAD = {scope: 1 + (spread - 1) / 2 for scope, spread in whole_match.SPREAD.items()}


def bet365_prices(payload: dict) -> list[dict]:
    """The answers that are read near kickoff do not hold the lines of this model."""
    return []


def pinnacle_prices(event: dict) -> dict:
    return {}


def first_half(lines: dict) -> float | None:
    """How many corners Pinnacle's lines for the first half of the match say."""
    size = total = 0.
    for (scope, line), two in lines.items():
        if scope != "first_all" or line % 1 != .5 or not two.get("over") or not two.get("under"):
            continue
        chance = .5 + (1 / two["over"] - 1 / two["under"]) / 2
        if SAID[0] <= chance <= SAID[1]:
            weight = chance * (1 - chance)
            size, total = size + weight, total + weight * implied_mean(line, chance, SPREAD["all"])
    return total / size if size else None


def split(whole: dict, sold: float | None) -> dict:
    """half and scope -> the mean number of corners there. whole: from team_corners_model.py. sold: from first_half."""
    home, away, both = (whole[scope]["both"] for scope in ("home", "away", "all"))
    before = dict(home=home * SHARE["home"], away=away * SHARE["away"])
    after = dict(home=home - before["home"], away=away - before["away"])
    first = sold * both / whole["all"]["pinnacle"] if sold else sum(before.values()) * both / (home + away)
    out = {}
    for half, teams, total in ((HALVES[0], before, first), (HALVES[1], after, both - first)):
        out |= {(half, "all"): total, **{(half, team): count * total / sum(teams.values()) for team, count in teams.items()}}
    return out


def expected(lines: dict, ours: tuple[float, float] | None) -> dict | None:
    """half and scope -> what Pinnacle, our own model and both say of the whole match, and how many corners that makes in the half. As in team_corners_model.py."""
    whole = whole_match.expected(lines, ours)
    if whole is None:
        return None
    means = split(whole, first_half(lines))
    return {part: {**whole[part[1]], "half": mean} for part, mean in means.items()} if min(means.values()) > 0 else None


def compared(ours: dict, sharp: dict, said: dict, ours_at, sharp_at) -> list[dict]:
    """Every side of every line at bet365, as a bet. ours and sharp: (part, line) -> side -> dict(odds, changed). said: from expected."""
    out = []
    for (part, line), two in sorted(ours.items()):
        if part not in PARTS or line % 1 != .5 or len(two) != 2:
            continue
        half, scope = part.split("_")
        above, theirs = over(line, said[half, scope]["half"], SPREAD[scope]), .5 + (1 / two["over"]["odds"] - 1 / two["under"]["odds"]) / 2
        same = sharp.get((part, line)) or {}
        for side, c, market in (("over", above, theirs), ("under", 1 - above, 1 - theirs)):
            if c > 0:
                other = same.get(side) or {}
                out.append(dict(half=half, scope=scope, side=side, line=line, book=gm.BOOK, against=gm.JUDGE, odds=two[side]["odds"], other_odds=other.get("odds"), probability=c, their_chance=market, fair_odds=1 / c,
                                ev=c * two[side]["odds"] - 1, corners=said[half, scope], read_at={gm.BOOK: ours_at, gm.JUDGE: sharp_at}, changed_at={gm.BOOK: two[side]["changed"], gm.JUDGE: other.get("changed")}))
    return out
