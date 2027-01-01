"""Dagens spel: the list, its one result and what the odds are now. The rule is in ev_model/daily_list.py."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ullebets_v2.ev_model import daily_list as rules
from ullebets_v2.ev_model.backtest_models import WHOLE
from ullebets_v2.ev_model.leaderboard_rules import LOOKS, verdict
from ullebets_v2.odds.fetch import UNIBET_EVENT_BASE_URL
from ullebets_v2.read_api.bet365_goals import _row
from ullebets_v2.read_api.count_bets import MAX_LIMIT, _curve, _iso, _summary, _utc, staked
from ullebets_v2.storage.collections import BACKTEST_LINES, CORNER_SNAPSHOTS, DAILY_RESULTS, DAILY_TIPS, MARKET_OFFERS
from ullebets_v2.support.corner_leagues import CORNER_LEAGUES

NAMES = {
    "shots_blend_v1": "teamShots", "targets_blend_v1": "teamTargets", "corners_blend_v1": "teamCorners", "corner_halves_v1": "cornerHalves",
}
PERIODS = {None: WHOLE, "first": "1ST", "second": "2ND"}
STATS = ("totalShots", "shotsOnGoal", "cornerKicks")


def _latest(database: Any, tips: list[dict]) -> dict[str, dict]:
    """bet -> the same bookmaker's odds on it in a later reading. Missing when there is none, or when the line is gone."""
    lines = {r["_id"]: r["bet365"] for r in database[BACKTEST_LINES].find({"_id": {"$in": sorted({t["match_key"] for t in tips if t["bet"]["book"] == "bet365"})}}, {"bet365": 1})}
    offers = {r["offer_key"]: r for r in database[MARKET_OFFERS].find({"offer_key": {"$in": sorted({t["bet"]["offer_key"] for t in tips if t["bet"].get("offer_key")})}}, {"offer_key": 1, "updated_at": 1, "over_odds": 1, "under_odds": 1})}
    aside = {t["match_key"] for t in tips if t["bet"]["book"] == "unibet" and t["league_key"] in CORNER_LEAGUES}
    readings = database[CORNER_SNAPSHOTS].find({"match_key": {"$in": sorted(aside)}}, {"offer_key": 1, "snapshot_time": 1, "over_odds": 1, "under_odds": 1}) if aside else ()
    offers |= {r["offer_key"]: {**r, "updated_at": r["snapshot_time"]} for r in sorted(readings, key=lambda r: r["snapshot_time"])}  # every reading is kept there, and the newest is wanted
    out = {}
    for t in tips:
        bet = t["bet"]
        if bet["book"] == "unibet":
            row = offers.get(bet.get("offer_key")) or {}
            at, odds = row.get("updated_at"), row.get(f"{bet['side']}_odds")
        else:
            part = next((p for p in lines.get(t["match_key"]) or [] if (p["stat"], p["period"], p["scope"]) == (t["stat_key"], PERIODS[bet.get("half")], bet["scope"])), None)
            at, odds = part and part["at"], next((o if bet["side"] == "over" else u for line, o, u in part["rows"] if line == bet["line"]), None) if part else None
        if at and odds and _utc(at) > _utc(t["observed_at"]):
            out[t["_id"]] = {"at": _iso(at), "odds": odds}
    return out


def _bet(tip: dict, result: dict | None, now: datetime, latest: dict) -> dict:
    """worth: by the last odds of the same bookmaker, without its fee."""
    bet, chance, moved = tip["bet"], (result or {}).get("closing_chance"), (result or {}).get("closing_moved")
    return {**_row(tip, result, now), "model": NAMES[tip["model"]], "expected": bet["expected"], "worth": bet["odds"] * chance - 1 if chance else None, "eventUrl": f"{UNIBET_EVENT_BASE_URL}/{bet['event_id']}" if bet.get("event_id") else None,
            "closingMoved": {k: moved[k] for k in ("line", "odds")} if moved else None, "latest": latest.get(tip["_id"])}


def read_daily(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, stakes: str | None = None, now: datetime | None = None) -> dict[str, Any]:
    """stat is there because the other pages have it. The list is always whole."""
    now = now or datetime.now(UTC)
    tips, results = list(database[DAILY_TIPS].find({}, {"options": 0})), {r["_id"]: r for r in database[DAILY_RESULTS].find({})}
    latest = _latest(database, [t for t in tips if _utc(t["match_start_time"]) > now]) if status != "settled" else {}
    bets = [_bet(t, results.get(t["_id"]), now, latest) for t in tips]
    # The verdict is about one unit on every bet, whatever the page shows.
    graded = [dict(match=b["matchKey"], start=b["startTime"], id=b["id"], profit=b["profit"], worth=b["worth"]) for b in bets if b["profit"] is not None]
    bets, staking = staked(bets, stakes)
    order = lambda b: (b["startTime"], b["matchKey"], STATS.index(b["stat"]))  # noqa: E731
    settled = sorted((b for b in bets if b["profit"] is not None), key=order, reverse=True)
    pending = sorted((b for b in bets if b["profit"] is None), key=order)
    rows = settled if status == "settled" else pending if status == "pending" else pending + settled
    limit, worth = max(1, min(limit, MAX_LIMIT)), [b["worth"] for b in settled if b["worth"] is not None]
    said = verdict(graded, rules.LIMIT)
    return {"generatedAt": _iso(now), "looks": list(LOOKS), "verdict": {**said, "next": next((n for n in LOOKS if n > len(settled)), None)}, "summary": _summary(bets),
            "worth": {"bets": len(worth), "average": sum(worth) / len(worth) if worth else None},
            "stats": {name: _summary([b for b in bets if b["stat"] == name]) for name in STATS}, "books": {name: _summary([b for b in bets if b["book"] == name]) for name in rules.BOOKS},
            "leagues": {name: _summary([b for b in bets if b["cornerLeague"] == corner]) for name, corner in (("ordinary", False), ("corners", True))},
            "curve": _curve(settled), "counts": {"pending": len(pending), "settled": len(settled)}, "bets": rows[:limit], "hasMore": len(rows) > limit, **staking}
