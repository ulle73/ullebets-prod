"""Every paper model measured the same way. The figures show every graded bet, verdict and place only those from the common start. The rules are in ev_model/leaderboard_rules.py."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from ullebets_v2.ev_model import fresh_goals_model, stake_rules, value_stakes
from ullebets_v2.ev_model.count_bet_rules import AVERAGE, MODELS, VERSION
from ullebets_v2.ev_model.tipster_copy_model import TESTS as TIPSTER_TESTS
from ullebets_v2.ev_model.leaderboard_rules import BEGIN, LOOKS, PLACED, measured, order, verdict, worth
from ullebets_v2.read_api.agreement_bets import find_agreement
from ullebets_v2.read_api.count_bets import _iso, _safe_ev, _utc
from ullebets_v2.storage.collections import (
    BEST_PRICE_RESULTS, BEST_PRICE_TIPS, BET365_RESULTS, BET365_TIPS, CONDITIONS_RESULTS, CONDITIONS_TIPS, COUNT_RESULTS, COUNT_TIPS,
    FRESH_CORNER_RESULTS, FRESH_CORNER_TIPS, FRESH_GOAL_RESULTS, FRESH_GOAL_TIPS, ADAPTIVE_CORNER_RESULTS, ADAPTIVE_CORNER_TIPS, ASIAN_CORNER_RESULTS, ASIAN_CORNER_TIPS, CORNER_HALF_RESULTS, CORNER_HALF_TIPS, CORNER_LINE_RESULTS, CORNER_LINE_TIPS, DISAGREEMENT_RESULTS, DISAGREEMENT_TIPS, GOAL_RESULTS, GOAL_TIPS, LINEUP_RESULTS, LINEUP_TIPS, LOCK_RESULTS, LOCK_TIPS, PINNACLE_RESULTS, PINNACLE_TIPS, STANDING_RESULTS, STANDING_TIPS, STYLE_RESULTS, STYLE_TIPS,
    TEAM_CORNER_RESULTS, TEAM_CORNER_TIPS, TEAM_SHOT_RESULTS, TEAM_SHOT_TIPS, TEAM_TARGET_RESULTS, TEAM_TARGET_TIPS, TIPSTER_RESULTS, TIPSTER_TIPS,
)

BOOKS = ("unibet", "bet365")
# name -> decisions, results and the bookmaker of bets that do not name one
SOURCES = {
    AVERAGE: (COUNT_TIPS, COUNT_RESULTS, "unibet"), VERSION: (COUNT_TIPS, COUNT_RESULTS, "unibet"), "bet365": (BET365_TIPS, BET365_RESULTS, "bet365"),
    "bestPrice": (BEST_PRICE_TIPS, BEST_PRICE_RESULTS, None), "disagreement": (DISAGREEMENT_TIPS, DISAGREEMENT_RESULTS, None),
    "pinnacle": (PINNACLE_TIPS, PINNACLE_RESULTS, None), "lineups": (LINEUP_TIPS, LINEUP_RESULTS, "unibet"),
    "conditions": (CONDITIONS_TIPS, CONDITIONS_RESULTS, None), "locks": (LOCK_TIPS, LOCK_RESULTS, None), "standing": (STANDING_TIPS, STANDING_RESULTS, "bet365"),
    "style": (STYLE_TIPS, STYLE_RESULTS, "unibet"), "goals": (GOAL_TIPS, GOAL_RESULTS, "bet365"),
    "asianCorners": (ASIAN_CORNER_TIPS, ASIAN_CORNER_RESULTS, "bet365"), "cornerLines": (CORNER_LINE_TIPS, CORNER_LINE_RESULTS, "bet365"),
    "freshGoals": (FRESH_GOAL_TIPS, FRESH_GOAL_RESULTS, "bet365"), "freshCorners": (FRESH_CORNER_TIPS, FRESH_CORNER_RESULTS, "bet365"),
    "teamCorners": (TEAM_CORNER_TIPS, TEAM_CORNER_RESULTS, "bet365"), "cornerHalves": (CORNER_HALF_TIPS, CORNER_HALF_RESULTS, "bet365"),
    "teamShots": (TEAM_SHOT_TIPS, TEAM_SHOT_RESULTS, "bet365"),
    "teamTargets": (TEAM_TARGET_TIPS, TEAM_TARGET_RESULTS, "bet365"),
    "adaptive": (ADAPTIVE_CORNER_TIPS, ADAPTIVE_CORNER_RESULTS, "bet365"),
    **{f"tipster{test}": (TIPSTER_TIPS, TIPSTER_RESULTS, None) for test in TIPSTER_TESTS},
}
AGREEMENT = "agreement"  # has no decisions of its own, see ev_model/agreement_model.py
# The models that say which of their bets are safer. The others have no such label.
LABELLED = (AVERAGE, "bet365", "bestPrice", "lineups", "conditions")
TIP = dict.fromkeys(("version", "match_key", "stat_key", "match_start_time", "observed_at", "placed_late", "tests", "bet"), 1)
RESULT = dict.fromkeys(("profit", "closing_odds", "closing_moved", "worth", "lock", "unibet_says", "closing_chance", "judge_says"), 1)


def _first(tips: list[dict]) -> list[dict]:
    """The first bet on each match and statistic."""
    chosen: dict = {}
    for tip in sorted(tips, key=lambda t: (t["observed_at"], t["_id"])):
        chosen.setdefault((tip["match_key"], tip["stat_key"]), tip)
    return list(chosen.values())


def _row(tip: dict, result: dict | None, book: str | None) -> dict:
    bet, value = tip["bet"], None
    book = bet.get("book") or book
    if result and "lock" in result:
        value = result["lock"]["profit"] if result["lock"] else result["worth"]
    elif result and "unibet_says" in result:
        value = bet["odds"] * result["unibet_says"]["chance"] - 1 if result["unibet_says"] else None
    elif result and tip["version"] == fresh_goals_model.VERSION:
        value = bet["odds"] * result["judge_says"]["chance"] - 1 if result["judge_says"] else None
    elif result and "closing_chance" in result:  # on goals and corner lines bet365 sells every side, so its margin is known and not estimated
        value = bet["odds"] * result["closing_chance"] - 1 if result["closing_chance"] else None
    elif result and result.get("closing_moved"):
        value = bet["odds"] * result["closing_moved"]["chance"] - 1
    elif result:
        value = worth(book, tip["stat_key"], bet["odds"], result.get("closing_odds"))
    last = (result or {}).get("closing_odds")
    return dict(id=tip["_id"], match=tip["match_key"], stat=tip["stat_key"], start=_utc(tip["match_start_time"]), book=book, profit=result["profit"] if result else None, worth=value, gain=bet["odds"] / last - 1 if last else None, stake=value_stakes.stake(bet.get("ev")), seen=tip.get("observed_at"), odds=bet["odds"], ev=bet.get("ev"))


def _with_stakes(model: dict, rows: list[dict], rule: str) -> dict:
    """The same bets with the stakes of a rule. flat: what one unit on each gave. How our odds stood against the last ones does not depend on the stake."""
    # Whole minutes, as on the pages of the models.
    sizes, found = stake_rules.staked([{**r, "seen": r["start"] - timedelta(minutes=round((r["start"] - _utc(r["seen"])).total_seconds() / 60))} for r in rows], rule)
    size = {r["id"]: s for r, s in zip(rows, sizes)}

    def result(rows: list[dict]) -> dict:
        graded = [(r["match"], size[r["id"]], size[r["id"]] * r["profit"]) for r in rows if r["profit"] is not None]
        return {**_result(rows), "profit": sum(x for _, _, x in graded) if graded else None, "roi": stake_rules.per_unit(graded)[1]}

    known = [(r["match"], size[r["id"]], size[r["id"]] * r["worth"]) for r in rows if r["profit"] is not None and r["worth"] is not None]
    _, average, error = stake_rules.per_unit(known)
    return {**model, **result(rows), "worth": {"bets": len(known), "average": average, "spread": None if error is None else 1.96 * error},
            "books": {b: result([r for r in rows if r["book"] == b]) for b in BOOKS},
            "staking": {**found, "broke": found["broke"] and _iso(found["broke"]), "flat": {k: model[k] for k in ("profit", "roi")}}}


def _result(rows: list[dict]) -> dict:
    profits = [r["profit"] for r in rows if r["profit"] is not None]
    return dict(bets=len(rows), settled=len(profits), won=sum(p > 0 for p in profits), profit=sum(profits) if profits else None, roi=sum(profits) / len(profits) if profits else None)


def _worth(rows: list[dict]) -> dict:
    known, average, error = measured(rows, "worth")
    return {"bets": known, "average": average, "spread": None if error is None else 1.96 * error}


def _close(settled: list[dict]) -> dict:
    """How our odds stood against the last ones, with the fee still in them. The same sum as on the pages of the models. Bets on a moved line have no last odds of their own."""
    gains = [r["gain"] for r in settled if r["gain"] is not None]
    return {"bets": len(gains), "beat": sum(g > 0 for g in gains), "total": sum(gains) if gains else None, "average": sum(gains) / len(gains) if gains else None}


def _stakes(settled: list[dict]) -> dict:
    """Flat stakes and stakes by value on the same graded bets."""
    return {field: value_stakes.per_unit(settled, field) for field in ("profit", "worth")}


def _model(name: str, rows: list[dict]) -> dict:
    settled = [r for r in rows if r["profit"] is not None]
    since = [r for r in settled if r["start"] >= BEGIN]
    return {"model": name, **_result(rows), "worth": _worth(settled), "close": _close(settled), "since": {"settled": len(since), **_worth(since)}, "stakes": _stakes(settled),
            "verdict": verdict(since), "books": {b: _result([r for r in rows if r["book"] == b]) for b in BOOKS}}


def read_leaderboard(database: Any, *, safe: bool = False, stat: str | None = None, book: str | None = None, stakes: str | None = None, now: datetime | None = None) -> dict[str, Any]:
    """safe: only the safer bets of the models that label them. stat and book: only the bets of that kind or at that bookmaker, and only the models that have any.
    stakes: a rule in ev_model/stake_rules.py, and the results are then per unit staked. Verdict and place are about all bets with one unit on each and are read at fixed times, so they are left out of every choice."""
    now, tables, models, pool = now or datetime.now(UTC), {}, [], []
    rule = stakes if stakes in stake_rules.RULES else None
    part = stat is not None or book is not None
    chosen = safe or part or rule is not None

    def add(name: str, rows: list[dict]) -> list[dict]:
        rows = [r for r in rows if (stat is None or r["stat"] == stat) and (book is None or r["book"] == book)]
        if rows or not part:
            model = _model(name, rows)
            models.append(_with_stakes(model, rows, rule) if rule else model)
        return rows

    for name, (source, target, seller) in SOURCES.items():
        if safe and name not in LABELLED:
            continue
        if source not in tables:
            tables[source] = list(database[source].find({}, TIP)), {r["_id"]: r for r in database[target].find({}, RESULT)}
        found, results = tables[source]
        tips = [t for t in found if t.get("bet") and not t.get("placed_late") and (name not in MODELS or t["version"] == name) and (not name.startswith("tipster") or name[-1] in t["tests"]) and (not safe or (_safe_ev(t) or 0) > 0)]
        rows = add(name, [_row(t, results.get(t["_id"]), seller) for t in (_first(tips) if name in MODELS else tips)])
        # The bets of the first six are mostly those of 218 and of the locked corner lines, or on the same shots as 218 at bet365. The tests of the copy hold some of each other's, and are about flat stakes.
        if name not in ("locks", "adaptive", "freshCorners", "teamCorners", "cornerHalves", "teamShots", "teamTargets") and not name.startswith("tipster"):
            pool += [r for r in rows if r["profit"] is not None]
    if not safe:
        add(AGREEMENT, [_row(tip, result, None) for tip, _, result in find_agreement(database)])
    return {"generatedAt": _iso(now), "begin": _iso(BEGIN), "looks": list(LOOKS), "placed": PLACED,
            "stakes": {"from": _iso(value_stakes.FROM), "needed": value_stakes.NEEDED, "per": value_stakes.PER, "most": value_stakes.MOST, "all": _stakes(pool), "verdict": None if chosen else value_stakes.judged(pool)},
            "models": [{**m, "place": None, "verdict": None} for m in models] if chosen else order(models)}
