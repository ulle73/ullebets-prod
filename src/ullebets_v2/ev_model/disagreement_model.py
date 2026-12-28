"""Paper bets where one bookmaker pays more than the other one thinks the bet is worth. Standard library only. No forecast of our own decides anything.

Written on 28 December 2026 before the first decision. The odds of two coming matches had been looked at, no result had. Nothing here is proven.
  when     the first reading of bet365 the day before, with Unibet read at most 30 minutes from it, and both at most 30 minutes old. Once per match and statistic
  worth    the other bookmaker's odds on the same line, half its margin taken from each side. It must sell both sides: Unibet sells no under on
           shots, so there only Unibet's odds can be measured, against bet365. On corners it goes both ways
  bets     odds 1.5 to 4 and worth at least 2 percent more than they cost. At most one per match and statistic, the one worth most
  votes    stored beside the bet, never deciding it. 218: its forecast lies on the bet's side of the count of the bookmaker we bet at.
           Pinnacle, corners only: the bet is worth more than it costs at its odds on the same line. Missing when they have no opinion
  judged   beats the last odds of the same bookmaker, and profit. Read at 300 bets, not before. The groups with and without a vote are read then too
"""
from __future__ import annotations

from datetime import timedelta

from ullebets_v2.ev_model.average_model import ODDS
from ullebets_v2.ev_model.other_books_model import fair_over
from ullebets_v2.odds.book_comparison import BOOKS, SIDES

VERSION = "disagreement_v1"
APART = timedelta(minutes=30)
WORTH = .02
NEEDED = 300


def worth(line: dict, side: str, book: str, other: str) -> dict | None:
    """The bet at book, measured with the other one's odds on both sides of the line."""
    odds, theirs = line[side][book], {s: line[s][other] for s in SIDES}
    if not odds or not all(theirs.values()) or line["line"] % 1 != .5:
        return None
    chance = fair_over(theirs) if side == "over" else 1 - fair_over(theirs)
    return dict(scope=line["scope"], side=side, line=line["line"], book=book, against=other, odds=odds, other_odds=theirs[side],
                probability=chance, fair_odds=1 / chance, ev=chance * odds - 1)


def options(lines: list[dict]) -> list[dict]:
    """Every bet worth taking, the best one first."""
    found = [o for line in lines for side in SIDES for book, other in (BOOKS, BOOKS[::-1]) if (o := worth(line, side, book, other))]
    return sorted((o for o in found if ODDS[0] <= o["odds"] <= ODDS[1] and o["ev"] >= WORTH), key=lambda o: (-o["ev"], o["scope"], o["line"], o["side"], o["book"]))


def vote_218(bet: dict, tip: dict | None) -> bool | None:
    """tip: 218's own decision on the same capture of Unibet."""
    count = ((tip or {}).get("markets") or {}).get(bet["scope"], {}).get(bet["book"])
    forecast = next((q["mean"] for q in ((tip or {}).get("base") or {}).get("quotes") or [] if q["scope"] == bet["scope"]), None)
    return None if not count or not forecast else (forecast > count) == (bet["side"] == "over")


def vote_pinnacle(bet: dict, ladder: list[dict]) -> bool | None:
    for row in ladder:
        if (row["scope"], row["line"]) == (bet["scope"], bet["line"]) and row.get("over") and row.get("under"):
            chance = fair_over(row) if bet["side"] == "over" else 1 - fair_over(row)
            return chance * bet["odds"] > 1
    return None
