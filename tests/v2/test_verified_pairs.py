from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from tests.v2.test_adaptive_ev import NOW, score, training
from tests.v2.test_formula_journal_results import _closing, _results, _stats
from tests.v2.test_shot_calibration import shot, train
from ullebets_v2.ev_model import adaptive, shot_calibration as shots
from ullebets_v2.ev_model.adaptive_evaluation import evaluate, VERIFIED_CORNER, VERIFIED_SHOT
from ullebets_v2.ev_model.training_receipts import verified_inputs
from ullebets_v2.formula_journal.observations import immutable_observation_fingerprint
from ullebets_v2.formula_journal.results import build_formula_result_docs, _result_fingerprint


@pytest.fixture
def runner(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts/forward_v2"))
    import train_verified_ev
    return train_verified_ev


def sample(version):
    rows, results, stats = train(200) if version == shots.VERSION else training()
    model = adaptive.fit(rows, results, stats, cutoff=NOW, version=version, artifact_sha="abc")
    model.update(fitted_at=NOW)
    model["_id"] = adaptive.model_fingerprint(model)
    return model, (rows, results, stats, "abc", {"scores": len(rows)})


@pytest.mark.parametrize("version,formula", [(adaptive.VERSION, VERIFIED_CORNER), (shots.VERSION, VERIFIED_SHOT)])
def test_two_fits_share_market_and_settlement_but_cannot_be_substituted(runner, version, formula):
    reference, inputs = sample(version)
    accepted = {r["match_key"] for r in inputs[0] if r["stat_key"] != "totalShots"}
    pair = runner.fit_pair(reference, inputs, accepted)
    pair["fitted_at"] = NOW + timedelta(minutes=10)
    pair["_id"] = adaptive.model_fingerprint(pair)
    start = NOW + timedelta(hours=4)
    future = (shot if version == shots.VERSION else score)(0, start)
    future["match_key"] = "match-1"
    if version == shots.VERSION:
        assert pair["trained_stats"] == ["shotsOnGoal"] and pair["matches"] == 100
        assert not adaptive.predict([shot(1, start)], pair, now=start - timedelta(minutes=1), fixtures={})

    def predict(*models):
        return adaptive.predict_asof([future], list(models), now=future["score_created_at"], fixtures={})

    original, row = predict(reference, pair)
    assert row["formula_id"] == formula
    assert row["artifact_sha256"] == pair["_id"]
    assert row["reference_fit_id"] == original["artifact_sha256"]
    assert row["reference_probability"] == original["predicted_win_probability"]
    assert row["observation_key"] != original["observation_key"]
    assert row["observation_fingerprint_sha256"] == immutable_observation_fingerprint(row)
    late = dict(pair, fitted_at=future["odds_snapshot_time"])
    late["_id"] = adaptive.model_fingerprint(late)
    assert not predict(late)
    suspended = dict(pair, status="insufficient_history", fitted_at=NOW + timedelta(hours=1))
    suspended["_id"] = adaptive.model_fingerprint(suspended)
    assert not predict(pair, suspended)
    with pytest.raises(ValueError, match="Mismatched"):
        predict({**pair, "matches": 9999})

    end = start + timedelta(hours=4)
    [result] = build_formula_result_docs(
        observations=[row], match_stats_canonical=[{**_stats()[0], "stat_key": row["stat_key"]}],
        match_results_canonical=_results(), refreshed_at=end,
        closing_line_docs=[{**_closing()[0], "stat_key": row["stat_key"],
                            "closing_snapshot_time": start - timedelta(minutes=10)}])
    grades = []
    report = evaluate([result, result], now=end, formula=formula, on_grade=grades.append)
    assert grades == [result] and report["invalid"] == 1
    pending = dict(result, settlement_status="pending_result")
    pending["result_fingerprint_sha256"] = _result_fingerprint(pending)
    assert evaluate([pending], now=end, formula=formula, on_grade=grades.append)["pending"] == 1
    assert grades == [result]
    report = evaluate([result], now=end, formula=formula)
    assert report["paired_rows"] == 1 and report["invalid"] == 0
    assert report["brier"]["reference"] == pytest.approx((1 - row["reference_probability"]) ** 2)
    [market] = [r for r in report["market_diagnostics"] if r["paired_rows"]]
    assert market["brier"] == report["brier"] and market["stat_key"] == row["stat_key"]
    if version == shots.VERSION:
        assert report["brier"]["reference_control"] == pytest.approx(
            (1 - original["price_control_probability"]) ** 2)
    result["reference_probability"] = row["predicted_win_probability"]
    result["result_fingerprint_sha256"] = _result_fingerprint(result)
    assert not evaluate([result], now=end, formula=formula)["gates"]["brier"]
    del result["reference_fit_id"]
    result["result_fingerprint_sha256"] = _result_fingerprint(result)
    assert evaluate([result], now=end, formula=formula)["invalid"] == 1


def test_training_rejects_changed_parent_population_before_raw_capture():
    reference, inputs = sample(adaptive.VERSION)
    inputs[0].pop()
    with pytest.raises(ValueError, match="digest"):
        verified_inputs(None, reference, inputs)


def test_training_dry_run_deduplication_and_database_guard(runner, monkeypatch):
    reference, inputs = sample(adaptive.VERSION)
    class Models:
        latest = None

        def find_one(self, query, sort):
            return reference if query["version"] == adaptive.VERSION else self.latest

        def insert_one(self, doc):
            self.latest = doc

    class DB(dict):
        name = "app"

    models = Models()
    db = DB({runner.ADAPTIVE_EV_MODELS: models})
    monkeypatch.setattr(runner, "training_inputs", lambda *args, **kwargs: inputs)
    monkeypatch.setattr(runner, "verified_inputs", lambda *args: (set(), {}))
    monkeypatch.setattr(runner, "datetime", SimpleNamespace(now=lambda tz: NOW + timedelta(hours=1)))
    model = runner.train(db, adaptive.VERSION, dry_run=True)["model"]
    assert model["status"] == "insufficient_history" and models.latest is None
    with pytest.raises(ValueError, match="database"):
        runner.train(db, adaptive.VERSION, dry_run=False)
    assert models.latest is None
    db.name = "ullebets_v2"
    runner.train(db, adaptive.VERSION, dry_run=False)
    assert models.latest == model
    assert runner.train(db, adaptive.VERSION, dry_run=False)["status"] == "unchanged"
