"""Paper bets on shots on target at bet365, where our own number for the two teams is weighed together with bet365's own. Standard library only.

Written on 1 January 2027 before the first decision. The rule is the one locked the same day by research test 413 and is not changed for what the bets give.
  why      413: in 946 ordinary matches at Unibet our number had the weight .77 +- .19 beside the price, and a number borrowed from another match .03. At bet365 the price moved
           21 percent +- 5 of the way to us before kickoff, on lines that were there both times in 75 matches. bet365 sells no old odds on shots on target, and with the result
           known in 33 matches nothing can be said about money there. No profit is shown at bet365
  ours     the average, in logs, of 218 (average_model.py) and how the teams have played (team_form.py), both with Pinnacle's goal odds at that moment. It was better than 218 alone
           by little (-6 +- 5 per 10,000 in log loss). 218 alone in the leagues that the form does not know
  bet365   the mean of every line that ends in .5, as in team_shots_model.py. Its own rule for a ladder that does not fit the two teams is used here too
  both     halfway between the two, in logs. 218's own bets at bet365 (bet365_model.py) keep about 95 percent of its number, so they lose faith too slowly when the odds move
  market   the match, the home team and the away team, whole match, every league where 218 has a number, from the answers the Backtest tab is made of (odds/target_bets.py)
  bets     odds 1.5 to 4 and worth at least 2 percent more than they cost, one unit. One bet on each part: the first time there is one, the one worth most there
  last     as for shots: from the line bet365 has near kickoff when ours is gone
  judged   after 100 played matches, not by the bets: our number has at least the weight .25 at 2.5 standard errors, and bet365 moves at least 5 percent of the way to us
           at 2.5 standard errors, counted on lines that were there both times. Money decides nothing under 1,000 bets. Here: Topplistan at 100 and 300, and the profit is shown
"""
from __future__ import annotations

from math import sqrt

from ullebets_v2.ev_model import team_shots_model as shots
from ullebets_v2.ev_model.team_shots_model import APART, EARLIEST, FIRST, LAST, LATEST, NEEDED, OWN, PARTS, SAID  # noqa: F401  the same numbers and window

VERSION, STAT = "targets_blend_v1", "shotsOnGoal"

# From docs/research/resultat/413-last.json
SPREAD = {"all": 1.0755528839819684, "home": 1.104324030593778, "away": 1.104324030593778}


def bet365_prices(payload: dict) -> list[dict]:
    """bet365's shots on target in the answers that are read near kickoff."""
    return shots.bet365_prices(payload, ("team_shots_on_target", "match_shots_on_target"))


def pinnacle_prices(event: dict) -> dict:
    return {}


def ours(average: dict | None, form: tuple[float, float] | None) -> tuple[float, float] | None:
    """Our own number for both teams. average: 218's count for home and away. form: what the form says, or nothing in a league it does not know."""
    if not average:
        return None
    return tuple(average[side] if form is None else sqrt(average[side] * count) for side, count in zip(("home", "away"), form or (None, None)))


def expected(lines: dict, number: tuple[float, float] | None) -> dict | None:
    """scope -> the mean number of shots on target by bet365's own lines, by our own number and by both. lines: (scope, line) -> over and under."""
    return shots.expected(lines, number, SPREAD)


def compared(lines: dict, said: dict, at) -> list[dict]:
    """Every side of every line at bet365, as a bet. lines: (scope, line) -> side -> odds."""
    return shots.compared({key: {side: dict(odds=odds, changed=None) for side, odds in two.items() if odds} for key, two in lines.items()}, {}, said, at, None, SPREAD)


def closing(bet: dict, prices: dict) -> dict:
    return shots.closing(bet, prices, SPREAD)
