"""Paper bets on corners at bet365 with Pinnacle as the judge, one on each part of the match. Both are read from OddsPapi within a minute. Standard library only.

Written on 30 December 2026 before the first decision. It has the rule of corner_lines_model.py, with more bets a match and another source:
  why      research test 394 took one bet on the match, one on the home team and one on the away team, instead of only the best of them, on the 2,579 old matches of
           390 and 391. The 598 extra bets gave +3.4 percent +- 4.5, and 0.90 +- 0.33 of what Pinnacle and bet365 differed by came true on them. All three together
           gave 78.8 units against 58.3, but only 1.45 against 1.35 per swing. No profit is shown. The extra bets went up and down between months more than chance
           explains (October -21 percent, December +23), and nobody knows why. The first half gave no answer, so it is not here
  source   corner_lines_model.py sees one line for each team, and there the extra bets of 394 gave -0.8 percent. OddsPapi has all lines. The answers are those
           odds/fresh_goals.py reads for the goals, so no call is made for the corners, and only the matches it reads are here
  market   corners in the match and corners for one team, whole match, lines that end in .5
  when     one hour to three days before kickoff, each time the match is read. 394 looked at up to 16 moments and so found more bets
  worth    odds * Pinnacle's chance - 1, Pinnacle's margin taken in equal shares from both sides
  bets     odds 1.5 to 4 and worth at least 2 percent more than they cost, one unit. One bet on each part: the first time there is one, the one worth most there.
           Bets on one match win and lose together, so the match is the unit of every error
  judged   by the profit at 300 bets, and in Topplistan at 100 and 300. Topplistan uses bet365's last odds from BetsAPI as for corner_lines_model.py. That source
           has one line a team, so many bets on a team have none. Pinnacle seldom moves its corner odds, so its last odds say little and decide nothing
corner_lines_model.py is left as it is. Many bets are the same in both, so two good results are not two proofs. The rule is not changed for what the bets give.
"""
from __future__ import annotations

from ullebets_v2.ev_model import corner_lines_model, goals_model as gm
from ullebets_v2.ev_model.fresh_goals_model import EARLIEST, LATEST, compared  # noqa: F401  the same window and the same comparison

VERSION, STAT, NEEDED = "fresh_corners_v1", "cornerKicks", gm.NEEDED
PARTS = ("all", "home", "away")
bet365_prices, pinnacle_prices = corner_lines_model.bet365_prices, corner_lines_model.pinnacle_prices  # the calls the other models use, for the last odds
