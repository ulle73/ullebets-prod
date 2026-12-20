from __future__ import annotations

from datetime import UTC, datetime
import math

import pandas as pd
import pytest

from ullebets_v2.ev_model.forward_scores import (
    _sha256_json,
    _score_fingerprint,
    audit_forward_score_docs,
    build_forward_score_docs,
    persist_forward_score_docs,
)


class FakeCollection:
    def __init__(self) -> None:
        self.rows: dict[str, dict] = {}

    def find(self, query, projection):
        return [self.rows[key] for key in query["score_key"]["$in"] if key in self.rows]

    def insert_many(self, docs, *, ordered):
        from types import SimpleNamespace
        assert not ordered and len(docs) <= 50
        for doc in docs:
            assert doc["score_key"] not in self.rows
            self.rows[doc["score_key"]] = dict(doc)
        return SimpleNamespace(inserted_ids=[doc["score_key"] for doc in docs])


def _score_frame() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "sample_key": "m1|cornerKicks|ALL|total",
                "side_key": "m1|cornerKicks|ALL|total|under",
                "exposure_match_id": "m1",
                "match_key": "m1",
                "snapshot_key": "snap-1",
                "offer_key": "offer-1",
                "stat_key": "cornerKicks",
                "period": "ALL",
                "scope": "total",
                "direction": "under",
                "line_value": 10.5,
                "offered_odds": 1.95,
                "market_fair_probability_over": 0.48,
                "predicted_win_probability": 0.58,
                "expected_roi_units": 0.131,
                "odds_snapshot_time": "2026-07-30T10:00:00Z",
                "match_start_time": "2026-07-30T14:00:00Z",
                "history_role_attack_10": 5.2,
            }
        ]
    )


def test_frozen_shot_history_is_reused_only_for_exact_quote_and_model() -> None:
    from scripts.forward_v2.score_ev_shadow_model import _restore_shot_history
    from tests.v2.test_read_api_contracts import MemoryCollection

    original = _score_frame().assign(stat_key="totalShots", direction="over", history_role_attack_10=math.nan)
    docs = build_forward_score_docs(
        original, model_id="model-v3", artifact_sha256="hash", training_end="2026-05-24",
        feature_columns=["history_role_attack_10"], created_at=datetime(2026, 7, 30, 11, tzinfo=UTC),
    )
    db = {"ev_model_scores": MemoryCollection(docs)}
    new = original.assign(history_role_attack_10=12.0, offered_odds=1.98)
    frame = pd.concat([new, new.assign(snapshot_key="new")], ignore_index=True)
    assert _restore_shot_history(db, frame, model_id="model-v3", digest="other") == 0
    assert _restore_shot_history(db, frame, model_id="model-v3", digest="hash") == 1
    assert pd.isna(frame.iloc[0].history_role_attack_10)
    assert frame.iloc[1].history_role_attack_10 == 12.0
    assert frame.iloc[0].offered_odds == 1.98
    db["ev_model_scores"].rows[0]["predicted_win_probability"] = 0.99
    with pytest.raises(ValueError, match="Invalid frozen shot inputs"):
        _restore_shot_history(db, frame, model_id="model-v3", digest="hash")


def test_forward_score_docs_freeze_features_without_outcomes() -> None:
    docs = build_forward_score_docs(
        _score_frame(),
        model_id="model-v3",
        artifact_sha256="artifact-hash",
        training_end="2026-05-24",
        feature_columns=["history_role_attack_10"],
        created_at=datetime(2026, 7, 30, 11, 0, tzinfo=UTC),
    )

    assert len(docs) == 1
    row = docs[0]
    assert row["score_key"] == "model-v3|snap-1|under"
    assert row["feature_values"] == {
        "history_role_attack_10": 5.2
    }
    assert row["market_side_probability"] == pytest.approx(0.52)
    assert row["score_created_at"] < row["match_start_time"]
    assert "actual_value" not in row


def test_forward_score_docs_reject_outcomes_and_future_snapshots() -> None:
    with_outcome = _score_frame()
    with_outcome["actual_value"] = 9.0
    with pytest.raises(ValueError, match="target outcomes"):
        build_forward_score_docs(
            with_outcome,
            model_id="model-v3",
            artifact_sha256="artifact-hash",
            training_end="2026-05-24",
            feature_columns=["history_role_attack_10"],
            created_at=datetime(2026, 7, 30, 11, 0, tzinfo=UTC),
        )

    with pytest.raises(ValueError, match="available before score"):
        build_forward_score_docs(
            _score_frame(),
            model_id="model-v3",
            artifact_sha256="artifact-hash",
            training_end="2026-05-24",
            feature_columns=["history_role_attack_10"],
            created_at=datetime(2026, 7, 30, 9, 0, tzinfo=UTC),
        )


def test_forward_scores_are_immutable_and_idempotent() -> None:
    docs = build_forward_score_docs(
        _score_frame(),
        model_id="model-v3",
        artifact_sha256="artifact-hash",
        training_end="2026-05-24",
        feature_columns=["history_role_attack_10"],
        created_at=datetime(2026, 7, 30, 11, 0, tzinfo=UTC),
    )
    collection = FakeCollection()

    first = persist_forward_score_docs(collection, docs)
    second = persist_forward_score_docs(collection, docs)

    assert first == {
        "inserted": 1,
        "existing": 0,
        "conflicts": 0,
        "precision_equivalent_existing": 0,
    }
    assert second == {
        "inserted": 0,
        "existing": 1,
        "conflicts": 0,
        "precision_equivalent_existing": 0,
    }

    changed = [{**docs[0], "expected_roi_units": 0.5}]
    changed[0]["score_fingerprint_sha256"] = _score_fingerprint(changed[0])
    with pytest.raises(RuntimeError, match="immutable score conflict"):
        persist_forward_score_docs(collection, changed)


def test_forward_scores_reuse_machine_precision_equivalent_score_without_overwrite() -> None:
    docs = build_forward_score_docs(
        _score_frame(),
        model_id="model-v3",
        artifact_sha256="artifact-hash",
        training_end="2026-05-24",
        feature_columns=["history_role_attack_10"],
        created_at=datetime(2026, 7, 30, 11, 0, tzinfo=UTC),
    )
    stored = {
        **docs[0],
        "predicted_win_probability": math.nextafter(
            docs[0]["predicted_win_probability"],
            math.inf,
        ),
        "expected_roi_units": math.nextafter(
            docs[0]["expected_roi_units"],
            math.inf,
        ),
        "odds_snapshot_time": docs[0]["odds_snapshot_time"].replace(tzinfo=None),
        "match_start_time": docs[0]["match_start_time"].replace(tzinfo=None),
        "feature_values": {
            **docs[0]["feature_values"],
            "history_role_attack_10": math.nextafter(
                docs[0]["feature_values"]["history_role_attack_10"],
                math.inf,
            ),
        },
    }
    stored["feature_fingerprint_sha256"] = _sha256_json(
        stored["feature_values"]
    )
    stored["score_fingerprint_sha256"] = _score_fingerprint(stored)
    collection = FakeCollection()
    collection.rows[stored["score_key"]] = stored

    metrics = persist_forward_score_docs(collection, docs)

    assert metrics == {
        "inserted": 0,
        "existing": 1,
        "conflicts": 0,
        "precision_equivalent_existing": 1,
    }
    assert collection.rows[stored["score_key"]] == stored


def test_forward_score_audit_detects_timing_outcome_and_fingerprint_risks() -> None:
    valid = build_forward_score_docs(
        _score_frame(),
        model_id="model-v3",
        artifact_sha256="artifact-hash",
        training_end="2026-05-24",
        feature_columns=["history_role_attack_10"],
        created_at=datetime(2026, 7, 30, 11, 0, tzinfo=UTC),
    )[0]
    invalid = {
        **valid,
        "score_key": "model-v3|snap-2|under",
        "score_created_at": datetime(
            2026, 7, 30, 15, 0, tzinfo=UTC
        ),
        "actual_value": 9.0,
        "expected_roi_units": 0.5,
    }

    report = audit_forward_score_docs(
        [valid, invalid, valid],
        model_id="model-v3",
    )

    assert report["scores"] == 3
    assert report["valid_scores"] == 1
    assert report["invalid_scores"] == 2
    assert report["timing"]["violations"] == 1
    assert report["timing"]["outcome_mutation_rows"] == 1
    assert report["integrity"]["duplicate_score_keys"] == 1
    assert report["integrity"]["fingerprint_mismatches"] == 1
    assert report["status"] == "warn"
