"""Paper bets of 218 told about the weather and new coaches, beside 218 on the same matches and odds. Never added to the bets of 218."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ullebets_v2.ev_model.conditions_model import NEEDED, STATS, nearer, verdict
from ullebets_v2.ev_model.count_bet_rules import grade
from ullebets_v2.read_api.count_bets import MAX_LIMIT, _bet, _curve, _iso, _summary, staked
from ullebets_v2.storage.collections import CONDITIONS_RESULTS, CONDITIONS_TIPS


def _shown(tip: dict, result: dict | None, now: datetime) -> dict:
    weather, late = tip["weather"], bool(tip["placed_late"])
    new = {side: c and {"name": c["name"], "matches": c["matches"]} for side, c in tip["coach"]["new"].items()}
    # A bet on older odds is shown with the time of the odds, and says that it was added afterwards.
    return {**_bet({**tip, "created_at": tip["observed_at"]} if late else tip, result, now), "book": tip["bet"]["book"], "placedLate": late, "same218": tip["same_218"],
            "weather": {"wind": weather["wind"], "rain": weather["rain"], "change": weather["factor"] - 1},
            "coach": {"change": {side: f - 1 for side, f in tip["coach"]["factor"].items()}, **new}}


def _without(tip: dict, result: dict | None, now: datetime) -> dict:
    """The bet of 218 on the same odds, graded with the same counts. Its last price is not looked up."""
    bet = tip["bet_218"]
    return _bet({**tip, "bet": bet}, grade(bet, result["counts"][bet["scope"]]) if result else None, now)


def read_conditions_bets(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, stakes: str | None = None, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    results = {r["_id"]: r for r in database[CONDITIONS_RESULTS].find({})}
    everything = list(database[CONDITIONS_TIPS].find({}, {"quotes": 0}))
    tips = [t for t in everything if stat is None or t["stat_key"] == stat]
    bets = [_shown(t, results.get(t["_id"]), now) for t in tips if t.get("bet")]
    bets, staking = staked(bets, stakes)
    order = lambda b: (b["startTime"], b["matchKey"], b["stat"])  # noqa: E731
    settled = sorted((b for b in bets if b["profit"] is not None), key=order, reverse=True)
    pending = sorted((b for b in bets if b["profit"] is None), key=order)
    rows = settled if status == "settled" else pending if status == "pending" else pending + settled
    limit = max(1, min(limit, MAX_LIMIT))
    known = {s: verdict([nearer(t, results[t["_id"]]["counts"]) for t in everything if t["stat_key"] == s and t["_id"] in results]) for s in STATS}
    return {"generatedAt": _iso(now), "needed": NEEDED, "matches": len({t["match_key"] for t in tips}), "newCoaches": len({t["match_key"] for t in tips if any(t["coach"]["new"].values())}),
            "summary": _summary(bets), "with218": _summary(staked([_without(t, results.get(t["_id"]), now) for t in tips if t.get("bet_218")], stakes)[0]),
            "late": {"bets": sum(b["placedLate"] for b in bets), "settled": sum(b["placedLate"] for b in settled)},
            "nearer": [{"stat": s, "matches": v["matches"], "better": v["better"]} for s, v in known.items()],
            "curve": _curve(settled), "counts": {"pending": len(pending), "settled": len(settled)}, "bets": rows[:limit], "hasMore": len(rows) > limit, **staking}
