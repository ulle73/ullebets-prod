"""Paper bets on goals, on Asian corners and on every corner line at bet365 with Pinnacle as the judge. The rules are in ev_model/goals_model.py, asian_corners_model.py and corner_lines_model.py. Never added to the bets of 218."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ullebets_v2.ev_model.goals_model import NEEDED
from ullebets_v2.read_api.count_bets import MAX_LIMIT, _bet, _curve, _iso, _summary
from ullebets_v2.storage.collections import ASIAN_CORNER_RESULTS, ASIAN_CORNER_TIPS, CORNER_LINE_RESULTS, CORNER_LINE_TIPS, GOAL_RESULTS, GOAL_TIPS
from ullebets_v2.support.corner_leagues import CORNER_LEAGUES

MARKETS = {"total": ("all",), "team": ("home", "away"), "handicap": ("handicap",), "result": ("result",)}
CORNER_MARKETS = {"total": ("all",), "half": ("half",), "handicap": ("handicap",)}
LINE_MARKETS = {"total": ("all",), "team": ("home", "away")}
UNUSED = ("model", "expected", "marketExpected", "safeEv", "closingMoved")


def _row(tip: dict, result: dict | None, now: datetime) -> dict:
    bet = tip["bet"]
    row = {k: v for k, v in _bet({**tip, "bet": {**bet, "expected": None, "market_expected": None}}, result, now).items() if k not in UNUSED}
    says = (result or {}).get("judge_says")
    # The money can come back, and then the bet is neither won nor lost.
    return {**row, "status": "returned" if result and result["won"] is None else row["status"], "book": bet["book"], "against": bet["against"], "fairOdds": bet["fair_odds"], "otherOdds": bet["other_odds"],
            "score": (result or {}).get("score"), "worth": bet["odds"] * says["chance"] - 1 if says else None, "cornerLeague": tip.get("league_key") in CORNER_LEAGUES}


def _read(database: Any, source: str, target: str, markets: dict, status: str | None, limit: int, now: datetime | None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    results = {r["_id"]: r for r in database[target].find({})}
    tips = list(database[source].find({}, {"options": 0}))
    bets = [_row(t, results.get(t["_id"]), now) for t in tips if t.get("bet")]
    order = lambda b: (b["startTime"], b["matchKey"])  # noqa: E731
    settled = sorted((b for b in bets if b["profit"] is not None), key=order, reverse=True)
    pending = sorted((b for b in bets if b["profit"] is None), key=order)
    rows = settled if status == "settled" else pending if status == "pending" else pending + settled
    limit = max(1, min(limit, MAX_LIMIT))
    worth = [b["worth"] for b in bets if b["worth"] is not None]
    return {"generatedAt": _iso(now), "needed": NEEDED, "judged": len({t["match_key"] for t in tips}), "summary": _summary(bets), "returned": sum(b["status"] == "returned" for b in bets),
            "worth": {"bets": len(worth), "average": sum(worth) / len(worth) if worth else None},
            "markets": {name: _summary([b for b in bets if b["scope"] in scopes]) for name, scopes in markets.items()}, "curve": _curve(settled),
            "counts": {"pending": len(pending), "settled": len(settled)}, "bets": rows[:limit], "hasMore": len(rows) > limit}


def read_goal_bets(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, now: datetime | None = None) -> dict[str, Any]:
    """stat is there because the other pages have it. Here everything is goals."""
    return _read(database, GOAL_TIPS, GOAL_RESULTS, MARKETS, status, limit, now)


def read_asian_corners(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, now: datetime | None = None) -> dict[str, Any]:
    return _read(database, ASIAN_CORNER_TIPS, ASIAN_CORNER_RESULTS, CORNER_MARKETS, status, limit, now)


def read_corner_lines(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, now: datetime | None = None) -> dict[str, Any]:
    return _read(database, CORNER_LINE_TIPS, CORNER_LINE_RESULTS, LINE_MARKETS, status, limit, now)
