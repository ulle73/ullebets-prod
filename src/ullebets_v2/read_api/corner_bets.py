"""Unibet's odds on corner bets for one match, in the order Unibet lists the teams. The page works out the chances (scripts/offline_v2/test_corner_bets.py)."""
from __future__ import annotations

from typing import Any

from ullebets_v2.read_api.goal_bets import THREE, team_side

HANDICAP = "Corners 3-Way Handicap"
MOST = "Most Corners"
PARTS = {"": "whole", " - 1st Half": "first", " - 2nd Half": "second"}
# The bets with three outcomes. The lines over and under come with the other lines.
LABELS = [HANDICAP, *(f"{MOST}{ending}" for ending in PARTS)]


def corner_bets(offers: list[dict[str, Any]], event: dict[str, Any], fetched_at: Any) -> dict[str, Any] | None:
    """None without a line on the total and on each team, which everything else is worked out from."""
    home, away = (str(event.get(side) or "").strip() for side in ("homeName", "awayName"))
    if not home or not away:
        return None
    found: dict[str, Any] = {part: {"most": None, "totals": [], "home": [], "away": []} for part in PARTS.values()}
    handicap: list[list[float]] = []
    for offer in offers:
        label = str((offer.get("criterion") or {}).get("englishLabel") or "").replace(" By ", " by ")
        if not (label in LABELS or label.startswith("Total Corners")):
            continue
        sides = [s for s in offer.get("outcomes") or [] if s.get("status") == "OPEN" and (s.get("odds") or 0) > 1000]
        odds = {s.get("type"): s["odds"] / 1000 for s in sides}
        line = (sides[0].get("line") or 0) / 1000 if sides else 0
        three = [odds[t] for t in THREE] if all(t in odds for t in THREE) else None
        ending = next((e for e in PARTS if e and label.endswith(e)), "")
        base, part = label.removesuffix(ending), found[PARTS[ending]]
        if label == HANDICAP:
            if three:
                handicap.append([line, *three])
        elif base == MOST:
            part["most"] = three or part["most"]
        elif line % 1 == 0.5 and {"OT_OVER", "OT_UNDER"} <= odds.keys():
            team = base.removeprefix("Total Corners by ").strip()
            whose = "totals" if base == "Total Corners" else team_side(team, home, away) if team != base else None
            if whose:
                part[whose].append([line, odds["OT_OVER"], odds["OT_UNDER"]])
    if not all(found["whole"][name] for name in ("totals", "home", "away")):
        return None
    for part in found.values():
        for name in ("totals", "home", "away"):
            part[name].sort()
    return {"home": home, "away": away, "fetchedAt": fetched_at.isoformat() if fetched_at else None, "handicap": sorted(handicap), **found}
