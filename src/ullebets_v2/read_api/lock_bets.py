"""Paper bets of the lock model: every first bet, with the lock when there is one. Never added to the bets of 218."""
from __future__ import annotations

from datetime import UTC, datetime
from statistics import mean
from typing import Any

from ullebets_v2.ev_model.lock_model import NEEDED, OTHER, needed_odds
from ullebets_v2.read_api.count_bets import MAX_LIMIT, _bet, _curve, _iso, _summary, staked, _utc
from ullebets_v2.storage.collections import LOCK_FINDS, LOCK_RESULTS, LOCK_TIPS


def _shown(tip: dict, lock: dict | None, result: dict | None, now: datetime) -> dict:
    late, bet, start = bool(tip["placed_late"]), tip["bet"], _utc(tip["match_start_time"])
    if result:
        lock, result = result["lock"], {**result, "won": result["profit"] > 0}
    # A bet on older odds is shown with the time of the odds, and says that it was added afterwards.
    row = _bet({**tip, "created_at": tip["observed_at"]} if late else tip, result, now)
    return {**row, "book": bet["book"], "placedLate": late, "alone": result["alone"] if result else None,
            "needs": None if lock or result else {"side": OTHER[bet["side"]], "odds": needed_odds(bet["odds"])},
            "lock": lock and {**{k: lock[k] for k in ("book", "side", "line", "odds", "stake", "profit")}, "minutesBefore": round((start - _utc(lock["at"])).total_seconds() / 60)}}


def _alone(bet: dict) -> dict:
    """The same bet as if it had never been locked."""
    return bet if bet["alone"] is None else {**bet, "profit": bet["alone"], "status": "won" if bet["alone"] > 0 else "lost"}


def _scaled(bet: dict) -> dict:
    """The stake is on the first bet, and the lock follows it."""
    lock, size = bet["lock"], bet["stake"]
    return {**bet, "alone": None if bet["alone"] is None else size * bet["alone"], "lock": lock and {**lock, "stake": size * lock["stake"], "profit": size * lock["profit"]}}


def read_lock_bets(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, stakes: str | None = None, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    results = {r["_id"]: r for r in database[LOCK_RESULTS].find({})}
    finds = {r["_id"]: r["lock"] for r in database[LOCK_FINDS].find({})}
    tips = [t for t in database[LOCK_TIPS].find({}) if stat is None or t["stat_key"] == stat]
    bets = [_shown(t, finds.get(t["_id"]), results.get(t["_id"]), now) for t in tips]
    bets, staking = staked(bets, stakes)
    if staking:
        bets = [_scaled(b) for b in bets]
    order = lambda b: (b["startTime"], b["matchKey"], b["stat"])  # noqa: E731
    settled = sorted((b for b in bets if b["profit"] is not None), key=order, reverse=True)
    pending = sorted((b for b in bets if b["profit"] is None), key=order)
    rows = settled if status == "settled" else pending if status == "pending" else pending + settled
    limit = max(1, min(limit, MAX_LIMIT))
    known = [r for t in tips if (r := results.get(t["_id"])) and r["worth"] is not None]
    locked = [b for b in bets if b["lock"]]
    return {"generatedAt": _iso(now), "needed": NEEDED, "summary": _summary(bets), "alone": _summary([_alone(b) for b in bets]),
            "split": {"locked": _summary(locked), "unlocked": _summary([b for b in bets if not b["lock"]])},
            "locked": {"bets": len(locked), "settled": sum(b["profit"] is not None for b in locked), "profit": mean(b["lock"]["profit"] for b in locked) if locked else None},
            "late": {"bets": sum(b["placedLate"] for b in bets), "settled": sum(b["placedLate"] for b in settled)},
            "worth": {"bets": len(known), "locked": mean(r["lock"]["profit"] if r["lock"] else r["worth"] for r in known) if known else None, "alone": mean(r["worth"] for r in known) if known else None},
            "curve": _curve(settled), "counts": {"pending": len(pending), "settled": len(settled)}, "bets": rows[:limit], "hasMore": len(rows) > limit, **staking}
