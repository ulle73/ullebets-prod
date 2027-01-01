"""Paper bets of 218 at the bookmaker that pays most, beside what the same bets gave at the other one. Never added to the bets of 218."""
from __future__ import annotations

from datetime import UTC, datetime
from statistics import mean
from typing import Any

from ullebets_v2.ev_model.best_price_model import NEEDED
from ullebets_v2.read_api.count_bets import MAX_LIMIT, _bet, _curve, _iso, _summary, staked
from ullebets_v2.storage.collections import BEST_PRICE_RESULTS, BEST_PRICE_TIPS


def _at_the_other(bet: dict) -> dict:
    """The same bet at the lower odds. Won or lost is the same, only the pay differs."""
    odds = bet["otherOdds"]
    return {**bet, "odds": odds, "ev": bet["probability"] * odds - 1, "closingOdds": None, "closingMoved": None,
            "profit": None if bet["profit"] is None else bet.get("stake", 1) * (round(odds - 1, 4) if bet["status"] == "won" else -1.0)}


def _placed(tip: dict, result: dict | None, now: datetime) -> dict:
    late = bool(tip.get("placed_late"))
    # A bet added afterwards is shown with the time of its odds, and says that it was added afterwards.
    return {**_bet({**tip, "created_at": tip["observed_at"]} if late else tip, result, now), "book": tip["bet"]["book"], "otherOdds": tip["bet"]["other_odds"], "placedLate": late}


def read_best_price_bets(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, stakes: str | None = None, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    results = {r["_id"]: r for r in database[BEST_PRICE_RESULTS].find({}, {"counts": 0})}
    tips = [t for t in database[BEST_PRICE_TIPS].find({}, {"quotes": 0}) if stat is None or t["stat_key"] == stat]
    bets = [_placed(t, results.get(t["_id"]), now) for t in tips if t.get("bet")]
    bets, staking = staked(bets, stakes)
    both = [b for b in bets if b["otherOdds"]]
    order = lambda b: (b["startTime"], b["matchKey"], b["stat"])  # noqa: E731
    settled = sorted((b for b in bets if b["profit"] is not None), key=order, reverse=True)
    pending = sorted((b for b in bets if b["profit"] is None), key=order)
    rows = settled if status == "settled" else pending if status == "pending" else pending + settled
    limit = max(1, min(limit, MAX_LIMIT))
    return {"generatedAt": _iso(now), "needed": NEEDED, "matches": len({t["match_key"] for t in tips}), "summary": _summary(bets),
            "late": {"bets": sum(b["placedLate"] for b in bets), "settled": sum(b["placedLate"] for b in settled)},
            "books": {name: _summary([b for b in bets if b["book"] == name]) for name in ("unibet", "bet365")},
            "sameBets": {"best": _summary(both), "other": _summary([_at_the_other(b) for b in both]),
                         "gain": mean(b["odds"] / b["otherOdds"] - 1 for b in both) if both else None},
            "curve": _curve(settled), "counts": {"pending": len(pending), "settled": len(settled)}, "bets": rows[:limit], "hasMore": len(rows) > limit, **staking}
