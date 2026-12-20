from datetime import UTC, datetime, timedelta

import pytest

from tests.v2.test_read_api_contracts import MemoryCollection, MemoryDatabase
from ullebets_v2.verification.forward_day import CLOSE, audit_forward_day

START = datetime(2026, 12, 20, 15, tzinfo=UTC)
EARLY = START - timedelta(hours=2)
LATE = START - timedelta(minutes=10)


def database():
    base = {"match_key": "m", "offer_key": "offer", "stat_key": "cornerKicks", "period": "ALL", "scope": "total"}
    quotes = [
        {**base, "snapshot_key": key, "snapshot_label": label, "snapshot_time": time, "line": 8.5,
         "over_odds": odds, "under_odds": 1.8}
        for key, label, time, odds in [("a", "T_MINUS_2H", EARLY, 2.0), ("b", CLOSE, LATE, 1.9)]
    ]
    scores = [
        {**q, "model_id": "v6", "odds_snapshot_time": q["snapshot_time"],
         "score_created_at": q["snapshot_time"] + timedelta(seconds=2), "direction": "over",
         "line_value": 8.5, "offered_odds": q["over_odds"], "predicted_win_probability": 0.6,
         "expected_roi_units": q["over_odds"] * 0.6 - 1}
        for q in quotes
    ]
    selection = {"match_key": "m", "prediction_key": "p"}
    result = {
        **scores[0], **selection, "prediction_created_at": EARLY + timedelta(seconds=5),
        "saved_odds": 2.0, "stake_units": 1, "pnl_units": 1.0, "actual_value": 10,
        "settlement_status": "settled", "settlement_result": "win",
        "closing_snapshot_time": LATE, "closing_snapshot_label": CLOSE, "closing_odds": 1.9,
        "official_clv": True, "clv_pct": 5.3,
    }
    return MemoryDatabase(
        fixtures_canonical=MemoryCollection([{"match_key": "m", "start_time": START,
                                             "fixture_date_stockholm": START.date().isoformat()}]),
        market_snapshots=MemoryCollection(quotes), ev_model_scores=MemoryCollection(scores),
        forward_bets=MemoryCollection([selection]), forward_results=MemoryCollection([result]),
        job_runs=MemoryCollection([{"match_key": "m", "job_name": "formula_result_match_v1",
                                   "status": "succeeded", "metrics": {"settled": 2, "result_docs": 2}}]),
        match_results_canonical=MemoryCollection([{"match_key": "m", "home_score": 0, "away_score": 0}]),
        match_stats_canonical=MemoryCollection([{**base, "scope": side, "actual_value": 5}
                                                for side in ("home", "away")]),
    )


def test_valid_full_day_and_no_market_or_fixture_are_distinct():
    db = database()
    data = audit_forward_day(db, START.date(), {"v6"})
    assert data["status"] == "ok" and data["counts"]["fully_scored_windows"] == 2
    assert data["counts"]["verified_clv"] == data["counts"]["graded"] == 1
    assert data["counts"]["formula_grades"] == 2
    assert audit_forward_day(db, START.date() + timedelta(days=1), {"v6"})["status"] == "unproven"
    for name in ("market_snapshots", "ev_model_scores", "forward_bets", "forward_results"):
        db[name].rows.clear()
    empty = audit_forward_day(db, START.date(), {"v6"})
    assert empty["status"] == "unproven" and empty["gaps"] == {"no_prices": 1}


def test_missing_checkpoints_models_and_results_are_explicit_gaps():
    db = database()
    db["market_snapshots"].rows.pop()
    db["ev_model_scores"].rows.pop()
    db["forward_results"].rows.clear()
    db["job_runs"].rows.clear()
    data = audit_forward_day(db, START.date(), {"v6", "v3"})
    assert data["status"] == "partial"
    assert data["gaps"] == {"unpublished_selections": 1, "single_price_time": 1,
                            "no_t10": 1, "incomplete_model_windows": 1,
                            "incomplete_model_sides": 1, "missing_formula_results": 1}


@pytest.mark.parametrize(("collection", "change", "error"), [
    ("ev_model_scores", {"expected_roi_units": 0.01}, "ev"),
    ("ev_model_scores", {"score_created_at": START}, "score_source_or_time"),
    ("ev_model_scores", {"offered_odds": 2.1}, "score_source_or_time"),
    ("forward_results", {"saved_odds": 2.01}, "selection_source_or_time"),
    ("forward_results", {"pnl_units": -1}, "grade"),
    ("forward_results", {"actual_value": 9}, "grade"),
    ("forward_results", {"prediction_created_at": LATE}, "official_clv"),
    ("forward_results", {"closing_odds": 1.8}, "official_clv"),
    ("forward_results", {"clv_pct": 5.2}, "official_clv"),
])
def test_bad_input_fails_daily_audit(collection, change, error):
    db = database()
    db[collection].rows[0].update(change)
    data = audit_forward_day(db, START.date(), {"v6"})
    assert data["status"] == "failed"
    assert data["affected"]["m"]["errors"][error] == 1
