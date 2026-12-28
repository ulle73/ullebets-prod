"""One side early, the other side when the price has moved, so that the profit is safe whatever happens. Paper bets only. Standard library only.

Written on 28 December 2026 before the first bet. Test 375 on old matches, with bet365's old prices made up from Unibet's, says that this makes no
profit by itself: about 15 percent of the shots on goal and 4 to 10 percent of the corners could be locked, but all bets together were worth
-4 to -5 percent, the same as without locks. A lock swaps an uncertain bet for a certain one of the same worth, less a fee. It only pays if the
first bet was right. The owner wants it tried on real prices, and bet365's real movements are not known yet. Nothing here is proven.
  first    what 218 has already said about Unibet's or bet365's odds. The first stored decision worth betting on, once per match and statistic
  line     the one nearest an even chance for each team and the match, since bet365 sells only that one. Shots on goal and corners.
           Odds 1.5 to 4, worth more than it costs, the one worth most. Shots are left out: 2 percent of them could be locked
  lock     the first later reading of either bookmaker where the other side can be bought with a safe profit of at least LIMIT of all that is staked.
           Under on the same line or a higher one, over on the same or a lower one, so that at least one of the bets always wins. The second stake makes
           the result the same whichever wins. If both win, that is more. A safe profit over TOO_GOOD is taken for a wrong price
  no lock  the first bet stands. Nothing is ever sold at a loss
  judged   every bet, never the locked ones alone, since those are the ones that went well. Profit at 300 bets, beside the same bets without locks.
           Earlier and with less luck: worth, the profit of a locked bet and for the others what the bet is worth by the last odds without margin
A bet stored more than FRESH after its odds is marked placed_late. It is shown but not judged.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from ullebets_v2.ev_model import average_model as am
from ullebets_v2.ev_model.count_math import over

VERSION = "lock_v1"
STATS = ("shotsOnGoal", "cornerKicks")
LIMIT, TOO_GOOD = .01, .15
FRESH = timedelta(hours=3)
NEEDED = 300
OTHER = dict(over="under", under="over")


def spread_in(quote: dict) -> float:
    """The spread a stored quote was worked out with. It follows from its count and its chance."""
    return min((1 + i / 200 for i in range(301)), key=lambda s: abs(over(quote["line"], quote["blend_mean"], s) - quote["blend"]))


def nearest_even(quotes: list[dict]) -> list[dict]:
    """The line nearest an even chance by the bookmaker's own count, one for each team and the match."""
    found = []
    for scope in ("all", "away", "home"):
        rows = [q for q in quotes if q["scope"] == scope]
        if rows:
            spread = spread_in(min(rows, key=lambda q: abs(q["blend"] - .5)))
            line = min(rows, key=lambda q: (abs(over(q["line"], q["market_mean"], spread) - .5), q["line"]))
            found.append(dict(line, spread=spread))
    return found


def first_bet(quotes: list[dict], book: str) -> dict | None:
    """The side worth most among the lines that the other bookmaker is likely to sell."""
    found = []
    for q in nearest_even(quotes):
        for side, chance in (("over", q["blend"]), ("under", 1 - q["blend"])):
            price = q.get(side)
            if price and am.ODDS[0] <= price <= am.ODDS[1] and chance * price > 1:
                found.append(dict(scope=q["scope"], side=side, line=q["line"], book=book, odds=price, probability=chance, ev=chance * price - 1,
                                  expected=q["blend_mean"], market_expected=q["market_mean"], spread=q["spread"]))
    return min(found, key=lambda b: (-b["ev"], b["scope"], b["line"], b["side"]), default=None)


def covers(bet: dict, line: float) -> bool:
    """Whether the other side on this line leaves no count where both bets lose."""
    return line % 1 == .5 and (line >= bet["line"] if bet["side"] == "over" else line <= bet["line"])


def safe_share(odds: float, other: float) -> float:
    """The safe profit as a share of all that is staked, when the stakes make both outcomes equal."""
    return 1 / (1 / odds + 1 / other) - 1


def needed_odds(odds: float) -> float:
    """What the other side must pay for a lock."""
    return 1 / (1 / (1 + LIMIT) - 1 / odds)


def find_lock(bet: dict, placed: datetime, start: datetime, readings: list[dict]) -> dict | None:
    """readings: at, book and rows, (scope, line) -> over and under. The first reading that is good enough decides, never the best one afterwards."""
    side = OTHER[bet["side"]]
    for r in sorted(readings, key=lambda r: (r["at"], r["book"])):
        if not placed < r["at"] < start:
            continue
        found = [(safe_share(bet["odds"], price[side]), line, price[side]) for (scope, line), price in r["rows"].items()
                 if scope == bet["scope"] and price.get(side) and covers(bet, line)]
        found = [f for f in found if LIMIT <= f[0] <= TOO_GOOD]
        if found:
            share, line, odds = max(found, key=lambda f: (f[0], -abs(f[1] - bet["line"])))
            stake = bet["odds"] / odds
            return dict(book=r["book"], side=side, line=line, odds=odds, stake=stake, share=share, profit=bet["odds"] - 1 - stake, at=r["at"])
    return None


def won(side: str, line: float, actual: float) -> bool:
    return (actual > line) == (side == "over")


def profit(bet: dict, lock: dict | None, actual: float) -> float:
    """In units, with one unit on the first bet."""
    first = bet["odds"] - 1 if won(bet["side"], bet["line"], actual) else -1.
    if lock is None:
        return first
    return first + (lock["stake"] * (lock["odds"] - 1) if won(lock["side"], lock["line"], actual) else -lock["stake"])


def worth(bet: dict, start: datetime, readings: list[dict]) -> float | None:
    """What the first bet is worth by the last odds before kickoff, without the margin. Needs a bookmaker that sells both sides."""
    for r in sorted(readings, key=lambda r: (r["at"], r["book"]), reverse=True):
        rows = [dict(line=line, **price) for (scope, line), price in r["rows"].items() if scope == bet["scope"] and line % 1 == .5 and price.get("over") and price.get("under")]
        if r["at"] < start and rows:
            chance = over(bet["line"], am.fair_mean(rows, None, bet["spread"]), bet["spread"])
            return (chance if bet["side"] == "over" else 1 - chance) * bet["odds"] - 1
    return None
