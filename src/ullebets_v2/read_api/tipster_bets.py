"""Paper bets by the copy of a tipster, and how its four tests stand. The rules are in ev_model/tipster_copy_model.py. Never added to the bets of 218."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ullebets_v2.ev_model import tipster_copy_model as tm
from ullebets_v2.ev_model.count_bet_rules import grade
from ullebets_v2.read_api.count_bets import MAX_LIMIT, _bet, _curve, _iso, _summary, staked, _utc
from ullebets_v2.storage.collections import TIPSTER_RESULTS, TIPSTER_TIPS


def _row(tip: dict, result: dict | None, now: datetime) -> dict:
    row = {k: v for k, v in _bet(tip, result, now).items() if k not in ("model", "safeEv")}
    return {**row, "book": tip["bet"]["book"], "tests": tip["tests"], "placedLate": tip["placed_late"]}


def _compared(tip: dict, result: dict | None, now: datetime) -> dict:
    """The side the copy likes on a line, whether it was worth a bet or not. The tests are read against these."""
    if result:
        result = {**result, **grade(tip["look"], result["counts"][tip["look"]["scope"]])}
    return _row({**tip, "bet": tip["look"]}, result, now)


def _verdict(bets: list[dict], needed: int) -> dict:
    return tm.verdict([dict(match=b["matchKey"], start=b["startTime"], id=b["id"], profit=b["profit"]) for b in bets if b["profit"] is not None], needed)


def read_tipster_bets(database: Any, *, stat: str | None = None, test: str | None = None, status: str | None = None, limit: int = 50, stakes: str | None = None, now: datetime | None = None) -> dict[str, Any]:
    """test: the bets of one test. The tests themselves are always about all of their bets."""
    now = now or datetime.now(UTC)
    results = {r["_id"]: r for r in database[TIPSTER_RESULTS].find({})}
    tips = [t for t in database[TIPSTER_TIPS].find({}) if _utc(t["match_start_time"]) >= tm.FROM]
    every = [_row(t, results.get(t["_id"]), now) for t in tips if t["bet"]]
    bets = [b for b in every if stat in (None, b["stat"]) and (test not in tm.TESTS or test in b["tests"])]
    bets, staking = staked(bets, stakes)
    order = lambda b: (b["startTime"], b["matchKey"], b["stat"], b["scope"], b["book"])  # noqa: E731
    settled = sorted((b for b in bets if b["profit"] is not None), key=order, reverse=True)
    pending = sorted((b for b in bets if b["profit"] is None), key=order)
    rows = settled if status == "settled" else pending if status == "pending" else pending + settled
    limit = max(1, min(limit, MAX_LIMIT))
    tests = [dict(test=name, book=t.book, stat=t.stat, value=t.value, needed=t.needed, summary=_summary(part := [b for b in every if name in b["tests"]]), verdict=_verdict(part, t.needed)) for name, t in tm.TESTS.items()]
    return {"generatedAt": _iso(now), "begin": _iso(tm.FROM), "until": _iso(tm.UNTIL), "sure": tm.SURE, "summary": _summary(bets), "tests": tests,
            "all": _summary([_compared(t, results.get(t["_id"]), now) for t in tips if t["look"]["book"] == "bet365"]), "curve": _curve(settled),
            "counts": {"pending": len(pending), "settled": len(settled)}, "bets": rows[:limit], "hasMore": len(rows) > limit, **staking}
