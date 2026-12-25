"""Every line 218 found worth playing, not only the best one it bet on. Nothing here is stored or bet: the odds and chances
come from the stored decision, and the count from the grading of the same decision."""
from __future__ import annotations

from datetime import UTC, datetime
from statistics import mean
from typing import Any

from ullebets_v2.ev_model.average_model import ODDS, plus_lines
from ullebets_v2.ev_model.count_bet_rules import AVERAGE, final_decisions, grade
from ullebets_v2.read_api.count_bets import MAX_LIMIT, _at, _bet, _iso, _summary
from ullebets_v2.storage.collections import COUNT_RESULTS, COUNT_TIPS

SPANS = {"low": (ODDS[0], 2), "middle": (2, 3), "high": (3, ODDS[1])}


def span(odds: float) -> str:
    return "low" if odds < SPANS["low"][1] else "middle" if odds < SPANS["middle"][1] else "high"


def _lines(tip, result, now):
    bet, rows = tip["bet"], []
    for option in plus_lines(tip["stat_key"], tip["quotes"]):
        main = (option["scope"], option["line"]) == (bet["scope"], bet["line"])
        graded = result and {**grade(option, result["counts"][option["scope"]]), "closing_odds": result.get("closing_odds") if main else None}
        row = _bet({**tip, "bet": {**option, "safe_ev": None}}, graded, now)
        rows.append({**row, "id": f"{tip['_id']}:{option['scope']}:{option['line']}", "main": main, "span": span(option["odds"])})
    return rows


def _group(lines):
    """Lines in one match win and lose together, so the number of matches says more than the number of lines."""
    settled = [r for r in lines if r["profit"] is not None]
    return {**_summary(lines), "matches": len({r["matchKey"] for r in settled}), "chance": mean(r["probability"] for r in settled) if settled else None}


def read_plus_lines(database: Any, *, stat: str | None = None, stage: str | None = None, odds: str | None = None, status: str | None = None,
                    limit: int = 50, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    # A decision has a bet exactly when at least one line is worth playing.
    tips = [t for t in final_decisions(list(database[COUNT_TIPS].find({"version": AVERAGE, "bet": {"$ne": None}}))) if t.get("bet")]
    results = {r["_id"]: r for r in database[COUNT_RESULTS].find({"version": AVERAGE})}
    lines = [r for t in tips if stat is None or t["stat_key"] == stat for r in _lines(t, results.get(t["_id"]), now) if _at(r, stage)]
    chosen = [r for r in lines if odds is None or r["span"] == odds]
    # Best value first within a match, newest odds first.
    chosen.sort(key=lambda r: (r["minutesBefore"], -r["ev"], r["id"]))
    pending = sorted((r for r in chosen if r["profit"] is None), key=lambda r: (r["startTime"], r["matchKey"]))
    settled = sorted((r for r in chosen if r["profit"] is not None), key=lambda r: (r["startTime"], r["matchKey"]), reverse=True)
    rows, limit = settled if status == "settled" else pending, max(1, min(limit, MAX_LIMIT))
    return {"generatedAt": _iso(now), "all": _group(lines), "main": _group([r for r in lines if r["main"]]),
            "spans": {name: _group([r for r in lines if r["span"] == name]) for name in SPANS},
            "counts": {"pending": len(pending), "settled": len(settled)}, "lines": rows[:limit], "hasMore": len(rows) > limit}
