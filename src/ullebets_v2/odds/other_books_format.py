"""Prices of other bookmakers in one common shape. Pure functions, standard library only.

A book is dict(three={"1": odds, "X": odds, "2": odds}, totals=[(line, over, under)], ladders={stat: [row]}, changed=seconds),
a row is dict(scope, line, over, under, changed). Only half lines, so every bet wins or loses.
"""
from __future__ import annotations

from datetime import datetime
from functools import cache
import json
from pathlib import Path
import re
import unicodedata

OUTCOMES = Path(__file__).resolve().parents[3] / "data/support/oddspapi-outcomes.json"
BOOKS = ("bet365", "pinnacle", "unibet")
STATS = ("cornerKicks", "shotsOnGoal", "totalShots")


@cache
def outcomes() -> dict:
    """OddsPapi's outcome id -> statistic, scope, line and side. Saved once from its own list of markets."""
    return {int(k): tuple(v) for k, v in json.loads(OUTCOMES.read_text(encoding="utf-8")).items()}


def _book(cells: dict, times: dict) -> dict | None:
    """cells: (stat, scope, line) -> side -> odds. times: the same keys -> when the latest side changed, in seconds."""
    three, totals, ladders = {}, [], {}
    for (stat, scope, line), sides in sorted(cells.items(), key=str):
        if stat == "result":
            three = sides
        elif stat == "goals":
            totals.append((line, sides.get("over"), sides.get("under")))
        elif sides.get("over"):
            ladders.setdefault(stat, []).append(dict(scope=scope, line=float(line), over=sides["over"], under=sides.get("under"),
                                                     changed=times[stat, scope, line]))
    if not cells:
        return None
    for rows in ladders.values():
        rows.sort(key=lambda r: (r["scope"], r["line"]))
    return dict(three=three, totals=totals, ladders=ladders, changed=max(times.values(), default=None))


def _collect(prices) -> dict | None:
    cells, times = {}, {}
    for stat, scope, line, side, odds, changed in prices:
        if odds and odds > 1:
            key = stat, scope, line
            cells.setdefault(key, {})[side] = float(odds)
            times[key] = max(times.get(key, 0), changed or 0)
    return _book(cells, times)


def from_oddspapi(payload: dict, moment: str) -> dict:
    """book -> prices. moment: now (/fixtures/odds), opening or closing (/fixtures/odds/clv).

    A price that was set at or after kickoff is dropped: it belongs to the match being played, not to the bet before it.
    """
    field, start, known, result = {"now": None, "opening": "olv", "closing": "clv"}[moment], payload["startTime"], outcomes(), {}
    for book, prices in (payload.get("odds") or {}).items():
        rows = []
        for value in prices.values():
            price = value if field is None else value.get(field)
            meaning = known.get(price["outcomeId"]) if price else None
            if meaning is None or price.get("active") is False or price.get("marketActive") is False and field is None:
                continue
            changed = (price.get("changedAt") or 0) / 1000
            if changed < start:
                rows.append((*meaning, price.get("price"), changed))
        found = _collect(rows)
        if found:
            result[book] = found
    return result


# When Betfair's price counts, written on 26 December 2026 before it had been compared with any other book.
SPREAD = {"MATCH_ODDS": .04, "OVER_UNDER_25": .03}   # most that the back chances may exceed the lay chances by
MATCHED = {"MATCH_ODDS": 1000, "OVER_UNDER_25": 100}  # least money matched, in pounds


def _middle(market: dict) -> tuple[list[float], float] | None:
    """Chances halfway between back and lay, scaled to one, and the spread. In the order of the runners."""
    pairs = [(r.get("best_back_price"), r.get("best_lay_price")) for r in market["runners"]]
    if market.get("status") != "OPEN" or market.get("in_play") or not pairs or any(not b or not a or b <= 1 or a <= 1 for b, a in pairs):
        return None
    middle = [(1 / b + 1 / a) / 2 for b, a in pairs]
    return [p / sum(middle) for p in middle], sum(1 / b - 1 / a for b, a in pairs)


def from_betfair(markets: list[dict]) -> dict:
    """Betfair's event id -> the 1X2 and 2.5 goals of the exchange, without margin. money tells what the price rests on.

    A match that fails the rule above keeps its money but gets no prices, so nothing downstream can use them.
    """
    found, result = {}, {}
    for market in markets or []:
        if market.get("market_type") in SPREAD:
            found.setdefault(market["event"]["event_id"], {})[market["market_type"]] = market
    for event, pair in found.items():
        money, middle, changed = {}, {}, []
        for kind, market in pair.items():
            middle[kind] = _middle(market)
            money[kind] = dict(matched=market.get("total_matched") or 0, spread=round(middle[kind][1], 4) if middle[kind] else None)
            if market.get("last_match_time"):
                changed.append(datetime.fromisoformat(market["last_match_time"].replace("Z", "+00:00")).timestamp())
        usable = all(middle.get(k) and middle[k][1] <= SPREAD[k] and money[k]["matched"] >= MATCHED[k] for k in SPREAD)
        three, totals = {}, []
        if usable:
            home, _, away = pair["MATCH_ODDS"]["event"]["name"].partition(" v ")
            sides = {home: "1", "The Draw": "X", away: "2"}
            odds = lambda kind: {r["name"]: 1 / (p * (1 + 1e-9)) for r, p in zip(pair[kind]["runners"], middle[kind][0])}
            three = {sides[name]: value for name, value in odds("MATCH_ODDS").items() if name in sides}
            goals = {name.split()[0]: value for name, value in odds("OVER_UNDER_25").items()}
            totals = [(2.5, goals.get("Over"), goals.get("Under"))]
            usable = len(three) == 3 and all(totals[0])
        result[event] = dict(three=three if usable else {}, totals=totals if usable else [], ladders={}, changed=min(changed, default=None), money=dict(money, usable=usable))
    return result


SHORT = {"utd": "united", "man": "manchester", "nottm": "nottingham", "sheff": "sheffield", "qpr": "queens park rangers", "brom": "bromwich", "wolves": "wolverhampton",
         "g": "germain", "st": "saint", "mgladbach": "gladbach", "koln": "cologne", "hamburger": "hamburg", "psg": "paris saint germain", "spurs": "tottenham", "brestois": "brest", "rennais": "rennes", "lyonnais": "lyon", "munchen": "munich", "santander": ""}
EMPTY = {"fc", "cf", "cd", "deportivo", "afc", "sc", "ac", "as", "ssc", "sv", "the", "de", "club", "1", "04", "05", "07", "1899", "borussia"}


def team_words(team: str) -> set[str]:
    plain = unicodedata.normalize("NFKD", team.replace("ß", "ss")).encode("ascii", "ignore").decode().lower().replace("'", "")
    return {part for word in re.findall(r"[a-z0-9]+", plain) for part in SHORT.get(word, word).split()} - EMPTY


def same_team(a: str, b: str) -> bool:
    """One name holds every word of the other. Only safe together with the league, the kickoff and the other team."""
    x, y = team_words(a), team_words(b)
    return bool(x and y) and (x <= y or y <= x)


def from_pinnacle(payload: dict) -> dict:
    """Pinnacle's event id -> prices of the match, with the corner market of the same match put beside the goals."""
    parts = {}
    for event in payload.get("events") or []:
        corners = event.get("parent_id") is not None
        if corners and "Corners" not in (event.get("league_name") or ""):
            continue
        whole = (event.get("periods") or {}).get("num_0") or {}
        if whole.get("period_status") not in (None, 1):
            continue
        changed, stat = event.get("last") or 0, "cornerKicks" if corners else "goals"
        rows = parts.setdefault(event["parent_id"] if corners else event["event_id"], [])
        if not corners:
            line = whole.get("money_line") or {}
            rows += [("result", "all", None, side, line.get(name), changed) for side, name in (("1", "home"), ("X", "draw"), ("2", "away"))]
        for total in (whole.get("totals") or {}).values():
            if total["points"] % 1 == .5:
                rows += [(stat, "all", total["points"], side, total.get(side), changed) for side in ("over", "under")]
        if corners:
            for scope, total in (whole.get("team_total") or {}).items():
                if total and total.get("points") is not None and total["points"] % 1 == .5:
                    rows += [(stat, scope, total["points"], side, total.get(side), changed) for side in ("over", "under")]
    return {key: book for key, rows in parts.items() if (book := _collect(rows))}


# bet365's own names. A team market keeps the team in header and the side in handicap.
BET365 = {"match_shots": ("totalShots", False), "team_shots": ("totalShots", True), "match_shots_on_target": ("shotsOnGoal", False),
          "team_shots_on_target": ("shotsOnGoal", True), "corners_2_way": ("cornerKicks", False), "team_corners": ("cornerKicks", True)}


def from_bet365(payload: dict, fetched: float) -> dict | None:
    """Shots, shots on target and corners from BetsAPI's bet365 answer. The answer carries no time per price, so the time of the call is used."""
    rows = []
    for result in (payload.get("results") or [])[:1]:
        for group in [*(v for v in result.values() if isinstance(v, dict)), *(result.get("others") or [])]:
            for name, market in (group.get("sp") or {}).items():
                stat, team = BET365.get(name, (None, None))
                if stat is None or not isinstance(market, dict):
                    continue
                for price in market.get("odds") or []:
                    side, _, line = (price.get("handicap") or "").partition(" ") if team else (price.get("header") or "", "", price.get("name") or "")
                    scope = {"1": "home", "2": "away"}.get(price.get("header")) if team else "all"
                    try:
                        line, odds = float(line), float(price.get("odds"))
                    except (TypeError, ValueError):
                        continue
                    if scope and side in ("Over", "Under") and line % 1 == .5:
                        rows.append((stat, scope, line, side.lower(), odds, fetched))
    return _collect(rows)
