"""Paper bets on shots on target at Unibet in Scottish Premiership and Primeira Liga. The rule is in ev_model/style_model.py. Never added to the bets of 218."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ullebets_v2.ev_model.leaderboard_rules import LOOKS
from ullebets_v2.read_api.count_bets import MAX_LIMIT, _bet, _curve, _iso, _summary, staked
from ullebets_v2.storage.collections import STYLE_RESULTS, STYLE_TIPS

LEAGUES = {"scottish-premiership": "Scottish Premiership", "primeira-liga": "Primeira Liga"}


def read_style_bets(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, stakes: str | None = None, now: datetime | None = None) -> dict[str, Any]:
    """judged: matches with a decision, also those without a bet."""
    now = now or datetime.now(UTC)
    results = {r["_id"]: r for r in database[STYLE_RESULTS].find({}, {"counts": 0})}
    tips = [t for t in database[STYLE_TIPS].find({}, {"quotes": 0}) if stat is None or t["stat_key"] == stat]
    bets = [{**_bet(t, results.get(t["_id"]), now), "leagueKey": t["league_key"]} for t in tips if t.get("bet")]
    bets, staking = staked(bets, stakes)
    order = lambda b: (b["startTime"], b["matchKey"])  # noqa: E731
    settled = sorted((b for b in bets if b["profit"] is not None), key=order, reverse=True)
    pending = sorted((b for b in bets if b["profit"] is None), key=order)
    rows = settled if status == "settled" else pending if status == "pending" else pending + settled
    limit = max(1, min(limit, MAX_LIMIT))
    return {"generatedAt": _iso(now), "needed": LOOKS[0], "judged": len(tips), "summary": _summary(bets),
            "leagues": [{"key": key, "name": name, **_summary([b for b in bets if b["leagueKey"] == key])} for key, name in LEAGUES.items()], "curve": _curve(settled),
            "counts": {"pending": len(pending), "settled": len(settled)}, "bets": rows[:limit], "hasMore": len(rows) > limit, **staking}
