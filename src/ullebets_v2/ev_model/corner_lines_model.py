"""Paper bets on every ordinary corner line bet365 sells, with Pinnacle as the judge. Standard library only. No forecast of our own is used.

Written on 30 December 2026 before the first decision. The rule is part A of research test 390 from the same day: on bet365's real old lines in 1,267 matches
Pinnacle knew more about corners than bet365 (1.17 +- 0.37 of what they differ by came true), and 630 bets gave +4.6 percent +- 4.6. The first is shown, a profit
is not: the error is as large as the profit. pinnacle_model.py has much the same rule but sees one line for the match and one per team, and in 390 most of the
bets were on another line. It is left as it is, and a match can have a bet in both. The rule is not changed for what the bets give.
  markets  Corners in the match under all of bet365's names, and corners for one team. In a market that also sells Exactly, over 9 is the line 9.5 and under 9 the
           line 8.5. Compared with OddsPapi's names for the same prices: the same odds in nine of ten, as often as for the plain lines
           bet365 answers with one line per team. 390 had more of them, and without those 535 of its 630 bets are left, at +4.3 percent +- 5.0
           Not the Asian lines, which asian_corners_model.py has
  when, worth, bets, judged   as in goals_model.py, with Pinnacle's corner odds
"""
from __future__ import annotations

from ullebets_v2.ev_model import goals_model as gm

VERSION, STAT, NEEDED = "corner_lines_v1", "cornerKicks", gm.NEEDED
EXACTLY = ("corners", "alternative_corners")  # sold as over, exactly and under a whole number


def _bet365(name: str, price: dict) -> tuple[str, float, str] | None:
    header = price.get("header")
    if name == "team_corners" and header in gm.TEAM:
        side, line = str(price["handicap"]).split(" ", 1)
        found = gm.TEAM[header], gm.number(line), side.lower()
    elif header not in ("Over", "Under") or name not in ("corners_2_way", *EXACTLY):
        return None
    else:
        line = gm.number(price["name"])
        if name in EXACTLY and line % 1:  # not a whole number, so it is not what we think it is
            return None
        found = "all", line + (.5 if header == "Over" else -.5) * (name in EXACTLY), header.lower()
    return found if found[1] % 1 == .5 else None


def bet365_prices(payload: dict) -> list[dict]:
    return gm.prices_in(payload, _bet365)


def pinnacle_prices(event: dict) -> dict:
    """(scope, line) -> side -> odds, from the event that holds the corners of the match."""
    whole = (event.get("periods") or {}).get("num_0") or {}
    if whole.get("period_status") not in (None, 1):
        return {}
    return gm.ladder([("all", float(t["points"]), side, t.get(side)) for t in (whole.get("totals") or {}).values() for side in gm.SIDES["all"]] + gm.team_totals(whole))
