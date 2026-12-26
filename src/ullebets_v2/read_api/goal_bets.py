"""Unibet's odds on goal bets for one match, in the order Unibet lists the teams. The page works out the chances (scripts/offline_v2/test_goal_bets.py)."""
from __future__ import annotations

import re
from typing import Any

LABELS = ["Full Time", "Both Teams To Score", "Double Chance", "3-Way Handicap", "Correct Score"]
THREE = ("OT_ONE", "OT_CROSS", "OT_TWO")


def goal_bets(offers: list[dict[str, Any]], event: dict[str, Any], fetched_at: Any) -> dict[str, Any] | None:
    """None without 1X2 and a line on total goals, which everything else is worked out from."""
    home, away = event.get("homeName"), event.get("awayName")
    totals = {"Total Goals": "totals", f"Total Goals by {home}": "homeGoals", f"Total Goals by {away}": "awayGoals"}
    found: dict[str, Any] = {"three": None, "both": None, "double": None, "totals": [], "homeGoals": [], "awayGoals": [], "handicap": [], "scores": []}
    for offer in offers:
        label = str((offer.get("criterion") or {}).get("englishLabel") or "")
        sides = [s for s in offer.get("outcomes") or [] if s.get("status") == "OPEN" and (s.get("odds") or 0) > 1000]
        odds = {s.get("type"): s["odds"] / 1000 for s in sides}
        line = (sides[0].get("line") or 0) / 1000 if sides else 0
        whole = lambda types: [odds[t] for t in types] if all(t in odds for t in types) else None  # noqa: B023, E731
        if label == "Full Time":
            found["three"] = whole(THREE) or found["three"]
        elif label == "Both Teams To Score":
            found["both"] = whole(("OT_YES", "OT_NO")) or found["both"]
        elif label == "Double Chance":
            found["double"] = whole(("OT_ONE_OR_CROSS", "OT_ONE_OR_TWO", "OT_CROSS_OR_TWO")) or found["double"]
        elif label == "3-Way Handicap" and (prices := whole(THREE)):
            found["handicap"].append([line, *prices])
        elif label == "Correct Score":
            scores = [(re.fullmatch(r"(\d+)-(\d+)", str(s.get("label") or "")), s["odds"] / 1000) for s in sides]
            found["scores"] = [[int(m[1]), int(m[2]), price] for m, price in scores if m]
        elif label in totals and line % 1 == 0.5 and (prices := whole(("OT_OVER", "OT_UNDER"))):
            found[totals[label]].append([line, *prices])
    if not home or not away or not found["three"] or not found["totals"]:
        return None
    for name in ("totals", "homeGoals", "awayGoals", "handicap"):
        found[name].sort()
    return {"home": home, "away": away, "fetchedAt": fetched_at.isoformat() if fetched_at else None, **found}
