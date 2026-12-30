"""Paper bets on bet365's Asian corners, with Pinnacle as the judge. Standard library only. No forecast of our own is used.

Written on 30 December 2026 before the first decision. The rule is the one of research test 387 from the same day, on stored odds: 19 of 57 matches gave a bet,
worth 4.9 percent more than they cost by Pinnacle's last odds, but on 18 bets where 20 were asked for. Too little data, and it pointed to yes. The owner wants to
follow it from now on. Nothing is proven: Pinnacle had not changed its corner odds for seven hours in the typical bet, so its last odds say little about its
first ones, and only the results can tell who is right. The rule is not changed for what the bets give.
  markets  Asian total for the match and for the first half, and Asian handicap. Not the ordinary corner lines, which cost more: pinnacle_model.py has those
  when, worth, bets, judged   as in goals_model.py, with Pinnacle's corner odds. 387 had no limit on how old bet365's odds may be, and here they may be at most an
           hour. Replayed on the same stored odds that leaves 14 bets in 50 matches, 28 percent, at the same odds and worth
"""
from __future__ import annotations

from ullebets_v2.ev_model import goals_model as gm

VERSION, STAT, NEEDED = "asian_corners_v1", "cornerKicks", gm.NEEDED
MARKETS = {"asian_total_corners": "all", "asian_corners": "all", "1st_half_asian_corners": "half", "asian_handicap_corners": "handicap"}


def _bet365(name: str, price: dict) -> tuple[str, float, str] | None:
    scope, header = MARKETS.get(name), price.get("header")
    if scope == "handicap" and header in gm.TEAM:
        return scope, gm.number(price["handicap"]) * (1 if header == "1" else -1) + 0., gm.TEAM[header]
    if scope in ("all", "half") and header in ("Over", "Under"):
        return scope, gm.number(price["name"]), header.lower()
    return None


def bet365_prices(payload: dict) -> list[dict]:
    return gm.prices_in(payload, _bet365)


def pinnacle_prices(event: dict) -> dict:
    """(scope, line) -> side -> odds, from the event that holds the corners of the match."""
    rows = []
    for number, scope in (("num_0", "all"), ("num_1", "half")):
        part = (event.get("periods") or {}).get(number) or {}
        if part.get("period_status") not in (None, 1):
            continue
        rows += [(scope, float(t["points"]), side, t.get(side)) for t in (part.get("totals") or {}).values() for side in gm.SIDES[scope]]
        if scope == "all":
            rows += [("handicap", float(t["hdp"]) + 0., side, t.get(side)) for t in (part.get("spreads") or {}).values() for side in gm.SIDES["handicap"]]
    return gm.ladder(rows)
