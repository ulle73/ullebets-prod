"""Paper bets on corners with Pinnacle as the judge. Standard library only. No forecast of our own decides anything.

Written on 28 December 2026 before the first decision. How often the odds differ had been counted on stored odds, no result had been looked at. Nothing is proven:
Pinnacle takes about 6 percent on corners, so it need not be as sharp there as on goals.
  when     every time Pinnacle and the bookmaker are read at most 60 minutes apart, both at most 60 minutes old, 36 hours to 1 hour before kickoff.
           The first bet stands: at most one per match and bookmaker, so a match can have one at Unibet and one at bet365.
           On stored odds the two had been read too far apart in 14 of 26 matches, so Unibet is read right after Pinnacle for every match 18 to 36 hours
           before kickoff that it has not been compared on yet
  worth    Pinnacle's odds on the same line, half its margin taken from each side
  bets     odds 1.5 to 4 and worth at least 2 percent more than they cost. The one worth most
  vote     whether 218 agrees is stored beside the bet, never deciding it
  judged   against the last odds of the same bookmaker at 100 bets, profit at 300 bets
"""
from __future__ import annotations

from datetime import timedelta

from ullebets_v2.ev_model.average_model import ODDS
from ullebets_v2.ev_model.disagreement_model import WORTH, worth
from ullebets_v2.odds.book_comparison import SIDES

VERSION = "pinnacle_v1"
JUDGE = "pinnacle"
STAT = "cornerKicks"
APART = timedelta(minutes=60)
AHEAD = timedelta(hours=1), timedelta(hours=36)
DAY_BEFORE = timedelta(hours=18)
NEEDED = 300


def lines(book: str, rows: dict, ladder: list[dict]) -> list[dict]:
    """The lines both have. rows: (scope, line) -> over and under at the bookmaker. ladder: Pinnacle's."""
    return [dict(scope=q["scope"], line=float(q["line"]), **{side: {book: rows[q["scope"], float(q["line"])].get(side), JUDGE: q.get(side)} for side in SIDES})
            for q in sorted(ladder, key=lambda q: (q["scope"], q["line"])) if (q["scope"], float(q["line"])) in rows]


def options(book: str, found: list[dict]) -> list[dict]:
    """Every bet worth taking, the best one first."""
    bets = [o for line in found for side in SIDES if (o := worth(line, side, book, JUDGE))]
    return sorted((o for o in bets if ODDS[0] <= o["odds"] <= ODDS[1] and o["ev"] >= WORTH), key=lambda o: (-o["ev"], o["scope"], o["line"], o["side"]))
