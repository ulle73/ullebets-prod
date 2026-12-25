"""Chance and expected value for every offered line of one match. Standard library only.

Corners, shots and shots on goal use the stored count model, which gives one mean and
one spread per market and therefore a chance on every line. Everything else, and matches
without a usable count model, falls back to the old formula with the best graded log loss.
"""
from __future__ import annotations

from datetime import datetime
from math import exp, log
from typing import Any

from ullebets_v2.ev_model import average_model
from ullebets_v2.ev_model.count_bet_rules import AVERAGE, LAST, VERSION
from ullebets_v2.ev_model.count_math import implied_mean, over
from ullebets_v2.storage.collections import COUNT_MODELS, COUNT_TIPS, FORMULA_OBSERVATIONS

# Order of the coefficients in the stored model.
STATS = ("cornerKicks", "shotsOnGoal", "totalShots")
SCOPES = {"total": "all", "all": "all", "home": "home", "away": "away"}
INTERCEPT = {"all": 0, "away": 1, "home": 2}
MODEL_AGE = 3 * 86400
MIN_GAMES = 5
CLIP = 1e-6
# 174: share of the corners per half, and spread for one team and for the match.
HALVES = {"1ST": (.467, 1.305, 1.136), "2ND": (.533, 1.464, 1.105)}
# The league-average formula has lower log loss but only repeats the offered price.
FORMULAS = {"offsides": "js:evPct"}
DEFAULT_FORMULA = "js:evPctOptaPlusBase"


def _league(home: str, away: str, model: dict) -> str:
    shared = set(model["support"].get(home, ())) & set(model["support"].get(away, ()))
    if len(shared) == 1:
        return shared.pop()
    return "cup" if home in model["known"] or away in model["known"] else "other"


def team_means(model: dict, home: str, away: str) -> dict[str, tuple[float, float]]:
    """Expected count for both teams, for every statistic with enough earlier matches."""
    league = _league(home, away, model)
    deviations, result = {"h": [], "a": []}, {}
    for stat in STATS:
        teams = model["stats"][stat]["teams"]
        h, a = teams.get(home, (0, 0, 0)), teams.get(away, (0, 0, 0))
        deviations["h"].append(h[0] + a[1])
        deviations["a"].append(a[0] + h[1])
    for stat in STATS:
        saved = model["stats"][stat]
        if min(saved["teams"].get(team, (0, 0, 0))[2] for team in (home, away)) < MIN_GAMES:
            continue
        local, beta = saved["leagues"].get(league, (0, 0)), saved["beta"]
        result[stat] = tuple(
            saved["level"] * exp(saved["base"][i] + local[i] + beta[0] + sum(b * d for b, d in zip(beta[1:], deviations[side])))
            for i, side in enumerate("ha"))
    return result


def _ladder_ok(rows: list[dict]) -> bool:
    """A higher line can never be an easier over or a harder under."""
    ordered = sorted(rows, key=lambda r: r["line"])
    overs = [r["over_odds"] for r in ordered if r.get("over_odds")]
    unders = [r["under_odds"] for r in ordered if r.get("under_odds")]
    return overs == sorted(overs) and unders == sorted(unders, reverse=True)


def market_mean(stat: str, rows: list[dict], spread: float) -> float | None:
    """The count Unibet's most even line points at."""
    options = []
    for r in rows:
        o, u = r.get("over_odds"), r.get("under_odds")
        if r["line"] <= 0 or r["line"] % 1 != .5 or not o or o <= 1 or (stat == "cornerKicks" and (not u or u <= 1)):
            continue
        price = (1 / o) / (1 / o + 1 / u) if stat == "cornerKicks" else 1 / o
        options.append((abs(price - .5), r["line"], price))
    if not options or not _ladder_ok(rows):
        return None
    _, line, price = min(options)
    return implied_mean(line, price, spread)


def count_means(model: dict, home: str, away: str, offers: list[dict], stage: str) -> dict[tuple, tuple[float, float]]:
    """Corrected mean and spread per statistic, period and scope."""
    result = {}
    for stat, (h, a) in team_means(model, home, away).items():
        saved = model["stats"][stat]
        for scope, own in (("all", h + a), ("home", h), ("away", a)):
            rows = [r for r in offers if r.get("stat_key") == stat and r.get("period") == "ALL"
                    and SCOPES.get(r.get("scope")) == scope and r.get("line") is not None]
            spread = saved["total_spread" if scope == "all" else "team_spread"]
            market = market_mean(stat, rows, spread)
            if market is None:
                continue
            beta = saved["stages"][stage]["blend"]
            mean = exp(log(market) + beta[INTERCEPT[scope]] + beta[3] * log(own / market))
            result[stat, "ALL", scope] = mean, spread
            if stat == "cornerKicks":
                for period, (share, team, total) in HALVES.items():
                    result[stat, period, scope] = mean * share, total if scope == "all" else team
    return result


def _load_model(database: Any, home: str, away: str, reference: datetime) -> dict | None:
    fields = {"version": 1, "cutoff": 1, "known": 1, f"support.{home}": 1, f"support.{away}": 1}
    for stat in STATS:
        for name in ("base", "beta", "level", "leagues", "stages", "team_spread", "total_spread", f"teams.{home}", f"teams.{away}"):
            fields[f"stats.{stat}.{name}"] = 1
    clock = reference.timestamp()
    model = database[COUNT_MODELS].find_one({"version": VERSION, "cutoff": {"$lte": clock, "$gte": clock - MODEL_AGE}}, fields, sort=[("_id", -1)])
    return model if model and 0 <= clock - model["cutoff"] <= MODEL_AGE else None


def _formula_chances(database: Any, match_key: str, kickoff: datetime) -> dict[tuple, tuple]:
    """Latest stored chance per offer and side from before kickoff."""
    names = [DEFAULT_FORMULA, *FORMULAS.values()]
    latest: dict[tuple, tuple] = {}
    for row in database[FORMULA_OBSERVATIONS].find(
            {"match_key": match_key, "formula_id": {"$in": names}, "valid_for_comparison": True},
            {"_id": 0, "formula_id": 1, "stat_key": 1, "offer_key": 1, "direction": 1, "predicted_win_probability": 1, "odds_snapshot_time": 1}):
        chance, seen = row.get("predicted_win_probability"), row.get("odds_snapshot_time")
        if chance is None or seen is None or row["formula_id"] != FORMULAS.get(row["stat_key"], DEFAULT_FORMULA):
            continue
        seen = seen if seen.tzinfo else seen.replace(tzinfo=kickoff.tzinfo)
        key = row["offer_key"], row["direction"]
        if seen < kickoff and (key not in latest or seen > latest[key][0]):
            latest[key] = seen, float(chance)
    return latest


def _priced(name: str, expected: float | None, chances: tuple, row: dict) -> dict[str, Any]:
    values = {"valueModel": name, "expected": expected}
    for side, chance in zip(("over", "under"), chances):
        odds = row.get(f"{side}_odds")
        values[f"{side}Probability"] = chance if odds else None
        values[f"{side}Ev"] = chance * odds - 1 if odds and chance is not None else None
    return values


def average_values(database: Any, match_key: str, offers: list[dict], reference: datetime, kickoff: datetime) -> dict[str, dict[str, Any]]:
    """The same for 218, on the whole match only. Uses the goal odds of the latest capture it has read."""
    clock, result = reference.timestamp(), {}
    model = database[COUNT_MODELS].find_one({"version": AVERAGE, "cutoff": {"$lte": clock, "$gte": clock - average_model.MODEL_AGE}},
                                            {"version": 1, "cutoff": 1, "stats": 1, f"matches.{match_key}": 1}, sort=[("_id", -1)])
    saved = (model or {}).get("matches", {}).get(match_key)
    if not saved or not average_model.current(model, reference):
        return result
    tip = database[COUNT_TIPS].find_one({"version": AVERAGE, "match_key": match_key, "goals": {"$ne": None}}, {"goals": 1}, sort=[("observed_at", -1)])
    goals = (tip["goals"]["home"], tip["goals"]["away"]) if tip else saved.get("goals")
    minutes = (kickoff - reference).total_seconds() / 60
    for stat in STATS:
        ladders: dict[str, list[dict]] = {}
        for r in offers:
            row = dict(line=r.get("line"), over=r.get("over_odds"), under=r.get("under_odds"), offer=r)
            if r.get("stat_key") == stat and r.get("period") == "ALL" and r.get("scope") in SCOPES and average_model.usable(stat, row):
                ladders.setdefault(SCOPES[r["scope"]], []).append(row)
        ladders = {scope: rows for scope, rows in ladders.items() if _ladder_ok([r["offer"] for r in rows])}
        means = average_model.scope_means(ladders, saved[stat], model["stats"][stat], goals, minutes / 60, "last" if minutes <= LAST[1] else "first")
        for scope, m in means.items():
            for row in ladders[scope]:
                chance = min(1 - CLIP, max(CLIP, over(row["line"], m["mean"], m["spread"])))
                result[row["offer"]["offer_key"]] = {k: v for k, v in _priced("count", m["mean"], (chance, 1 - chance), row["offer"]).items() if k != "valueModel"}
    return result


def line_values(database: Any, fixture: dict, offers: list[dict], now: datetime, kickoff: datetime | None) -> dict[str, dict[str, Any]]:
    """Chance and expected value per offer key."""
    home, away = (str(fixture.get(f"{side}_team_key") or "").partition(":")[2] for side in ("home", "away"))
    if not offers or not kickoff:
        return {}
    reference = min(now, kickoff)
    means = {}
    if home and away and (model := _load_model(database, home, away, reference)):
        stage = "last" if (kickoff - reference).total_seconds() / 60 <= LAST[1] else "first"
        means = count_means(model, home, away, offers, stage)
    result, rest = {}, []
    for row in offers:
        found = means.get((row.get("stat_key"), row.get("period"), SCOPES.get(row.get("scope"))))
        line = row.get("line")
        if found and line is not None and line % 1 == .5:
            chance = min(1 - CLIP, max(CLIP, over(line, *found)))
            result[row["offer_key"]] = _priced("count", found[0], (chance, 1 - chance), row)
        else:
            rest.append(row)
    if rest:
        chances = _formula_chances(database, fixture["match_key"], kickoff)
        for row in rest:
            pair = tuple(chances.get((row.get("offer_key"), side), (None, None))[1] for side in ("over", "under"))
            if any(chance is not None for chance in pair):
                result[row["offer_key"]] = _priced("formula", None, pair, row)
    for key, values in average_values(database, fixture["match_key"], offers, reference, kickoff).items():
        result.setdefault(key, {})["average"] = values
    return result
