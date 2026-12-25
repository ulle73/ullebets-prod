"""Read-only, Stockholm-date audit of live pricing, grading and closing coverage."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime
import math

from ullebets_v2.settlement.cards import bookmaker_stats
from ullebets_v2.settlement.common import normalize_scope, result_is_finished

CLOSE = "T_MINUS_10M"


def _ordered(*times):
    return all(isinstance(t, datetime) for t in times) and times[0] <= times[1] < times[2]


def _equal(left, right):
    return (type(left) in (float, int) and type(right) in (float, int)
            and math.isfinite(left) and math.isfinite(right)
            and math.isclose(left, right, abs_tol=1e-8))


def _same_price(row, quote, odds, at):
    return bool(quote and quote["snapshot_time"] == at
                and row["offer_key"] == quote["offer_key"]
                and row["direction"] in ("over", "under")
                and _equal(odds, quote.get(f"{row['direction']}_odds"))
                and _equal(row["line_value"], quote["line"])
                and all(row[k] == quote[k] for k in ("stat_key", "period", "scope")))


def _check_grade(row, stats):
    actual = stats.get((row["stat_key"], row["period"], normalize_scope(row["scope"])))
    if actual is None and normalize_scope(row["scope"]) == "all":
        home, away = (stats.get((row["stat_key"], row["period"], side)) for side in ("home", "away"))
        if home is not None and away is not None:
            actual = home + away
    if actual is None or not _equal(actual, row.get("actual_value")):
        return False
    margin = (actual - row["line_value"]) * (1 if row["direction"] == "over" else -1)
    result = "win" if margin > 0 else "loss" if margin < 0 else "push"
    payoff = row["saved_odds"] - 1 if margin > 0 else -1 if margin < 0 else 0
    return row.get("settlement_result") == result and _equal(row.get("pnl_units"), payoff * row["stake_units"])


def audit_forward_day(database, day: date, model_ids: set[str]) -> dict:
    if not model_ids:
        raise ValueError("Missing frozen model registry")
    fixtures = {r["match_key"]: r for r in database["fixtures_canonical"].find(
        {"fixture_date_stockholm": day.isoformat()}, {"match_key": 1, "start_time": 1, "status_type": 1}
    ) if r.get("status_type") not in {"postponed", "cancelled", "canceled", "abandoned"}}
    errors, gaps, totals = Counter(), Counter(), Counter()
    affected = {}

    def fetch(collection, fields):
        grouped = defaultdict(list)
        if fixtures:
            projection = {key: 1 for key in ["match_key", *fields.split()]}
            for row in database[collection].find({"match_key": {"$in": list(fixtures)}}, projection):
                grouped[row["match_key"]].append(row)
        return grouped

    market = "snapshot_key snapshot_label stat_key period scope offer_key"
    side = market + " line_value direction odds_snapshot_time invalid_for_model"
    quotes = fetch("market_snapshots", market + " snapshot_time line over_odds under_odds invalid_for_model")
    scores = fetch("ev_model_scores", side + " model_id score_created_at predicted_win_probability offered_odds expected_roi_units")
    bets = fetch("forward_bets", "prediction_key")
    results = fetch("forward_results", side + " prediction_key prediction_created_at saved_odds settlement_status "
                    "settlement_result actual_value stake_units pnl_units official_clv closing_snapshot_time "
                    "closing_snapshot_label closing_odds clv_pct")
    finals = fetch("match_results_canonical", "home_score away_score")
    stats = fetch("match_stats_canonical", "stat_key period scope actual_value booked_cards source_date")
    markers = {row["match_key"]: row.get("metrics", {}) for row in database["job_runs"].find(
        {"job_name": "formula_result_match_v1", "status": "succeeded", "match_key": {"$in": list(fixtures)}},
        {"match_key": 1, "metrics.settled": 1, "metrics.pending": 1, "metrics.result_docs": 1},
    )} if fixtures else {}

    for key, fixture in fixtures.items():
        start = fixture["start_time"]
        bad, missing = Counter(), Counter()
        prices = {r["snapshot_key"]: r for r in quotes[key] if not r.get("invalid_for_model")}
        windows = {(r["snapshot_label"], r["snapshot_time"]) for r in prices.values()}
        closes = {(r["offer_key"], r["snapshot_time"]): r for r in prices.values() if r["snapshot_label"] == CLOSE}
        totals["priced_matches"] += bool(prices)
        totals["quote_rows"] += len(prices)
        if not prices:
            missing["no_prices"] += 1
        elif len({time for _, time in windows}) < 2:
            missing["single_price_time"] += 1
        if prices and not closes:
            missing["no_t10"] += 1
        totals["matches_with_t10"] += bool(closes)
        for quote in prices.values():
            if quote["snapshot_time"] >= start:
                bad["late_quote"] += 1

        scored = defaultdict(set)
        sides = defaultdict(set)
        for row in scores[key]:
            if row["model_id"] not in model_ids or row.get("invalid_for_model"):
                continue
            at = row["odds_snapshot_time"]
            totals["model_scores"] += 1
            if (not _ordered(at, row["score_created_at"], start)
                    or not _same_price(row, prices.get(row["snapshot_key"]), row["offered_odds"], at)):
                bad["score_source_or_time"] += 1
                continue
            if row["line_value"] % 1 == 0.5 and not _equal(
                row["expected_roi_units"], row["predicted_win_probability"] * row["offered_odds"] - 1
            ):
                bad["ev"] += 1
            scored[row["snapshot_label"], at].add(row["model_id"])
            sides[row["snapshot_key"], row["direction"]].add(row["model_id"])
        for window in windows:
            if scored[window] != model_ids:
                missing["incomplete_model_windows"] += 1
            else:
                totals["fully_scored_windows"] += 1
        incomplete = sum(ids != model_ids for ids in sides.values())
        if incomplete:
            missing["incomplete_model_sides"] += incomplete

        marker = markers.get(key, {})
        totals["formula_grades"] += marker.get("settled", 0)
        if scored and not marker.get("result_docs"):
            missing["missing_formula_results"] += 1
        if marker.get("pending"):
            missing["pending_formula_results"] += marker["pending"]

        final = any(result_is_finished(r) for r in finals[key])
        totals["finals"] += final
        if not final:
            missing["awaiting_final"] += 1
        actuals = {(r["stat_key"], r["period"], normalize_scope(r["scope"])): r["actual_value"]
                   for r in bookmaker_stats(stats[key])}
        selections = {r["prediction_key"] for r in bets[key]}
        reported = {r["prediction_key"] for r in results[key]}
        if selections - reported:
            missing["unpublished_selections"] += len(selections - reported)
        if reported - selections or len(reported) != len(results[key]):
            bad["selection_identity"] += 1
        totals["selections"] += len(selections)
        for row in results[key]:
            at, predicted = row["odds_snapshot_time"], row["prediction_created_at"]
            if (row.get("invalid_for_model") or not _ordered(at, predicted, start)
                    or not _same_price(row, prices.get(row["snapshot_key"]), row["saved_odds"], at)):
                bad["selection_source_or_time"] += 1
                continue
            if row["settlement_status"] == "settled":
                totals["graded"] += 1
                if not final or not _check_grade(row, actuals):
                    bad["grade"] += 1
            else:
                missing["ungraded"] += 1
            if row["snapshot_label"] != CLOSE:
                totals["earlier_selections"] += 1
                if not row.get("official_clv"):
                    missing["no_official_close"] += 1
            if row.get("official_clv"):
                closed = row["closing_snapshot_time"]
                odds = row["closing_odds"]
                if (row["snapshot_label"] == CLOSE or row["closing_snapshot_label"] != CLOSE
                        or not isinstance(closed, datetime) or not predicted < closed < start
                        or not _same_price(row, closes.get((row["offer_key"], closed)), odds, closed)
                        or odds <= 1 or not _equal(row["clv_pct"], round((row["saved_odds"] / odds - 1) * 100, 1))):
                    bad["official_clv"] += 1
                else:
                    totals["verified_clv"] += 1
        if bad or missing:
            affected[key] = {"errors": dict(bad), "gaps": dict(missing)}
        errors.update(bad)
        gaps.update(missing)

    status = "partial" if gaps else "ok"
    if not totals["priced_matches"]:
        status = "unproven"
    if errors:
        status = "failed"
    return {"date": day.isoformat(), "status": status, "fixtures": len(fixtures), "models": len(model_ids),
            "counts": dict(totals), "errors": dict(errors), "gaps": dict(gaps), "affected": affected}
