"""The Backtest tab: every line bet365 and Unibet have on a match, and our chance on each. Standard library only, and only reads.

bet365's lines and what the models need come from odds/backtest_lines.py. Which model is used is decided in ev_model/backtest_models.py.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from ullebets_v2.ev_model import average_model, backtest_models
from ullebets_v2.ev_model.count_bet_rules import AVERAGE, LAST
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.storage.collections import BACKTEST_LINES, COUNT_MODELS, COUNT_TIPS

CLIP = 1e-6
SCOPES = {"total": "all", "all": "all", "home": "home", "away": "away"}


def _average(database: Any, match_key: str, clock: float, reference: datetime) -> dict | None:
    """What 218 had stored about the match."""
    model = database[COUNT_MODELS].find_one({"version": AVERAGE, "cutoff": {"$lte": clock, "$gte": clock - average_model.MODEL_AGE}},
                                            {"version": 1, "cutoff": 1, "stats": 1, f"matches.{match_key}": 1}, sort=[("_id", -1)])
    saved = (model or {}).get("matches", {}).get(match_key)
    return {"match": saved, "stats": model["stats"]} if saved and average_model.current(model, reference) else None


def _iso(value: Any) -> str | None:
    return value.isoformat() if isinstance(value, datetime) else None


def current_offers(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Unibet's lines from the newest capture. A line it has withdrawn keeps its old price in the collection."""
    when = lambda row: value if (value := row.get("updated_at")) is None or value.tzinfo else value.replace(tzinfo=UTC)  # noqa: E731
    seen = [at for row in rows if (at := when(row))]
    if not seen:
        return rows
    newest = max(seen) - timedelta(minutes=10)
    return [row for row in rows if (when(row) or newest) >= newest]


def read_backtest(database: Any, match_key: str, offers: list[dict], now: datetime, kickoff: datetime | None, kept: dict | None = None) -> dict[str, Any] | None:
    """parts: one for each statistic, period and team, with the lines of both bookmakers. offers: Unibet's current lines. kept: the match's own document, when it is at hand."""
    if kickoff is None:
        return None
    reference = min(now, kickoff)
    kept = kept or database[BACKTEST_LINES].find_one({"_id": match_key}) or {}
    books: dict[str, dict] = {"bet365": {}, "unibet": {}}
    read_at = {}
    for part in kept.get("bet365") or []:
        key = part["stat"], part["period"], part["scope"]
        books["bet365"][key], read_at[key] = [dict(line=line, over=o, under=u) for line, o, u in part["rows"]], _iso(part["at"])
    for offer in offers:
        if offer.get("line") is not None and offer.get("scope") in SCOPES and (offer.get("over_odds") or offer.get("under_odds")):
            books["unibet"].setdefault((offer.get("stat_key"), offer.get("period"), SCOPES[offer["scope"]]), []).append(
                dict(line=offer["line"], over=offer.get("over_odds"), under=offer.get("under_odds"), offerKey=offer.get("offer_key"), eventId=offer.get("event_id")))
    if not books["bet365"] and not books["unibet"]:
        return None
    average = _average(database, match_key, reference.timestamp(), reference)
    tip = database[COUNT_TIPS].find_one({"version": AVERAGE, "match_key": match_key, "goals": {"$ne": None}}, {"goals": 1}, sort=[("observed_at", -1)]) if average else None
    goals = (tip["goals"]["home"], tip["goals"]["away"]) if tip else kept.get("goals")
    minutes = (kickoff - reference).total_seconds() / 60
    sharp = {(scope, line): {"over": o, "under": u} for scope, line, o, u in kept.get("pinnacle") or []}
    models = backtest_models.expected(books, average, goals, kept.get("ours") or {}, sharp, minutes / 60, "last" if minutes <= LAST[1] else "first", kept.get("goals"))
    parts = []
    for key in sorted({*books["bet365"], *books["unibet"]}, key=str):
        found, lines = models.get(key), {}
        for book, ladders in books.items():
            for row in ladders.get(key) or []:
                lines.setdefault(row["line"], {})[book] = {name: value for name, value in row.items() if name != "line"}
        parts.append({
            "statKey": key[0], "period": key[1], "scope": "total" if key[2] == "all" else key[2], "bet365At": read_at.get(key),
            "model": found and found["model"], "expected": found and found["mean"], "least": found and found["least"],
            "lines": [{"line": line, "chance": min(1 - CLIP, max(CLIP, over(line, found["mean"], found["spread"]))) if found and line % 1 == .5 else None, **sold} for line, sold in sorted(lines.items())],
        })
    return {"builtAt": _iso(kept.get("made_at")), "parts": parts}
