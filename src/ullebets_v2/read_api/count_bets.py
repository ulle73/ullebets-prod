"""Paper bets from the count model, for the bets page and the model page."""
from __future__ import annotations

from datetime import UTC, datetime
from math import sqrt
from statistics import mean, stdev
from typing import Any

from ullebets_v2.ev_model.count_bet_rules import STAGES, VERSION, final_decisions
from ullebets_v2.storage.collections import COUNT_MODELS, COUNT_RESULTS, COUNT_TIPS

STATS = ("totalShots", "shotsOnGoal", "cornerKicks")
MAX_LIMIT = 200
MIN_INTERVAL = 30
MAX_POINTS = 120


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _iso(value: datetime) -> str:
    return _utc(value).isoformat().replace("+00:00", "Z")


def _bet(tip, result, now):
    bet, start, observed = tip["bet"], _utc(tip["match_start_time"]), _utc(tip["observed_at"])
    minutes = (start - observed).total_seconds() / 60
    status = ("won" if result["won"] else "lost") if result else "waiting" if start <= now else "open"
    return {
        "id": tip["_id"], "matchKey": tip["match_key"], "homeTeamName": tip["home_team_name"], "awayTeamName": tip["away_team_name"],
        "homeTeamKey": tip.get("home_team_key"), "awayTeamKey": tip.get("away_team_key"), "leagueName": tip.get("league_name"), "startTime": _iso(start), "stat": tip["stat_key"], "stage": tip["stage"],
        "scope": bet["scope"], "side": bet["side"], "line": bet["line"], "odds": bet["odds"], "probability": bet["probability"],
        "ev": bet["ev"], "expected": bet["expected"], "marketExpected": bet["market_expected"],
        "placedAt": _iso(tip["created_at"]), "minutesBefore": round(minutes), "status": status,
        # A later capture before kickoff can still replace a last price taken this early.
        "preliminary": tip["stage"] == "last" and status == "open" and minutes > 15,
        "actual": result["actual"] if result else None, "profit": result["profit"] if result else None,
        "closingOdds": result.get("closing_odds") if result else None,
    }


def _summary(bets):
    settled = [b for b in bets if b["profit"] is not None]
    profits = [b["profit"] for b in settled]
    spread = 1.96 * stdev(profits) / sqrt(len(profits)) if len(profits) >= MIN_INTERVAL else None
    average = mean(profits) if profits else None
    closed = [b["odds"] / b["closingOdds"] - 1 for b in settled if b["closingOdds"]]
    return {
        "closed": len(closed), "beatClose": sum(x > 0 for x in closed), "closeGain": mean(closed) if closed else None,
        "bets": len(bets), "settled": len(settled), "won": sum(b["status"] == "won" for b in settled),
        "expectedEv": mean(b["ev"] for b in settled) if settled else None, "roi": average, "profit": sum(profits) if profits else None,
        "low": average - spread if spread is not None else None, "high": average + spread if spread is not None else None,
    }


def _curve(settled):
    """Running result and running expected value in units, oldest bet first."""
    points, profit, expected = [], 0.0, 0.0
    for bet in sorted(settled, key=lambda b: (b["startTime"], b["id"])):
        profit, expected = profit + bet["profit"], expected + bet["ev"]
        points.append({"at": bet["startTime"], "profit": round(profit, 2), "expected": round(expected, 2)})
    step = -(-len(points) // MAX_POINTS) or 1
    return points[::-step][::-1]


def read_count_bets(database: Any, *, stat: str | None = None, stage: str | None = None, match_key: str | None = None, status: str | None = None,
                    limit: int = 50, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    tips = final_decisions(list(database[COUNT_TIPS].find({"version": VERSION}, {"quotes": 0})))
    results = {r["_id"]: r for r in database[COUNT_RESULTS].find({"version": VERSION}, {"counts": 0})}
    bets = [_bet(t, results.get(t["_id"]), now) for t in tips if t.get("bet")]
    model = database[COUNT_MODELS].find_one({"_id": {"$gte": f"{VERSION}:", "$lt": f"{VERSION};"}},
                                            {"cutoff": 1, "fitted_at": 1, "stats": 1}, sort=[("_id", -1)])
    cells = []
    for s in STATS:
        for name in STAGES:
            learned = ((model or {}).get("stats") or {}).get(s, {}).get("stages", {}).get(name)
            cells.append({"stat": s, "stage": name, **_summary([b for b in bets if b["stat"] == s and b["stage"] == name]),
                          "weight": learned["blend"][3] if learned else None, "trainedMatches": learned["matches"] if learned else None})
    chosen = [b for b in bets if (stat is None or b["stat"] == stat) and (stage is None or b["stage"] == stage)
              and (match_key is None or b["matchKey"] == match_key)]
    summary = _summary(chosen)
    settled = [b for b in chosen if b["profit"] is not None]
    pending = [b for b in chosen if b["profit"] is None]
    settled.sort(key=lambda b: (b["startTime"], b["id"]), reverse=True)
    pending.sort(key=lambda b: (b["startTime"], b["id"]))
    rows = settled if status == "settled" else pending if status == "pending" else pending + settled
    limit = max(1, min(limit, MAX_LIMIT))
    return {"generatedAt": _iso(now), "model": {"trainedAt": _iso(model["fitted_at"])} if model else None,
            "summary": summary, "curve": _curve(settled), "counts": {"pending": len(pending), "settled": len(settled)}, "cells": cells,
            "bets": rows[:limit], "hasMore": len(rows) > limit}
