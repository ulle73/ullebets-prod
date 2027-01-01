"""Paper bets from the count model, for the bets page and the model page."""
from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from math import sqrt
from statistics import mean
from typing import Any

from ullebets_v2.ev_model import stake_rules
from ullebets_v2.ev_model.average_model import safe_ev
from ullebets_v2.ev_model.bet365_model import VERSION as AT_BET365
from ullebets_v2.ev_model.count_bet_rules import AVERAGE, MODELS, STAGES, VERSION, final_decisions, weights, window
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.storage.collections import COUNT_MODELS, COUNT_PROOFS, COUNT_RESULTS, COUNT_TIPS

STATS = ("totalShots", "shotsOnGoal", "cornerKicks")
MAX_LIMIT = 200
MIN_INTERVAL = 30
MAX_POINTS = 120
NEAR_CLOSE = .03  # the same as in frontend/src/domain/count-bets.ts
MAX_CLOSING = 200  # of the waiting tips and of the graded ones, each


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _iso(value: datetime) -> str:
    return _utc(value).isoformat().replace("+00:00", "Z")


def _safe_ev(tip):
    """What a bet of 218 is worth if we are only three quarters right. The first bets were stored without it, but the spread follows from their chance."""
    bet = tip["bet"]
    if tip["version"] not in (AVERAGE, AT_BET365) or "safe_ev" in bet:
        return bet.get("safe_ev")
    chance = 1 - bet["probability"] if bet["side"] == "under" else bet["probability"]
    spread = min((1 + i / 200 for i in range(301)), key=lambda s: abs(over(bet["line"], bet["expected"], s) - chance))
    return safe_ev(bet, spread)


def _bet(tip, result, now):
    bet, start, observed = tip["bet"], _utc(tip["match_start_time"]), _utc(tip["observed_at"])
    minutes = (start - observed).total_seconds() / 60
    status = ("won" if result["won"] else "lost") if result else "waiting" if start <= now else "open"
    return {
        "id": tip["_id"], "model": tip["version"], "matchKey": tip["match_key"], "homeTeamName": tip["home_team_name"], "awayTeamName": tip["away_team_name"],
        "homeTeamKey": tip.get("home_team_key"), "awayTeamKey": tip.get("away_team_key"), "leagueName": tip.get("league_name"), "startTime": _iso(start), "stat": tip["stat_key"], "stage": tip["stage"],
        "scope": bet["scope"], "side": bet["side"], "line": bet["line"], "odds": bet["odds"], "probability": bet["probability"],
        "ev": bet["ev"], "safeEv": _safe_ev(tip), "expected": bet["expected"], "marketExpected": bet["market_expected"],
        "placedAt": _iso(tip["created_at"]), "minutesBefore": round(minutes), "window": window(minutes), "status": status,
        "actual": result["actual"] if result else None, "profit": result["profit"] if result else None,
        "closingOdds": result.get("closing_odds") if result else None,
        # bet365 had moved its line, so this is worked out from the new one. It is not counted among the last odds we beat.
        "closingMoved": {k: moved[k] for k in ("line", "odds")} if (moved := (result or {}).get("closing_moved")) else None,
    }


def _closing_tip(tip, result, now):
    """One tip from the model that only guesses which odds will fall before kickoff."""
    pick, start = tip["closing_tip"], _utc(tip["match_start_time"])
    graded = (result or {}).get("closing_tip")
    closing = graded["closing_odds"] if graded else None
    status = "open" if start > now else "waiting" if not graded else "missing" if not closing else (
        "beat" if pick["odds"] > closing else "worse" if pick["odds"] < closing else "same")
    return {
        "id": tip["_id"], "matchKey": tip["match_key"], "homeTeamName": tip["home_team_name"], "awayTeamName": tip["away_team_name"],
        "startTime": _iso(start), "stat": tip["stat_key"], "scope": pick["scope"], "side": pick["side"], "line": pick["line"], "odds": pick["odds"], "move": pick.get("move"),
        "minutesBefore": round((start - _utc(tip["observed_at"])).total_seconds() / 60), "status": status, "closingOdds": closing,
        "profit": graded["profit"] if graded else None,
    }


def _closing(tips, results, stat, now):
    """How often the closing model got better odds than the last ones. Not a bet with expected profit."""
    rows = [_closing_tip(t, results.get(t["_id"]), now) for t in tips if t.get("closing_tip")]
    stats = []
    for s in STATS:
        part = [r for r in rows if r["stat"] == s]
        gains = [r["odds"] / r["closingOdds"] - 1 for r in part if r["closingOdds"]]
        profits = [r["profit"] for r in part if r["profit"] is not None]
        stats.append({"stat": s, "tips": len(part), "pending": sum(r["status"] in ("open", "waiting") for r in part),
                      **{k: sum(r["status"] == k for r in part) for k in ("beat", "same", "worse", "missing")},
                      "gain": mean(gains) if gains else None, "roi": mean(profits) if profits else None})
    chosen = [r for r in rows if stat is None or r["stat"] == stat]
    done = sorted((r for r in chosen if r["status"] not in ("open", "waiting")), key=lambda r: (r["startTime"], r["id"]), reverse=True)
    pending = sorted((r for r in chosen if r["status"] in ("open", "waiting")), key=lambda r: (r["startTime"], r["id"]))
    total, curve = 0.0, []
    for r in reversed(done):  # every graded tip, before the list is cut
        if r["closingOdds"]:
            total += r["odds"] / r["closingOdds"] - 1
            curve.append({"at": r["startTime"], "total": round(total, 4)})
    # Cut one by one: many waiting tips must not push the graded ones out.
    return {"stats": stats, "curve": {"stat": stat, "points": curve}, "tips": pending[:MAX_CLOSING] + done[:MAX_CLOSING]}


def _at(bet, stage):
    """The first price also counts in its own time window. The last price is a decision of its own."""
    if stage is None:
        return bet["stage"] == "last" or bet["window"] != "last"
    return bet["stage"] == stage if stage in ("first", "last") else bet["window"] == stage


def is_safe(bet):
    """Only the bets of 218 have the label. A bet without it is not a safe one."""
    return (bet["safeEv"] or 0) > 0


def _once(bets):
    """The first bet on each match and statistic, so that one opinion held at several times counts as one bet."""
    first = {}
    for bet in sorted(bets, key=lambda b: (-b["minutesBefore"], b["placedAt"], b["id"])):
        first.setdefault((bet["model"], bet["matchKey"], bet["stat"]), bet)
    return list(first.values())


def _spread(settled, average):
    """Bets on the same match win and lose together, so the match is the unit."""
    matches = defaultdict(float)
    for b in settled:
        matches[b["matchKey"]] += b["profit"] - average
    n = len(matches)
    return 1.96 * sqrt(n / (n - 1) * sum(x * x for x in matches.values())) / len(settled) if n >= MIN_INTERVAL else None


def _close_split(gains):
    """How our odds stood against the last ones. Within NEAR_CLOSE is one or two steps in the bookmaker's own list of odds, so it says little either way."""
    return {"better": sum(x > NEAR_CLOSE for x in gains), "near": sum(x != 0 and abs(x) <= NEAR_CLOSE for x in gains),
            "same": sum(x == 0 for x in gains), "worse": sum(x < -NEAR_CLOSE for x in gains)}


def staked(bets, rule):
    """The same bets with the stakes of a rule in stake_rules.py, and what to add to the answer. Nothing changes without one. profit holds the stake."""
    if rule not in stake_rules.RULES:
        return bets, {}
    times = [datetime.fromisoformat(b["startTime"]) for b in bets]
    flat = [b["flat"] if "flat" in b else b["profit"] for b in bets]
    sizes, found = stake_rules.staked([dict(start=t, seen=t - timedelta(minutes=b["minutesBefore"]), odds=b["odds"], ev=b["ev"], profit=p) for b, t, p in zip(bets, times, flat)], rule)
    return [{**b, "stake": size, "profit": None if p is None else size * p} for b, size, p in zip(bets, sizes, flat)], {"staking": {**found, "broke": found["broke"] and _iso(found["broke"])}}


def _per_stake(settled, interval):
    """What a summary says per unit staked. profit holds the stake already. How our odds stood against the last ones is about the odds, so only the sum counts the stakes."""
    total, roi, error = stake_rules.per_unit([(b["matchKey"], b["stake"], b["profit"]) for b in settled])
    spread = 1.96 * error if interval and error is not None else None
    return {"staked": total, "roi": roi, "expectedEv": sum(b["stake"] * b["ev"] for b in settled) / total if total else None,
            "low": None if spread is None else roi - spread, "high": None if spread is None else roi + spread,
            "closeTotal": sum(b["stake"] * (b["odds"] / b["closingOdds"] - 1) for b in settled if b["closingOdds"])}


def _summary(bets):
    settled = [b for b in bets if b["profit"] is not None]
    profits = [b["profit"] for b in settled]
    average = mean(profits) if profits else None
    spread = _spread(settled, average) if profits else None
    closed = [b["odds"] / b["closingOdds"] - 1 for b in settled if b["closingOdds"]]
    found = {
        "closed": len(closed), "beatClose": sum(x > 0 for x in closed), "closeGain": mean(closed) if closed else None, "closeSplit": _close_split(closed),
        "bets": len(bets), "settled": len(settled), "won": sum(b["status"] == "won" for b in settled),
        "expectedEv": mean(b["ev"] for b in settled) if settled else None, "roi": average, "profit": sum(profits) if profits else None,
        "low": average - spread if spread is not None else None, "high": average + spread if spread is not None else None,
    }
    return {**found, **_per_stake(settled, spread is not None)} if settled and "stake" in settled[0] else found


def _curve(settled):
    """Running result, running expected value and how much more our odds paid than the last ones, in units, oldest bet first. A bet without last odds adds nothing to the third.
    A bet with a stake of its own has it in the profit already."""
    points, profit, expected, closing = [], 0.0, 0.0, 0.0
    for bet in sorted(settled, key=lambda b: (b["startTime"], b["id"])):
        stake = bet.get("stake", 1)
        profit, expected = profit + bet["profit"], expected + stake * bet["ev"]
        closing += stake * (bet["odds"] / bet["closingOdds"] - 1) if bet["closingOdds"] else 0
        points.append({"at": bet["startTime"], "profit": round(profit, 2), "expected": round(expected, 2), "closing": round(closing, 2)})
    step = -(-len(points) // MAX_POINTS) or 1
    return points[::-step][::-1]


def _weight(learned, version):
    """How much the model goes on our own statistics. 218 starts at half and learns the difference."""
    return .5 + learned["weight"] if version == AVERAGE else learned["blend"][3]


def _comparison(tips, results, now):
    """Both models on the prices both have judged, so neither gets easier matches."""
    judged = {v: {(t["match_key"], t["stat_key"], t["stage"]): t for t in tips if t["version"] == v} for v in MODELS}
    shared = set.intersection(*(set(rows) for rows in judged.values()))
    rows = {v: [_bet(t, results.get(t["_id"]), now) for k, t in judged[v].items() if k in shared and t.get("bet")] for v in MODELS}
    return {"matches": len({k[0] for k in shared}), "prices": len(shared),
            "models": [{"model": v, **_summary([b for b in rows[v] if _at(b, None)])} for v in MODELS]}


def _strength(tips, results, now):
    """Do the bets of 218 that stand a quarter of error do better than those that do not? Every bet counts, whatever the page shows."""
    bets = [_bet(t, results.get(t["_id"]), now) for t in tips if t["version"] == AVERAGE and t.get("bet")]
    return {name: _summary([b for b in bets if _at(b, None) and (b["safeEv"] > 0) == safe]) for name, safe in (("safe", True), ("weak", False))}


def _proof(database):
    """The latest count of whether 218 knows something the price does not, from scripts/forward_v2/measure_proof.py."""
    row = database[COUNT_PROOFS].find_one({"_id": {"$gte": f"{AVERAGE}:", "$lt": f"{AVERAGE};"}}, sort=[("_id", -1)])
    if row is None:
        return None
    part = lambda p: {k: p[k] for k in ("matches", "amount", "highest")}
    move = row["move"]
    return {"measuredAt": _iso(row["measured_at"]), "begin": _iso(row["begin"]), "limit": row["limit"], "results": part(row["results"]),
            "move": {**part(move), "alarm": move["alarm"] > move["alarm_limit"]}}


def read_count_bets(database: Any, *, stat: str | None = None, stage: str | None = None, match_key: str | None = None, status: str | None = None,
                    model: str | None = None, safe: bool = False, once: bool = False, limit: int = 50,
                    stakes: str | None = None, now: datetime | None = None) -> dict[str, Any]:
    """safe keeps the bets labelled as such. once keeps the first bet on each match and statistic, among those that are left."""
    now, version = now or datetime.now(UTC), model if model in MODELS else VERSION
    everything = final_decisions(list(database[COUNT_TIPS].find({"version": {"$in": list(MODELS)}}, {"quotes": 0})))
    results = {r["_id"]: r for r in database[COUNT_RESULTS].find({"version": {"$in": list(MODELS)}}, {"counts": 0})}
    tips = everything if model == "all" else [t for t in everything if t["version"] == version]
    bets = [_bet(t, results.get(t["_id"]), now) for t in tips if t.get("bet")]
    if safe:
        bets = [b for b in bets if is_safe(b)]
    trained = database[COUNT_MODELS].find_one({"_id": {"$gte": f"{version}:", "$lt": f"{version};"}},
                                            {"cutoff": 1, "fitted_at": 1, "stats": 1}, sort=[("_id", -1)])
    cells = []
    for s in STATS:
        for name in STAGES:
            learned = ((trained or {}).get("stats") or {}).get(s, {}).get("stages", {}).get(weights(name))
            cells.append({"stat": s, "stage": name, **_summary([b for b in bets if b["stat"] == s and _at(b, name)]),
                          "weight": _weight(learned, version) if learned else None, "trainedMatches": learned["matches"] if learned else None})
    chosen = [b for b in bets if (stat is None or b["stat"] == stat) and _at(b, stage)
              and (match_key is None or b["matchKey"] == match_key)]
    if once:
        chosen = _once(chosen)
    chosen, staking = staked(chosen, stakes)
    summary = _summary(chosen)
    settled = [b for b in chosen if b["profit"] is not None]
    pending = [b for b in chosen if b["profit"] is None]
    settled.sort(key=lambda b: (b["startTime"], b["matchKey"], b["stat"], b["placedAt"]), reverse=True)
    pending.sort(key=lambda b: (b["startTime"], b["matchKey"], b["stat"], b["placedAt"]))
    rows = settled if status == "settled" else pending if status == "pending" else pending + settled
    limit = max(1, min(limit, MAX_LIMIT))
    return {"generatedAt": _iso(now), "model": {"trainedAt": _iso(trained["fitted_at"])} if trained else None,
            "summary": summary, "curve": _curve(settled), "counts": {"pending": len(pending), "settled": len(settled)}, "cells": cells,
            "comparison": _comparison(everything, results, now), "proof": _proof(database), "strength": _strength(everything, results, now),
            "closing": _closing([t for t in everything if t["version"] == VERSION], results, stat, now), "bets": rows[:limit], "hasMore": len(rows) > limit, **staking}
