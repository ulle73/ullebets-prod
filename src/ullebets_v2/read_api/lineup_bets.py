"""Paper bets of the line-up model, beside what 218 without line-ups said on exactly the same odds. Never added to the bets of 218."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ullebets_v2.ev_model.count_bet_rules import grade
from ullebets_v2.ev_model.lineup_model import NEEDED
from ullebets_v2.read_api.count_bets import MAX_LIMIT, _bet, _curve, _iso, _summary, staked
from ullebets_v2.storage.collections import LINEUP_RESULTS, LINEUP_TIPS

SAME = ("scope", "side", "line")


def _without(tip: dict, result: dict | None, now: datetime) -> dict:
    """The bet of 218 on the same odds, graded with the same counts. Its last price is not looked up."""
    bet = tip["base"]["bet"]
    return _bet({**tip, "bet": bet}, grade(bet, result["counts"][bet["scope"]]) if result else None, now)


def read_lineup_bets(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, stakes: str | None = None, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    results = {r["_id"]: r for r in database[LINEUP_RESULTS].find({})}
    tips = [t for t in database[LINEUP_TIPS].find({}, {"quotes": 0, "base.quotes": 0}) if stat is None or t["stat_key"] == stat]
    known = [t for t in tips if t.get("shift")]  # both are compared on the same matches
    bets = []
    for tip in known:
        if tip.get("bet"):
            other = tip["base"]["bet"]
            bets.append({**_bet(tip, results.get(tip["_id"]), now), "change": {side: tip["shift"][side] - 1 for side in ("home", "away")}, "absent": tip["absent"],
                         "same218": bool(other) and all(other[k] == tip["bet"][k] for k in SAME)})
    bets, staking = staked(bets, stakes)
    order = lambda b: (b["startTime"], b["matchKey"], b["stat"])  # noqa: E731
    settled = sorted((b for b in bets if b["profit"] is not None), key=order, reverse=True)
    pending = sorted((b for b in bets if b["profit"] is None), key=order)
    rows = settled if status == "settled" else pending if status == "pending" else pending + settled
    limit = max(1, min(limit, MAX_LIMIT))
    return {"generatedAt": _iso(now), "needed": NEEDED, "matches": len({t["match_key"] for t in known}),
            "unknown": len({t["match_key"] for t in tips} - {t["match_key"] for t in known}), "summary": _summary(bets),
            "with218": _summary(staked([_without(t, results.get(t["_id"]), now) for t in known if t["base"]["bet"]], stakes)[0]), "curve": _curve(settled),
            "counts": {"pending": len(pending), "settled": len(settled)}, "bets": rows[:limit], "hasMore": len(rows) > limit, **staking}
