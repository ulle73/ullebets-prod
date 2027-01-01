"""Paper bets at bet365's own odds, apart from those at Unibet so that the two are never added together."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ullebets_v2.ev_model.count_bet_rules import AVERAGE
from ullebets_v2.read_api.count_bets import MAX_LIMIT, _bet, _curve, _iso, _summary, is_safe, staked
from ullebets_v2.storage.collections import BET365_RESULTS, BET365_TIPS, FIXTURES_CANONICAL

SIDES = ("over", "under")


def read_bet365_bets(database: Any, *, stat: str | None = None, match_key: str | None = None, status: str | None = None, safe: bool = False, limit: int = 50,
                     stakes: str | None = None, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    where = {"match_key": match_key} if match_key else {}
    results = {r["_id"]: r for r in database[BET365_RESULTS].find(where, {"counts": 0})}
    # The forecast is that of 218. Only the odds and the price it is compared with are bet365's.
    bets = [{**_bet(t, results.get(t["_id"]), now), "book": "bet365", "model": AVERAGE} for t in database[BET365_TIPS].find(where, {"quotes": 0}) if t.get("bet")]
    bets = [b for b in bets if (stat is None or b["stat"] == stat) and (not safe or is_safe(b))]
    bets, staking = staked(bets, stakes)
    order = lambda b: (b["startTime"], b["matchKey"], b["stat"])  # noqa: E731
    settled = sorted((b for b in bets if b["profit"] is not None), key=order, reverse=True)
    pending = sorted((b for b in bets if b["profit"] is None), key=order)
    rows = settled if status == "settled" else pending if status == "pending" else pending + settled
    limit = max(1, min(limit, MAX_LIMIT))
    shown = rows[:limit]
    # A decision holds the names of the teams only. Crests and the name of the league come from the fixture.
    fixtures = {f["match_key"]: f for f in database[FIXTURES_CANONICAL].find({"match_key": {"$in": sorted({b["matchKey"] for b in shown})}})} if shown else {}
    for bet in shown:
        fixture = fixtures.get(bet["matchKey"], {})
        bet.update(homeTeamKey=fixture.get("home_team_key"), awayTeamKey=fixture.get("away_team_key"), leagueName=fixture.get("league_name"))
    return {"generatedAt": _iso(now), "summary": _summary(bets), "sides": {side: _summary([b for b in bets if b["side"] == side]) for side in SIDES},
            "curve": _curve(settled), "counts": {"pending": len(pending), "settled": len(settled)}, "bets": shown, "hasMore": len(rows) > limit, **staking}
