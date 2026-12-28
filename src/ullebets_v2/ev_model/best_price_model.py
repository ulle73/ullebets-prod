"""218 at whichever of Unibet and bet365 pays most for the bet. Paper bets only. Standard library only. 218 itself is not touched.

Written on 28 December 2026 before the first decision. The odds of six coming matches had been compared, no result had. Nothing here is proven.
  when     the first reading of bet365 the day before, with Unibet read at most 30 minutes from it, and both at most 30 minutes old. Once per match and statistic
  chance   one for both bookmakers, or the choice would lie between two opinions and not two prices: the average (log scale) of the count 218 lands on at
           Unibet and the one it lands on at bet365, with the same goal odds. Both must have the team or the match, and point at counts at most .25 apart
  goals    Pinnacle's and Betfair's as in other_books_model.py, otherwise Unibet's
  price    the highest odds on the same line and side. A line or side only one of them sells can be taken there. The same odds: bet365
  bets     at most one per match and statistic, the one worth most, odds 1.5 to 4, worth more than it costs. Shots and shots on goal only
  judged   profit at 300 bets, not before. Beside it, on the bets both sold: what the same bets gave at the other one's odds. That difference is what the best price is worth.
           Bets marked placed_late were added afterwards on stored odds, by the owner's order. They are shown but never judged
"""
from __future__ import annotations

from datetime import timedelta
from math import exp, log

from ullebets_v2.ev_model import average_model as am, bet365_model
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.ev_model.other_books_model import APART as COUNTS_APART
from ullebets_v2.odds.book_comparison import BOOKS, SIDES

VERSION = "best_price_v1"
APART = timedelta(minutes=30)
NEEDED = 300


def _middle(a: float, b: float) -> float:
    return exp((log(a) + log(b)) / 2)


def highest(prices: dict) -> str | None:
    """The bookmaker that pays most. bet365 when both pay the same."""
    return max((b for b in BOOKS if prices[b]), key=lambda b: (prices[b], b == "bet365"), default=None)


def options(quotes: list[dict]) -> list[dict]:
    """The best price on every line and side worth taking, the best bet first."""
    out = []
    for q in quotes:
        for side in SIDES:
            book, chance = highest(q[side]), q["chance"] if side == "over" else 1 - q["chance"]
            if book and am.ODDS[0] <= q[side][book] <= am.ODDS[1] and chance * q[side][book] > 1:
                out.append(dict(scope=q["scope"], side=side, line=q["line"], book=book, odds=q[side][book], other_odds=q[side][BOOKS[book == "unibet"]],
                                probability=chance, ev=chance * q[side][book] - 1, expected=q["blend_mean"], market_expected=q["market_mean"]))
    return sorted(out, key=lambda o: (-o["ev"], o["scope"], o["line"], o["side"]))


def decide(stat: str, ladders: dict, match: dict, learned: dict, goals: tuple[float, float], hours: float, stage: str) -> dict:
    """Quotes and bet. ladders: bookmaker -> rows with scope, line, over and under."""
    said = dict(unibet=am.decide(stat, ladders["unibet"], match, learned, goals, hours, stage)["quotes"],
                bet365=bet365_model.decide(stat, ladders["bet365"], match, learned, goals, hours, stage)["quotes"])
    prices = {b: {(q["scope"], q["line"]): q for q in said[b]} for b in BOOKS}
    means = {b: {q["scope"]: q for q in said[b]} for b in BOOKS}
    quotes = []
    for scope, line in sorted({*prices["unibet"], *prices["bet365"]}):
        if any(scope not in means[b] for b in BOOKS) or abs(log(means["unibet"][scope]["market_mean"] / means["bet365"][scope]["market_mean"])) > COUNTS_APART:
            continue
        mean, market = (_middle(*(means[b][scope][name] for b in BOOKS)) for name in ("blend_mean", "market_mean"))
        quotes.append(dict(scope=scope, line=line, **{side: {b: (prices[b].get((scope, line)) or {}).get(side) for b in BOOKS} for side in SIDES},
                           mean=means["bet365"][scope]["mean"], market_mean=market, blend_mean=mean, chance=over(line, mean, bet365_model.spread_of(learned, scope))))
    found = options(quotes)
    bet = found[0] if found else None
    if bet:
        bet["safe_ev"] = am.safe_ev(bet, bet365_model.spread_of(learned, bet["scope"]))
    return dict(quotes=quotes, bet=bet)
