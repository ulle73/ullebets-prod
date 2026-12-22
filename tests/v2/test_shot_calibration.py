from datetime import timedelta

import pytest

from tests.v2.test_adaptive_ev import NOW, score
from tests.v2.test_formula_journal_results import _closing, _results, _stats
from ullebets_v2.ev_model import adaptive, shot_calibration as shots
from ullebets_v2.ev_model.adaptive_evaluation import evaluate
from ullebets_v2.formula_journal.results import _result_fingerprint, build_formula_result_docs


def shot(i, start=NOW - timedelta(days=1)):
    return {
        **score(i, start), "stat_key": shots.STATS[i % 2],
        "feature_values": {"history_role_expected_10": 6 if i % 4 < 2 else 3,
                           "over_odds": 2.0, "under_odds": None},
    }


def train(n=100, *, repeat=False):
    rows = [shot(i) for i in range(n)]
    results = [{**_results()[0], "match_key": r["match_key"], "fetched_at": NOW - timedelta(hours=2)}
               for r in rows]
    stats = [{**_stats(r["feature_values"]["history_role_expected_10"])[0],
              "match_key": r["match_key"], "stat_key": r["stat_key"]} for r in rows]
    if repeat:
        rows.extend([{**rows[0], "score_key": f"extra-{i}"} for i in range(10)])
    return rows, results, stats


def fit(*data):
    return adaptive.fit(*data, cutoff=NOW, artifact_sha="abc", version=shots.VERSION)


@pytest.mark.parametrize("change", [
    {"period": "1ST"}, {"direction": "under"}, {"stat_key": "cornerKicks"},
    {"formula_domain_status": "out_of_domain"}, {"invalid_for_model": True},
    {"market_side_probability": 0.6}, {"feature_values": {}},
    {"line_value": 4.0}, {"score_created_at": NOW},
    {"feature_values": {**shot(0)["feature_values"], "under_odds": 1.8}},
    {"feature_values": {**shot(0)["feature_values"], "history_role_expected_10": float("nan")}},
])
def test_one_sided_eligibility(change):
    rows, results, stats = train()
    rows[0].update(change)
    model = fit(rows, results, stats)
    assert model["status"] == "insufficient_history" and model["matches"] == 99


def test_cutoff_stat_identity_and_repeated_prices_do_not_create_training_matches():
    rows, results, stats = train()
    results[0]["fetched_at"] = NOW
    stats[1]["stat_key"] = "shotsOnGoal"
    assert fit(rows * 2, results, stats)["matches"] == 98
    assert adaptive.fit(rows, results, stats, cutoff=NOW, artifact_sha="abc")["matches"] == 0
    base = fit(*train())
    extra = fit(*train(repeat=True))
    assert base["matches"] == extra["matches"] == 100
    # Relative error is undefined at the zero slopes in this balanced sample.
    assert base["coefficients"] == pytest.approx(extra["coefficients"], abs=1e-9)
    assert base["control"] == pytest.approx(extra["control"], abs=1e-9)


def test_training_support_counts_independent_matches_and_deduplicates_before_reporting():
    rows, results, stats = train(repeat=True)
    rows[1]["match_key"] = stats[1]["match_key"] = rows[0]["match_key"]
    model, support = adaptive.fit_with_support(
        rows * 2, results, stats, cutoff=NOW, artifact_sha="abc", version=shots.VERSION)
    assert model["matches"] == 99 and model["status"] == "insufficient_history"
    assert support == {
        "shotsOnGoal": {"matches": 50, "offers": 50, "rows": 60},
        "totalShots": {"matches": 50, "offers": 50, "rows": 50},
    }
    rows, results, stats = train(200)
    for row in rows[1::2]:
        row["feature_values"]["history_role_expected_10"] = None
    model, support = adaptive.fit_with_support(
        rows, results, stats, cutoff=NOW, artifact_sha="abc", version=shots.VERSION)
    assert model == fit(rows, results, stats)
    assert model["trained_stats"] == ["shotsOnGoal"]
    assert support["totalShots"] == {"matches": 0, "offers": 0, "rows": 0}
    assert sum(group["rows"] for group in support.values()) == model["rows"] == 100


def test_paired_predictions_are_forward_only_and_cannot_borrow_a_corner_fit():
    model = {**fit(*train()), "_id": "early", "fitted_at": NOW}
    start = NOW + timedelta(hours=4)
    future = {**shot(0, start), "match_key": "match-1"}
    corner = score(1, start)
    too_late = {**model, "fitted_at": future["odds_snapshot_time"], "_id": "late"}
    prior = {**model, "version": adaptive.VERSION, "_id": "corner", "v6_weight": 1.0}

    def predict(models, now=future["score_created_at"]):
        return adaptive.predict_asof([future, corner], models, now=now, fixtures={})

    assert not predict([too_late])
    assert not predict([model], start)
    assert not predict([model], future["odds_snapshot_time"])
    assert not predict([{**model, "trained_stats": ["totalShots"]}])
    a, b = predict([model, prior, too_late])
    assert a["formula_id"] == adaptive.FORMULA and a["artifact_sha256"] == "corner"
    assert b["formula_id"] == shots.FORMULA and b["artifact_sha256"] == "early"
    assert b["price_control_probability"] == pytest.approx(0.5)
    assert b["predicted_win_probability"] > b["price_control_probability"]
    assert b["expected_roi_units"] == pytest.approx(2 * b["predicted_win_probability"] - 1)
    assert b["shadow_stake_units"] == 1
    end = start + timedelta(hours=4)
    [result] = build_formula_result_docs(
        observations=[b], match_stats_canonical=[{**_stats()[0], "stat_key": "shotsOnGoal"}],
        match_results_canonical=_results(), refreshed_at=end,
        closing_line_docs=[{**_closing()[0], "stat_key": "shotsOnGoal",
                            "closing_snapshot_time": start - timedelta(minutes=10)}],
    )
    report = evaluate([result], now=end, formula=shots.FORMULA)
    assert report["paired_rows"] == report["selections"] == report["official"] == 1
    assert report["roi_units"] == 1 and report["status"] == "unproven"
    assert report["brier"]["control"] == pytest.approx(0.25)
    assert report["gates"]["brier"]
    on_target, attempts = report["market_diagnostics"]
    assert on_target["stat_key"] == "shotsOnGoal" and on_target["official"] == 1
    assert attempts["stat_key"] == "totalShots" and attempts["paired_rows"] == 0
    assert attempts["roi_units"] is None and attempts["coverage"] is None
    other = dict(result, stat_key="totalShots", source_score_key="different-market",
                 pnl_units=-1., settlement_result="loss", official_clv=False)
    other["result_fingerprint_sha256"] = _result_fingerprint(other)
    mixed = evaluate(iter([result, other]), now=end, formula=shots.FORMULA)
    assert mixed["selections"] == 2 and mixed["selection_matches"] == 1 and mixed["roi_units"] == 0
    assert mixed["coverage"] == .5 and mixed["selection_markets"] == 2
    on_target, attempts = mixed["market_diagnostics"]
    assert on_target["roi_units"] == 1 and attempts["roi_units"] == -1
    assert attempts["coverage"] == 0 and "gates" not in attempts
    invalid = dict(other, domain_status="out_of_domain")
    invalid["result_fingerprint_sha256"] = _result_fingerprint(invalid)
    excluded = evaluate([result, invalid], now=end, formula=shots.FORMULA)
    assert excluded["invalid"] == 1 and excluded["market_diagnostics"] == report["market_diagnostics"]
    assert evaluate([result], now=end)["invalid"] == 1
    tied = {**result, "price_control_probability": b["predicted_win_probability"]}
    tied["result_fingerprint_sha256"] = _result_fingerprint(tied)
    assert not evaluate([tied], now=end, formula=shots.FORMULA)["gates"]["brier"]
    del tied["price_control_probability"]
    tied["result_fingerprint_sha256"] = _result_fingerprint(tied)
    assert evaluate([tied], now=end, formula=shots.FORMULA)["invalid"] == 1
