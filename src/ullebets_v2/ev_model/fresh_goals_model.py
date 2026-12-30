"""Paper bets on the goals of a match at bet365 with Pinnacle as the judge, both read from OddsPapi within a minute. Standard library only.

Written on 30 December 2026 before the first decision. It has the rule of goals_model.py on one market only, and another source:
  why      research test 393 played the rule on OddsPapi's history of 3,264 matches. Over and under on goals were worth 4.0 percent +- 0.5 by Pinnacle's last
           odds on 216 bets, and 3.7 +- 0.7 by Betfair's on 86. 1X2 was worth nothing and is not here. That only goals are left was decided after the test
           had been read, the value fell from 8 percent in August to 2 in December, and no profit is shown. goals_model.py reads bet365 from BetsAPI, whose goal odds
           grow old near kickoff without saying so: none of the bets it saw there stood at OddsPapi. It is left as it is, and a match can have a bet in both
  market   goals of both teams in the whole match, lines that end in .5
  when     one hour to three days before kickoff, each time the match is read, see odds/fresh_goals.py. 393 also asked the bet to have stood for 20 minutes. One reading
           cannot tell, so when each price last changed is stored with the bet instead
  worth    odds * Pinnacle's chance - 1, Pinnacle's margin taken in equal shares from both sides
  bets     odds 1.5 to 4 and worth at least 2 percent more than they cost, one unit. One bet a match: the first time there is one, the one worth most
  judged   first at FIRST_READ bets that have Pinnacle's last odds. Held: worth on average at least two errors more than nothing. Rejected: worth nothing or less.
           bet365 is not read once more near kickoff, since the calls are few, so its last odds are not known. Topplistan uses Pinnacle's for this model.
           Otherwise it is read again at 100 and 300. The profit is read at 300 and in Topplistan at 100 and 300
"""
from __future__ import annotations

from datetime import timedelta

from ullebets_v2.ev_model import goals_model as gm

VERSION, STAT, FIRST_READ = "fresh_goals_v1", "goals", 50
PARTS = ("all",)
EARLIEST, LATEST = timedelta(hours=72), timedelta(hours=1)  # before kickoff


def pinnacle_prices(event: dict) -> dict:
    """Pinnacle's event from the call the other models use. It says what the bet was worth at the end."""
    return gm.pinnacle_prices(event)


def compared(ours: dict, sharp: dict, ours_at, sharp_at) -> list[dict]:
    """Every side of every line that both have, as a bet. ours and sharp: (scope, line) -> side -> dict(odds, changed)."""
    out = []
    for scope, line in sorted(ours.keys() & sharp.keys()):
        same = ours[scope, line], sharp[scope, line]
        if line % 1 != .5 or len(same[0]) != 2:
            continue
        for side, c in (gm.chances(scope, {s: p["odds"] for s, p in same[1].items()}) or {}).items():
            mine, theirs = same[0][side], same[1][side]
            out.append(dict(scope=scope, side=side, line=line, book=gm.BOOK, against=gm.JUDGE, odds=mine["odds"], other_odds=theirs["odds"], probability=c, fair_odds=1 / c, ev=c * mine["odds"] - 1,
                            read_at={gm.BOOK: ours_at, gm.JUDGE: sharp_at}, changed_at={gm.BOOK: mine["changed"], gm.JUDGE: theirs["changed"]}))
    return out
