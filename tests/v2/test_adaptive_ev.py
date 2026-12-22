from datetime import UTC, datetime, timedelta

import pytest

from ullebets_v2.ev_model.adaptive import BASE, FORMULA, fit, predict
from ullebets_v2.formula_journal.results import build_formula_result_docs
from tests.v2.test_formula_journal_results import _closing, _observation, _results, _stats

NOW = datetime(2026, 12, 20, 10, tzinfo=UTC)


def score(i, kickoff):
    return {
        **_observation(), "match_key": f"m{i}", "score_key": f"s{i}",
        "model_id": BASE, "artifact_sha256": "abc", "score_fingerprint_sha256": f"h{i}",
        "market_side_probability": 0.5, "invalid_for_model": False,
        "valid_for_policy_evaluation": True, "formula_domain_status": "in_domain",
        "odds_snapshot_time": kickoff - timedelta(hours=2),
        "score_created_at": kickoff - timedelta(hours=1),
        "match_start_time": kickoff,
    }


def training():
    scores = [score(i, NOW - timedelta(days=1)) for i in range(30)]
    results = [{**_results()[0], "match_key": f"m{i}", "fetched_at": NOW - timedelta(hours=4)}
               for i in range(30)]
    stats = [{**_stats()[0], "match_key": f"m{i}"} for i in range(30)]
    return scores, results, stats


@pytest.mark.parametrize("changes", [
    {"formula_domain_status": "out_of_domain"}, {"artifact_sha256": "other"},
    {"invalid_for_model": True}, {"line_value": 4}, {"score_created_at": NOW},
    {"market_side_probability": None},
])
def test_bad_training_row_cannot_pass_cold_start(changes):
    scores, results, stats = training()
    scores[0].update(changes)
    model = fit(scores, results, stats, cutoff=NOW, artifact_sha="abc")
    assert model["status"] == "insufficient_history" and model["matches"] == 29


def test_cutoff_excludes_late_results_and_duplicates_do_not_inflate_evidence():
    scores, results, stats = training()
    results[0]["fetched_at"] = NOW
    model = fit(scores * 3, results, stats, cutoff=NOW, artifact_sha="abc")
    assert model["rows"] == model["matches"] == 29


def test_model_learns_from_finished_matches_and_only_applies_to_subsequent_prices():
    scores, results, stats = training()
    model = fit(scores, results, stats, cutoff=NOW, artifact_sha="abc")
    assert model["v6_weight"] == 1
    assert fit(scores, results, [{**s, "actual_value": 1} for s in stats],
               cutoff=NOW, artifact_sha="abc")["v6_weight"] == 0
    model.update({"_id": "test", "fitted_at": NOW})
    future = score(1, NOW + timedelta(hours=4))
    future["match_key"] = "match-1"
    assert predict([future], model, now=NOW, fixtures={}) == []
    assert predict([future], model, now=future["match_start_time"], fixtures={}) == []
    assert predict([future], {**model, "fitted_at": future["odds_snapshot_time"]},
                   now=future["score_created_at"], fixtures={}) == []
    [row] = predict([future], model, now=future["score_created_at"], fixtures={})
    assert row["formula_id"] == FORMULA
    assert row["expected_roi_units"] == pytest.approx(0.1)
    assert row["shadow_stake_units"] == 1
    [result] = build_formula_result_docs(
        observations=[row], match_stats_canonical=_stats(), match_results_canonical=_results(),
        closing_line_docs=[{**_closing()[0], "closing_snapshot_time": future["match_start_time"] - timedelta(minutes=10)}],
        refreshed_at=NOW + timedelta(hours=8),
    )
    assert result["settlement_result"] == "win" and result["official_clv"]


def test_a_refit_between_capture_and_scoring_does_not_change_the_prediction():
    from ullebets_v2.ev_model.adaptive import predict_asof
    old = fit(*training(), cutoff=NOW, artifact_sha="abc")
    old.update({"_id": "early", "fitted_at": NOW})
    future = score(1, NOW + timedelta(hours=4))
    new = {**old, "_id": "late", "fitted_at": future["odds_snapshot_time"], "v6_weight": 0}
    [doc] = predict_asof([future], [old, new], now=future["score_created_at"], fixtures={})
    assert doc["artifact_sha256"] == "early" and doc["expected_roi_units"] == pytest.approx(0.1)


def test_forward_report_counts_all_in_domain_prices_but_only_earlier_selections_for_clv():
    from ullebets_v2.ev_model.adaptive_evaluation import evaluate
    from ullebets_v2.formula_journal.results import _result_fingerprint
    model = fit(*training(), cutoff=NOW, artifact_sha="abc")
    future = score(1, NOW + timedelta(hours=4))
    future["match_key"] = "match-1"
    model.update({"_id": "test", "fitted_at": NOW})
    [row] = predict([future], model, now=future["score_created_at"], fixtures={})
    end = NOW + timedelta(hours=8)
    [result] = build_formula_result_docs(
        observations=[row], match_stats_canonical=_stats(), match_results_canonical=_results(),
        closing_line_docs=[{**_closing()[0], "closing_snapshot_time": future["match_start_time"] - timedelta(minutes=10)}],
        refreshed_at=end,
    )
    late = {**result, "snapshot_label": "T_MINUS_10M", "source_score_key": "late", "official_clv": False}
    late["result_fingerprint_sha256"] = _result_fingerprint(late)
    report = evaluate([result, late], now=end)
    assert report["paired_rows"] == 2 and report["selection_matches"] == 1
    assert report["selection_markets"] == 1 and report["selections"] == 2
    changed = {**late, "line_value": late["line_value"] + 1, "source_score_key": "new-line"}
    changed["result_fingerprint_sha256"] = _result_fingerprint(changed)
    assert evaluate([result, late, changed], now=end)["selection_markets"] == 2
    assert report["earlier"] == report["official"] == 1
    assert report["brier"]["adaptive"] == pytest.approx((1 - .55) ** 2)
    assert report["roi_cluster_lower_95"] is None and report["status"] == "unproven"
    assert evaluate([result, result], now=end)["invalid"] == 1
    assert evaluate([{**result, "pnl_units": 100}], now=end)["selections"] == 0
    assert evaluate([], now=end)["coverage"] is None
    pending = {**result, "settlement_status": "pending_result"}
    pending["result_fingerprint_sha256"] = _result_fingerprint(pending)
    report = evaluate([pending], now=end)
    assert report["pending"] == 1 and report["invalid"] == report["selections"] == 0
    assert report["selection_markets"] == 0
    groups = {r["period"]: r for r in report["market_diagnostics"]}
    assert set(groups) == {"ALL", "1ST", "2ND"}
    assert groups[pending["period"]]["pending"] == 1
    assert all(r["roi_units"] is None and r["official"] == 0 for r in groups.values())
