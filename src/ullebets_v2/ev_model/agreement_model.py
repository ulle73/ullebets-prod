"""Paper bets where our forecast and the comparison of bookmakers take the same bet, each in its own way. Standard library only. Neither is touched.

Written on 29 December 2026 before the first pair was looked for and before any result of one was seen. Nothing here is proven.
  ours     218 and those built on it: at bet365, at the best price, with line-ups, with weather and coach. They read the goal odds and how the teams play
  books    Unibet against bet365, and both against Pinnacle. No forecast of ours decides anything there
           The older count model is in neither: it knows about the same as 218, so the two agree without that meaning much. Nor is Lås om oddset rör sig, which waits for the odds to move
  agree    the same match, statistic, side, and home, away or whole match. The line and the bookmaker may differ
  bet      the one that came last, at its own bookmaker, line and odds, since that is when both were known. Read at the same time: the one of the bookmakers
           At most one per match and statistic, the first. None once either of them has bet on the other side of the same thing
  judged   on Topplistan as the others. Nothing is stored: a decision is never changed, so the same bets come out every time. Bets placed_late never count
"""
from __future__ import annotations

from collections import defaultdict

VERSION = "agreement_v1"
OURS, BOOKS = "ours", "books"


def agreed(tips: list[tuple[str, dict]]) -> list[tuple[dict, dict]]:
    """tips: (OURS or BOOKS, decision with a bet). Returns the bet to take and the earlier one it agrees with."""
    groups, out = defaultdict(list), []
    for kind, tip in tips:
        if not tip.get("placed_late"):
            groups[tip["match_key"], tip["stat_key"]].append((tip["observed_at"], kind == BOOKS, tip["_id"], kind, tip))
    for rows in groups.values():
        first: dict = {}
        for *_, kind, tip in sorted(rows, key=lambda r: r[:3]):
            scope, side = tip["bet"]["scope"], tip["bet"]["side"]
            other = first.get((OURS if kind == BOOKS else BOOKS, scope, side))
            against = any((k, scope, "under" if side == "over" else "over") in first for k in (OURS, BOOKS))
            if other and not against:
                out.append((tip, other))
                break
            first.setdefault((kind, scope, side), tip)
    return out
