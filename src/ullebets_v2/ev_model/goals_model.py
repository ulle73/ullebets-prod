"""Paper bets on goals at bet365, with Pinnacle as the judge. Standard library only. No forecast of our own is used.

Written on 30 December 2026 before the first decision. The same rule was tested on stored odds the same day (research test 386): 15 of 64 matches gave a bet,
only one bet in ten held against Pinnacle both before and after, and the odds were 7 percent too low on average. It pointed to no, and the owner wants to follow it.
Nothing here is proven. The rule is not changed for what the bets give.
  markets  both teams' goals, one team's goals, handicap and 1X2, whole match. Quarter lines too: they are two half bets, see profit
  when     every answer from bet365, from the first one until EDGE before kickoff. Each part of it carries a clock of its own. It is set against the call to
           Pinnacle nearest in time, at most APART away, and the part may be at most FRESH old when the bet is stored. 386 had no such limit on age
  worth    odds * Pinnacle's chance - 1, the margin taken in equal shares from the sides of the same line. On a line where the stake can come back
           it is counted on the money that does not
  bets     odds 1.5 to 4 and worth at least 2 percent more than they cost. One bet a match: the first time there is one, the one worth most
  judged   by the profit, by bet365's own last odds without its margin, and by Pinnacle's last odds. Read at 300 bets, and in Topplistan at 100 and 300
"""
from __future__ import annotations

from datetime import datetime, timedelta

from ullebets_v2.ev_model.average_model import ODDS
from ullebets_v2.ev_model.disagreement_model import WORTH

VERSION, STAT, BOOK, JUDGE = "goals_v1", "goals", "bet365", "pinnacle"
APART, FRESH, EDGE = timedelta(minutes=20), timedelta(minutes=60), timedelta(minutes=5)
NEEDED = 300
# half is the total of the first half, which only asian_corners_model.py uses.
SIDES = {"all": ("over", "under"), "half": ("over", "under"), "home": ("over", "under"), "away": ("over", "under"), "handicap": ("home", "away"), "result": ("home", "draw", "away")}
TOTALS = ("goal_line", "alternative_goal_line", "goals_over_under", "alternative_total_goals")
TEAM = {"1": "home", "2": "away"}
RESULT = {"1": "home", "Draw": "draw", "2": "away"}

# A market is (scope, line). A handicap's line is the home team's, for both sides. 1X2 has line 0.


def number(text) -> float:
    """'2.50,3.00' is the quarter line 2.75."""
    parts = [float(p) for p in str(text).replace(" ", "").split(",") if p]
    return sum(parts) / len(parts)


def _bet365(name: str, price: dict) -> tuple[str, float, str] | None:
    header, title, handicap = price.get("header"), str(price.get("name") or ""), str(price.get("handicap") or "")
    if name in TOTALS and header in ("Over", "Under"):
        return "all", number(title), header.lower()
    if name in ("asian_handicap", "alternative_asian_handicap") and header in TEAM:
        return "handicap", number(handicap) * (1 if header == "1" else -1) + 0., TEAM[header]
    if name == "draw_no_bet" and title in TEAM:
        return "handicap", 0., TEAM[title]
    if name == "full_time_result" and title in RESULT:
        return "result", 0., RESULT[title]
    if name == "team_total_goals" and header in TEAM and " " in handicap:
        side, line = handicap.split(" ", 1)
        return TEAM[header], number(line), side.lower()
    return None


def prices_in(payload: dict, find) -> list[dict]:
    """Every price in an answer that find knows. at: the clock of its part, in seconds, or None."""
    out, event = [], next(iter(payload.get("results") or []), None)
    for part in event.values() if isinstance(event, dict) else ():
        for group in part if isinstance(part, list) else [part]:
            if not isinstance(group, dict):
                continue
            for name, market in (group.get("sp") or {}).items():
                for price in (market.get("odds") or []) if isinstance(market, dict) else ():
                    try:
                        found, odds = find(name, price), float(price["odds"])
                    except (TypeError, ValueError, KeyError, ZeroDivisionError):
                        continue
                    if found and odds > 1 and found[2] in SIDES[found[0]]:
                        out.append(dict(scope=found[0], line=found[1], side=found[2], odds=odds, at=float(group.get("updated_at") or 0) or None))
    return out


def bet365_prices(payload: dict) -> list[dict]:
    return prices_in(payload, _bet365)


def ladder(rows: list[tuple]) -> dict:
    """(scope, line) -> side -> odds, from rows of scope, line, side and odds."""
    out: dict = {}
    for scope, line, side, odds in rows:
        if odds and odds > 1:
            out.setdefault((scope, line), {}).setdefault(side, float(odds))
    return out


def team_totals(whole: dict) -> list[tuple]:
    """The rows of one team's total, from Pinnacle's period of the whole match."""
    rows, totals = [], whole.get("team_total") or {}
    for team in ("home", "away"):
        more = totals.get(f"{team}_alt") or []
        for t in [totals.get(team), *(more.values() if isinstance(more, dict) else more)]:
            if t and t.get("points") is not None:
                rows += [(team, float(t["points"]), side, t.get(side)) for side in SIDES[team]]
    return rows


def pinnacle_prices(event: dict) -> dict:
    """(scope, line) -> side -> odds, from Pinnacle's event of the match."""
    whole, rows = (event.get("periods") or {}).get("num_0") or {}, []
    if whole.get("period_status") not in (None, 1):
        return {}
    rows += [("result", 0., side, (whole.get("money_line") or {}).get(side)) for side in SIDES["result"]]
    rows += [("all", float(t["points"]), side, t.get(side)) for t in (whole.get("totals") or {}).values() for side in SIDES["all"]]
    rows += [("handicap", float(t["hdp"]) + 0., side, t.get(side)) for t in (whole.get("spreads") or {}).values() for side in SIDES["handicap"]]
    return ladder(rows + team_totals(whole))


def chances(scope: str, prices: dict) -> dict | None:
    """The chance of every side without the margin. Every side must be sold."""
    raw = [1 / prices[side] for side in SIDES[scope] if prices.get(side)]
    if len(raw) != len(SIDES[scope]):
        return None
    share = (sum(raw) - 1) / len(raw)
    found = {side: chance - share for side, chance in zip(SIDES[scope], raw)}
    return found if min(found.values()) > 0 else None


def compared(prices: list[dict], fetched: datetime, calls: list[tuple[datetime, dict]], now: datetime) -> list[dict]:
    """Every price of bet365 that Pinnacle has on the same line close enough in time, as a bet. calls: when Pinnacle was read, and its prices of the match."""
    out: dict = {}
    for p in prices:
        at = datetime.fromtimestamp(p["at"], fetched.tzinfo) if p["at"] else fetched
        judged, theirs = min(calls, key=lambda c: abs(c[0] - at), default=(None, None))
        if judged is None or abs(judged - at) > APART or now - at > FRESH:
            continue
        same = theirs.get((p["scope"], p["line"]))
        chance = chances(p["scope"], same) if same else None
        if chance is None:
            continue
        name = p["scope"], p["line"], p["side"]
        if name not in out or p["odds"] > out[name]["odds"]:  # the same line is sold under several names
            c = chance[p["side"]]
            out[name] = dict(scope=p["scope"], side=p["side"], line=p["line"], book=BOOK, against=JUDGE, odds=p["odds"], other_odds=same[p["side"]],
                             probability=c, fair_odds=1 / c, ev=c * p["odds"] - 1, read_at={BOOK: at, JUDGE: judged})
    return list(out.values())


def options(found: list[dict]) -> list[dict]:
    """Every bet worth taking, the best one first."""
    return sorted((o for o in found if ODDS[0] <= o["odds"] <= ODDS[1] and o["ev"] >= WORTH), key=lambda o: (-o["ev"], o["scope"], o["line"], o["side"]))


def profit(bet: dict, home: int, away: int) -> float:
    """Per unit. home and away: the count of each team in the match, or in the half the bet is about. A quarter line is half a unit on each of the two lines around it. On the line itself the money comes back."""
    if bet["scope"] == "result":
        return bet["odds"] - 1 if bet["side"] == ("home" if home > away else "away" if home < away else "draw") else -1.
    count = {"all": home + away, "half": home + away, "home": home, "away": away, "handicap": home - away}[bet["scope"]]
    line = -bet["line"] if bet["scope"] == "handicap" else bet["line"]
    sign = 1 if bet["side"] in ("over", "home") else -1
    halves = [line] if (2 * line) % 1 == 0 else [line - .25, line + .25]
    return sum(0. if count == v else bet["odds"] - 1 if (count - v) * sign > 0 else -1. for v in halves) / len(halves)


def last(bet: dict, prices: dict) -> tuple[float | None, float | None]:
    """The odds of the same bet in a later reading, and its chance there without the margin. prices: (scope, line) -> side -> odds."""
    same = prices.get((bet["scope"], bet["line"])) or {}
    return same.get(bet["side"]), (chances(bet["scope"], same) or {}).get(bet["side"])


def by_line(prices: list[dict]) -> dict:
    """bet365's prices in Pinnacle's shape, the best one where a line is sold under several names."""
    out: dict = {}
    for p in prices:
        same = out.setdefault((p["scope"], p["line"]), {})
        same[p["side"]] = max(p["odds"], same.get(p["side"], 0))
    return out
