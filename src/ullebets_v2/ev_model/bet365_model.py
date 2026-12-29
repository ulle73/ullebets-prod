"""218's forecast against bet365's own odds, over and under. Paper bets only. Standard library only. 218 itself is not touched.

Written on 28 December 2026 before the first decision and before any result had been looked at. Nothing here is proven.
  forecast  218's, with the goal odds of Pinnacle and Betfair as in other_books_model.py. Without them there is no decision
  price     bet365 sells both sides, so its margin is read off the odds, half from each side
  weight    how much of our gap to the price is kept is 218's, learned at Unibet, until bet365 has matches enough of its own
  level     none. 218's correction for Unibet's level belongs to Unibet, so bet365 is taken to be right on average
  spread    the same when the price is read and when the chance is worked out. With no gap our chance is bet365's own, and neither side is favoured
  bets      at most one per match and statistic: the side and line worth most, odds 1.5 to 4, worth more than it costs.
            Shots and shots on goal. Corners are stored without a bet, as in 218
  label     safe_ev as in 218, what the bet is worth if we are three quarters right. Added after the first 24 bets, before any result. Decides nothing
How it is judged is written in scripts/forward_v2/report_other_books.py.
"""
from __future__ import annotations

from math import exp, log

from ullebets_v2.ev_model import average_model as am
from ullebets_v2.ev_model.count_bet_rules import weights
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.ev_model.other_books_model import two_sided

VERSION = "average_218_bet365"
BOOK = "bet365"


def spread_of(learned: dict, scope: str) -> float:
    return learned["total_spread" if scope == "all" else "team_spread"]


def market_mean(rows: list[dict], learned: dict, scope: str) -> float | None:
    """The count bet365's odds point at. rows: one scope of its ladder."""
    return am.fair_mean([r for r in two_sided(rows) if r["line"] % 1 == .5], None, spread_of(learned, scope))


def on_our_line(bet: dict, rows: list[dict], learned: dict) -> dict | None:
    """What bet365's odds on another line say about the bet's own line. rows: the last reading of the statistic. For the grading only.

    bet365 sells one line per team and moves it. Written on 29 December 2026, when no bet at bet365 had been graded.
    line    the line it sold at the end, the one nearest the bet's
    chance  that the bet wins, by the count those odds point at, without the margin
    odds    roughly what bet365 would have paid for the bet, with its margin put back. Worked out, never offered"""
    sold = [r for r in two_sided(rows) if r["scope"] == bet["scope"] and r["line"] % 1 == .5]
    mean = market_mean(sold, learned, bet["scope"])
    if mean is None:
        return None
    near = min(sold, key=lambda r: (abs(r["line"] - bet["line"]), r["line"]))
    above = over(bet["line"], mean, spread_of(learned, bet["scope"]))
    chance = above if bet["side"] == "over" else 1 - above
    return dict(line=float(near["line"]), chance=round(chance, 4), odds=round(1 / (chance + (1 / near["over"] + 1 / near["under"] - 1) / 2), 3))


def options(quotes: list[dict]) -> list[dict]:
    out = []
    for q in quotes:
        for side, chance in (("over", q["blend"]), ("under", 1 - q["blend"])):
            if am.ODDS[0] <= q[side] <= am.ODDS[1] and chance * q[side] > 1:
                out.append(dict(scope=q["scope"], side=side, line=q["line"], odds=q[side], probability=chance, ev=chance * q[side] - 1,
                                expected=q["blend_mean"], market_expected=q["market_mean"]))
    return out


def decide(stat: str, rows: list[dict], match: dict, learned: dict, goals: tuple[float, float], hours: float, stage: str) -> dict:
    """Quotes and bet. match: the stored relations of the match. goals: expected goals of both teams."""
    weight, forecast, quotes = learned["stages"][weights(stage)]["weight"], am.expected_counts(match[stat], goals, hours), []
    for scope in ("all", "away", "home"):
        ladder = [r for r in rows if r["scope"] == scope]
        market = market_mean(ladder, learned, scope)
        if market is None:
            continue
        gap = log(forecast[scope] / market)
        mean = market * exp(.5 * gap) * (1 + min(1., max(-.5, weight * gap)))
        quotes += [dict(scope=scope, line=float(r["line"]), over=float(r["over"]), under=float(r["under"]), market_mean=market, mean=forecast[scope],
                        blend_mean=mean, blend=over(r["line"], mean, spread_of(learned, scope)))
                   for r in sorted(two_sided(ladder), key=lambda r: r["line"]) if r["line"] % 1 == .5]
    found = options(quotes) if stat in am.BET_STATS else []
    bet = min(found, key=lambda o: (-o["ev"], o["scope"], o["line"], o["side"])) if found else None
    if bet:
        bet["safe_ev"] = am.safe_ev(bet, spread_of(learned, bet["scope"]))
    return dict(quotes=quotes, bet=bet)
