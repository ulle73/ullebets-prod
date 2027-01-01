"""Dagens spel: one list for every match, picked from the models that have passed a test on bet365's old odds. Standard library only. It counts nothing itself.

Written on 1 January 2027 before the first bet, and not changed for what the bets give. Research test 414 says what the same rule gave on the old matches.
  why      the tab suggests some 200 bets in 50 matches, and every model keeps its own result. One list is something to play from, and has one answer to whether the whole of it wins
  models   Skott med lagform (410), Skott på mål med lagform (413), Hörnor med lagform (397) and Hörnor per halvlek (408). Not 218 alone: at bet365 it is not proven
  bets     odds 1.5 to 4 and worth at least 2 percent more than they cost, as the models themselves demand
  leagues  every league for the first three and the halves of corners in the ordinary ones. In the eleven leagues followed for corners only, Hörnor med lagform alone, since the halves
           have not been tried against odds there. They were added on 1 January 2027, before the first bet was graded. Test 415: the same rule gave +5.3 percent +- 3.5 on 1,130 old
           bets there, and +3.1 +- 4.4 on the same kind of bets in the ordinary leagues. All eleven or none, never those that did best
  one      one bet on each statistic in a match, since bets on the same one win and lose together. So at most three a match
  line     the one with odds nearest 2, not the one worth most. The worth grows with the odds and with the model's own errors, so the other way most of the list was long odds
  book     bet365. Unibet only when bet365's newest odds hold nothing worth taking on that statistic
  when     the first time there is one, from three days to one hour before kickoff, and then it stands. The price, and the odds our number comes from, were all read within the last hour
  stake    one unit
  judged   on the first 100 and the first 300 graded bets and never in between, as leaderboard_rules.verdict does with the match as the unit. It is one list read twice, so its
           limit is 1.96 standard errors and not the one for many models. Worth is by the last odds of the same bookmaker without its fee. 300 bets at odds 2 leave an error of
           6 percentage points on the profit, so a yes there still means promising and not proven
Not on Topplistan: every bet here comes from a model that already has a row there.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from statistics import NormalDist

from ullebets_v2.ev_model import corner_halves_model, team_corners_model, team_shots_model, team_target_model
from ullebets_v2.ev_model.backtest_models import LEAST, ODDS
from ullebets_v2.ev_model.leaderboard_rules import LOOKS

VERSION = "daily_list_v1"
MODELS = (team_shots_model.VERSION, team_target_model.VERSION, team_corners_model.VERSION, corner_halves_model.VERSION)
CORNER_LEAGUE_MODELS = (team_corners_model.VERSION,)  # in the leagues of support/corner_leagues.py
BOOKS = ("bet365", "unibet")  # in this order
NEAR = 2.
FRESH = timedelta(hours=1)
EARLIEST, LATEST = timedelta(hours=72), timedelta(hours=1)
FIRST, LAST = datetime(2027, 1, 1, tzinfo=UTC), datetime(2027, 7, 1, tzinfo=UTC)
LIMIT = NormalDist().inv_cdf(1 - .05 / len(LOOKS))


def worth_taking(bets: list[dict]) -> list[dict]:
    """The one to play first. Each has odds and ev."""
    return sorted((b for b in bets if ODDS[0] <= b["odds"] <= ODDS[1] and b["ev"] >= LEAST), key=lambda b: (abs(b["odds"] - NEAR), -b["ev"], b["half"] or "", b["scope"], b["line"], b["side"]))


def pick(offered: dict[str, list[dict]]) -> list[dict]:
    """What can be taken on one statistic in one match, the chosen bet first. offered: bookmaker -> every side of every line it sells, where fresh says if all the odds behind it are new.

    Old odds at bet365 that are worth taking keep Unibet out: bet365 comes first, and is read again before kickoff."""
    for book in BOOKS:
        found = worth_taking(offered.get(book) or [])
        if found:
            return [b for b in found if b["fresh"]]
    return []
