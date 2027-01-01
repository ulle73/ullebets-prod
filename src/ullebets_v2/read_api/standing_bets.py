"""Paper bets on bet365's lines that stood still while its goal odds moved. The rule is in ev_model/standing_line_model.py."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ullebets_v2.ev_model.standing_line_model import NEEDED
from ullebets_v2.read_api.count_bets import MAX_LIMIT, _bet, _curve, _iso, _summary, staked, _utc
from ullebets_v2.storage.collections import FIXTURES_CANONICAL, STANDING_RESULTS, STANDING_TIPS


def _row(tip: dict, result: dict | None, now: datetime) -> dict:
    bet = tip["bet"]
    row = {k: v for k, v in _bet({**tip, "bet": {**bet, "safe_ev": None}}, result, now).items() if k != "model"}
    says = (result or {}).get("unibet_says")
    return {**row, "book": "bet365", "since": _iso(bet["since"]), "stoodHours": round((_utc(tip["observed_at"]) - _utc(bet["since"])).total_seconds() / 3600, 1),
            "goalsBefore": bet["goals_since"], "goalsNow": bet["goals_now"], "worth": bet["odds"] * says["chance"] - 1 if says else None}


def read_standing_bets(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, stakes: str | None = None, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    results = {r["_id"]: r for r in database[STANDING_RESULTS].find({}, {"counts": 0})}
    bets = [_row(t, results.get(t["_id"]), now) for t in database[STANDING_TIPS].find({}, {"quotes": 0}) if stat is None or t["stat_key"] == stat]
    bets, staking = staked(bets, stakes)
    order = lambda b: (b["startTime"], b["matchKey"], b["stat"])  # noqa: E731
    settled = sorted((b for b in bets if b["profit"] is not None), key=order, reverse=True)
    pending = sorted((b for b in bets if b["profit"] is None), key=order)
    rows = settled if status == "settled" else pending if status == "pending" else pending + settled
    limit = max(1, min(limit, MAX_LIMIT))
    shown = rows[:limit]
    fixtures = {f["match_key"]: f for f in database[FIXTURES_CANONICAL].find({"match_key": {"$in": sorted({b["matchKey"] for b in shown})}})} if shown else {}
    for bet in shown:
        fixture = fixtures.get(bet["matchKey"], {})
        bet.update(homeTeamKey=fixture.get("home_team_key"), awayTeamKey=fixture.get("away_team_key"), leagueName=fixture.get("league_name") or bet["leagueName"])
    worth = [b["worth"] for b in bets if b["worth"] is not None]
    return {"generatedAt": _iso(now), "needed": NEEDED, "summary": _summary(bets), "worth": {"bets": len(worth), "average": sum(worth) / len(worth) if worth else None},
            "sides": {side: _summary([b for b in bets if b["side"] == side]) for side in ("over", "under")}, "curve": _curve(settled),
            "counts": {"pending": len(pending), "settled": len(settled)}, "bets": shown, "hasMore": len(rows) > limit, **staking}
