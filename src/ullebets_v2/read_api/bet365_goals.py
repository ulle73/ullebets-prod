"""Paper bets on goals, on Asian corners and on every corner line at bet365 with Pinnacle as the judge. The rules are in ev_model/goals_model.py, asian_corners_model.py, corner_lines_model.py, adaptive_corners_model.py, fresh_goals_model.py, fresh_corners_model.py, team_corners_model.py and corner_halves_model.py. Also those on shots of team_shots_model.py and on shots on target of team_target_model.py. Never added to the bets of 218."""
from __future__ import annotations

from datetime import UTC, datetime
from math import sqrt
from typing import Any

from ullebets_v2.ev_model import adaptive_corners_model, fresh_goals_model
from ullebets_v2.ev_model.goals_model import NEEDED
from ullebets_v2.read_api.count_bets import MAX_LIMIT, _bet, _curve, _iso, _summary, _utc
from ullebets_v2.storage.collections import ADAPTIVE_CORNER_LESSONS, ADAPTIVE_CORNER_RESULTS, ADAPTIVE_CORNER_TIPS, ASIAN_CORNER_RESULTS, ASIAN_CORNER_TIPS, CORNER_HALF_RESULTS, CORNER_HALF_TIPS, CORNER_LINE_RESULTS, CORNER_LINE_TIPS, FRESH_CORNER_RESULTS, FRESH_CORNER_TIPS, FRESH_GOAL_RESULTS, FRESH_GOAL_TIPS, GOAL_RESULTS, GOAL_TIPS, TEAM_CORNER_RESULTS, TEAM_CORNER_TIPS, TEAM_SHOT_RESULTS, TEAM_SHOT_TIPS, TEAM_TARGET_RESULTS, TEAM_TARGET_TIPS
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
    if stake := bet.get("stake"):
        row.update(stake=stake, pinnacleOdds=1 / bet["pinnacle_chance"], flat=row["profit"], profit=None if row["profit"] is None else stake * row["profit"])
    if corners := bet.get("corners"):
        row["corners"] = corners
    if half := bet.get("half"):
        row["half"] = half
    chance = says["chance"] if says else None
    if shots := bet.get("shots"):  # Pinnacle sells none, so bet365's own last odds say what the bet was worth
        moved = (result or {}).get("closing_moved")
        row.update(shots=shots, closingMoved={k: moved[k] for k in ("line", "odds")} if moved else None)
        chance = (result or {}).get("closing_chance")
    return {**row, "status": "returned" if result and result["won"] is None else row["status"], "book": bet["book"], "against": bet["against"], "fairOdds": bet["fair_odds"], "otherOdds": bet["other_odds"],
            "score": (result or {}).get("score"), "worth": bet["odds"] * chance - 1 if chance else None, "cornerLeague": tip.get("league_key") in CORNER_LEAGUES}


def _read(database: Any, source: str, target: str, markets: dict, status: str | None, limit: int, now: datetime | None, summary=_summary, by: str = "scope") -> dict[str, Any]:
    """markets: name -> what a bet has in by when it belongs there."""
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
    return {"generatedAt": _iso(now), "needed": NEEDED, "judged": len({t["match_key"] for t in tips}), "summary": summary(bets), "returned": sum(b["status"] == "returned" for b in bets),
            "worth": {"bets": len(worth), "average": sum(worth) / len(worth) if worth else None},
            "markets": {name: summary([b for b in bets if b[by] in scopes]) for name, scopes in markets.items()}, "curve": _curve(settled),
            "counts": {"pending": len(pending), "settled": len(settled)}, "bets": rows[:limit], "hasMore": len(rows) > limit}


def read_goal_bets(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, now: datetime | None = None) -> dict[str, Any]:
    """stat is there because the other pages have it. Here everything is goals."""
    return _read(database, GOAL_TIPS, GOAL_RESULTS, MARKETS, status, limit, now)


def read_fresh_goals(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, now: datetime | None = None) -> dict[str, Any]:
    """The goals of the match with both bookmakers from OddsPapi. firstRead: the bets it takes before Pinnacle's last odds are read as an answer."""
    return {**_read(database, FRESH_GOAL_TIPS, FRESH_GOAL_RESULTS, {"total": ("all",)}, status, limit, now), "firstRead": fresh_goals_model.FIRST_READ}


def read_asian_corners(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, now: datetime | None = None) -> dict[str, Any]:
    return _read(database, ASIAN_CORNER_TIPS, ASIAN_CORNER_RESULTS, CORNER_MARKETS, status, limit, now)


def read_corner_lines(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, now: datetime | None = None) -> dict[str, Any]:
    return _read(database, CORNER_LINE_TIPS, CORNER_LINE_RESULTS, LINE_MARKETS, status, limit, now)


def read_fresh_corners(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, now: datetime | None = None) -> dict[str, Any]:
    """Up to three bets a match. The match is the unit of the error in the summary."""
    return _read(database, FRESH_CORNER_TIPS, FRESH_CORNER_RESULTS, LINE_MARKETS, status, limit, now)


def read_team_corners(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, now: datetime | None = None) -> dict[str, Any]:
    """Up to three bets a match, as fresh corners. corners: how many Pinnacle, our own model of the teams and both together expect."""
    return _read(database, TEAM_CORNER_TIPS, TEAM_CORNER_RESULTS, LINE_MARKETS, status, limit, now)


def read_corner_halves(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, now: datetime | None = None) -> dict[str, Any]:
    """Up to six bets a match, three in each half. corners: what is expected in the whole match, and in the half. No bet has last odds."""
    return _read(database, CORNER_HALF_TIPS, CORNER_HALF_RESULTS, {"half": ("first",), "second": ("second",)}, status, limit, now, by="half")


def read_team_shots(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, now: datetime | None = None) -> dict[str, Any]:
    """Up to three bets a match, on shots. shots: how many bet365's own lines, our own model of the teams and both together expect. worth is by bet365's last odds without its margin."""
    return _read(database, TEAM_SHOT_TIPS, TEAM_SHOT_RESULTS, LINE_MARKETS, status, limit, now)


def read_team_targets(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, now: datetime | None = None) -> dict[str, Any]:
    """The same on shots on target. shots: how many of them each expects."""
    return _read(database, TEAM_TARGET_TIPS, TEAM_TARGET_RESULTS, LINE_MARKETS, status, limit, now)


def _by_stake(bets: list[dict]) -> dict:
    """The summary per unit staked. profit holds the stake already. The match is the unit of the error, and a model has one bet a match."""
    settled = [b for b in bets if b["profit"] is not None]
    summary, staked = _summary(bets), sum(b["stake"] for b in settled)
    if not staked:
        return {**summary, "staked": 0.}
    roi, n = sum(b["profit"] for b in settled) / staked, len(settled)
    spread = 1.96 * sqrt(n / (n - 1) * sum((b["profit"] - roi * b["stake"]) ** 2 for b in settled)) / staked if summary["low"] is not None else None
    return {**summary, "staked": staked, "roi": roi, "expectedEv": sum(b["stake"] * b["ev"] for b in settled) / staked,
            "low": None if spread is None else roi - spread, "high": None if spread is None else roi + spread}


def read_adaptive_corners(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, now: datetime | None = None) -> dict[str, Any]:
    """Staked by value, so the results are in the units staked. flat: the same bets with one unit each. learned: how far the model trusts Pinnacle now."""
    now = now or datetime.now(UTC)
    said = adaptive_corners_model.learned([r for r in database[ADAPTIVE_CORNER_LESSONS].find({}) if _utc(r["known_from"]) <= now])
    return {**_read(database, ADAPTIVE_CORNER_TIPS, ADAPTIVE_CORNER_RESULTS, LINE_MARKETS, status, limit, now, _by_stake),
            "learned": {"pinnacle": 1 + said["trust"], "level": said["level"], "matches": said["matches"], "new": said["matches"] - adaptive_corners_model.START["matches"]}}
