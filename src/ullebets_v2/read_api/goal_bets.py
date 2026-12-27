"""Unibet's odds on goal bets for one match, in the order Unibet lists the teams. The page works out the chances (scripts/offline_v2/test_goal_bets.py, test_half_goal_bets.py)."""
from __future__ import annotations

import re
from typing import Any

LABELS = ["Full Time", "Both Teams To Score", "Double Chance", "3-Way Handicap", "Correct Score", "To Score", *(f"{bet} (Settled using Opta data)" for bet in ("To give an assist", "To score or give an assist"))]
PLAYERS = dict(zip(LABELS[-3:], ("scorers", "assists", "involved")))
THREE = ("OT_ONE", "OT_CROSS", "OT_TWO")
YES_NO = ("OT_YES", "OT_NO")
# Bets on one half: label -> (name in the answer, the sides in order). The score at the break failed its test and is left out.
HALVES = {
    "Half Time": ("firstResult", THREE), "2nd Half": ("secondResult", THREE), "First Goal (Draw: No Goals)": ("firstGoal", THREE),
    "Half Time/Full Time": ("breakAndEnd", tuple(f"{at_break}_{end.removeprefix('OT_')}" for at_break in THREE for end in THREE)),
    "Goal in Both Halves": ("bothHalves", YES_NO), "Both Teams To Score - 1st Half": ("firstBoth", YES_NO), "Both Teams To Score - 2nd Half": ("secondBoth", YES_NO),
}
ONE_HALF = " to Win At Least One Half"
LABELS += HALVES


def _whose(label: str, home: str, away: str) -> str | None:
    """Which list the line belongs to. A bet can name the team in full, "Leeds United", when the match says "Leeds"."""
    for ending, half in ((" - 1st Half", "first"), (" - 2nd Half", "second")):
        if label.endswith(ending):
            name = _whose(label.removesuffix(ending), home, away)
            return name and f"{half}{name[0].upper()}{name[1:]}"
    if label == "Total Goals":
        return "totals"
    team = label.removeprefix("Total Goals by ").strip()
    if team == label or " - " in team:
        return None
    side = team_side(team, home, away)
    return side and f"{side}Goals"


def team_side(team: str, home: str, away: str) -> str | None:
    """"home" or "away"."""
    for same in (str.__eq__, str.startswith):
        fits = [name for name, side in (("home", home), ("away", away)) if same(team, side)]
        if len(fits) == 1:
            return fits[0]
    return None


def goal_bets(offers: list[dict[str, Any]], event: dict[str, Any], fetched_at: Any) -> dict[str, Any] | None:
    """None without 1X2 and a line on total goals, which everything else is worked out from."""
    home, away = (str(event.get(side) or "").strip() for side in ("homeName", "awayName"))
    if not home or not away:
        return None
    found: dict[str, Any] = {"three": None, "both": None, "double": None, "totals": [], "homeGoals": [], "awayGoals": [], "handicap": [], "scores": [], **{name: [] for name in PLAYERS.values()}}
    halves: dict[str, Any] = {**{name: None for name, _ in HALVES.values()}, "homeHalf": None, "awayHalf": None,
                              **{f"{half}{name}": [] for half in ("first", "second") for name in ("Totals", "HomeGoals", "AwayGoals")}}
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
        elif label in HALVES:
            name, types = HALVES[label]
            halves[name] = whole(types) or halves[name]
        elif label.endswith(ONE_HALF):
            if side := team_side(label.removesuffix(ONE_HALF).strip(), home, away):
                halves[f"{side}Half"] = whole(YES_NO)
        elif label == "3-Way Handicap" and (prices := whole(THREE)):
            found["handicap"].append([line, *prices])
        elif label in PLAYERS:
            found[PLAYERS[label]] += [[str(s["participant"]).strip(), s["odds"] / 1000] for s in sides if s.get("type") == "OT_YES" and s.get("participant")]
        elif label == "Correct Score":
            scores = [(re.fullmatch(r"(\d+)-(\d+)", str(s.get("label") or "")), s["odds"] / 1000) for s in sides]
            found["scores"] = [[int(m[1]), int(m[2]), price] for m, price in scores if m]
        elif (name := _whose(label, home, away)) and line % 1 == 0.5 and (prices := whole(("OT_OVER", "OT_UNDER"))):
            (found if name in found else halves)[name].append([line, *prices])
    if not found["three"] or not found["totals"]:
        return None
    for name in ("totals", "homeGoals", "awayGoals", "handicap"):
        found[name].sort()
    for rows in halves.values():
        if rows and isinstance(rows[0], list):
            rows.sort()
    for name in PLAYERS.values():
        found[name].sort(key=lambda row: (row[1], row[0]))
    return {"home": home, "away": away, "fetchedAt": fetched_at.isoformat() if fetched_at else None, **found, "halves": halves}
