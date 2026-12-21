from __future__ import annotations

from copy import deepcopy
from http import HTTPStatus

from ullebets_v2.formula_journal.performance import VERSION, build_projection
from ullebets_v2.read_api.http import dispatch_get
from ullebets_v2.storage.collections import FORMULA_PERFORMANCE, FORMULA_RESULTS


class FakeCursor(list):
    def sort(self, spec):
        rows = list(self)
        for field, direction in reversed(spec):
            rows.sort(key=lambda row: row.get(field) or "", reverse=direction < 0)
        return FakeCursor(rows)


class FakeCollection:
    def __init__(self, rows=()) -> None:
        self.rows = [deepcopy(row) for row in rows]

    @staticmethod
    def _matches(row: dict, query: dict) -> bool:
        for key, expected in query.items():
            actual = row.get(key)
            if isinstance(expected, dict):
                if "$in" in expected and actual not in expected["$in"]:
                    return False
                if "$ne" in expected and actual == expected["$ne"]:
                    return False
            elif actual != expected:
                return False
        return True

    def find(self, query=None, projection=None):
        rows = [deepcopy(row) for row in self.rows if self._matches(row, query or {})]
        if projection:
            included = {key for key, value in projection.items() if value and key != "_id"}
            if included:
                rows = [{key: row.get(key) for key in included} for row in rows]
        return FakeCursor(rows)

    def find_one(self, query, projection=None, sort=None):
        return next(iter(self.find(query, projection).sort(sort or [])), None)


class FakeDatabase(dict):
    def __getitem__(self, key):
        return self.get(key, FakeCollection())


def _row(
    *,
    key: str,
    match_key: str,
    formula_id: str = "js:evPct",
    formula_label: str = "Basformel",
    stat_key: str = "cornerKicks",
    checkpoint: str = "T_MINUS_2H",
    result: str = "win",
    probability: float = 0.6,
    pnl: float = 1.0,
    clv: float = 5.0,
    beat_closing: bool = True,
) -> dict:
    return {
        "observation_key": key,
        "formula_id": formula_id,
        "formula_label": formula_label,
        "formula_family": "heuristic" if formula_id.startswith("js:") else "frozen_ml",
        "source_type": "js_formula" if formula_id.startswith("js:") else "frozen_ml_model",
        "match_key": match_key,
        "league_key": "premier-league",
        "league_name": "Premier League",
        "stat_key": stat_key,
        "scope": "total",
        "period": "ALL",
        "direction": "over",
        "snapshot_label": checkpoint,
        "settlement_status": "settled",
        "settlement_result": result,
        "settlement_valid_for_calibration": result in {"win", "loss"},
        "predicted_win_probability": probability,
        "expected_roi_units": 0.10,
        "is_positive_ev": True,
        "valid_for_comparison": True,
        "valid_for_performance": True,
        "shadow_stake_units": 1.0,
        "stake_units": 1.0,
        "pnl_units": pnl,
        "official_clv": True,
        "clv_status": "tracked",
        "clv_pct": clv,
        "beat_closing_line": beat_closing,
    }


def _database() -> FakeDatabase:
    return FakeDatabase(
        {
            FORMULA_RESULTS: FakeCollection(
                [
                    _row(key="a", match_key="match-a"),
                    _row(
                        key="b",
                        match_key="match-b",
                        result="loss",
                        pnl=-1.0,
                        clv=-1.0,
                        beat_closing=False,
                    ),
                    _row(
                        key="c",
                        match_key="match-c",
                        formula_id="ml:v6",
                        formula_label="V6",
                        stat_key="totalShots",
                        checkpoint="T_MINUS_3D",
                    ),
                ]
            )
        }
    )


def test_read_projection_has_full_parity_including_filters_and_unique_matches():
    database = _database()
    rows = database[FORMULA_RESULTS].rows
    rows += [
        {**rows[1], "stake_units": 0.0, "pnl_units": 0.0, "valid_for_performance": False},
        {**rows[2], "match_key": "match-a", "clv_pct": None, "official_clv": False},
        {**rows[0], "settlement_status": "pending_result", "settlement_result": None,
         "settlement_valid_for_calibration": False, "pnl_units": 0},
    ]
    documents = [build_projection(key, [r for r in rows if r["match_key"] == key])
                 for key in ("match-a", "match-b", "match-c")]
    views = FakeDatabase({FORMULA_PERFORMANCE: FakeCollection([
        *documents, {"_id": VERSION, "complete": True},
    ])})
    for query in ({}, {"mode": ["all_scores"]}, {"mode": ["all_scores"], "stat": ["cornerKicks"]},
                  {"status": ["open"]}, {"status": ["won"], "checkpoint": ["T_MINUS_2H"]},
                  {"formula": ["ml:v6"]}, {"offset": ["1"], "limit": ["1"]}):
        _, expected = dispatch_get(database, "/api/v1/formula-performance", query)
        _, actual = dispatch_get(views, "/api/v1/formula-performance", query)
        assert actual == {**expected, "generatedAt": actual["generatedAt"]}


def test_status_filter_uses_whole_match_totals_and_details_only_for_ambiguous_matches():
    rows = [
        _row(key="a", match_key="done"),
        _row(key="b", match_key="mixed"),
        {**_row(key="c", match_key="mixed"), "settlement_status": "missing_actual",
         "settlement_result": None, "valid_for_performance": False},
        {**_row(key="d", match_key="pending"), "settlement_status": "pending_result",
         "settlement_result": None, "valid_for_performance": False},
        {**_row(key="e", match_key="excluded"), "settlement_status": "excluded",
         "settlement_result": None, "valid_for_performance": False},
    ]
    docs = [build_projection(key, [r for r in rows if r["match_key"] == key])
            for key in ("done", "mixed", "pending", "excluded")]
    for doc in docs:
        if doc["match_key"] == "done":
            doc["detail"] = b"must not need to decode every settled row"
    views = FakeDatabase({FORMULA_PERFORMANCE: FakeCollection([*docs, {"_id": VERSION, "complete": True}])})
    source = FakeDatabase({FORMULA_RESULTS: FakeCollection(rows)})
    for status in ("settled", "open", "excluded"):
        for mode in ("all_scores", "positive_ev"):
            query = {"mode": [mode], "status": [status]}
            code, expected = dispatch_get(source, "/api/v1/formula-performance", query)
            actual_code, actual = dispatch_get(views, "/api/v1/formula-performance", query)
            assert code == actual_code == HTTPStatus.OK
            assert actual == {**expected, "generatedAt": actual["generatedAt"]}


def test_filtered_totals_count_shared_fixture_once_across_formulas():
    rows = [
        _row(key="a", match_key="shared", probability=0.8),
        _row(key="b", match_key="shared", formula_id="ml:v6", formula_label="V6",
             probability=0.3, result="loss", pnl=-1.0, clv=-1.0, beat_closing=False),
        _row(key="c", match_key="different", stat_key="totalShots"),
    ]
    views = FakeDatabase({FORMULA_PERFORMANCE: FakeCollection([
        build_projection("shared", rows[:2]), build_projection("different", rows[2:]),
        {"_id": VERSION, "complete": True},
    ])})
    status, payload = dispatch_get(
        views, "/api/v1/formula-performance", {"stat": ["cornerKicks"], "status": ["settled"]},
    )
    assert status == HTTPStatus.OK
    summary = payload["summary"]
    assert len(payload["groups"]) == 2
    assert summary["uniqueMatches"] == 1
    assert summary["settledBets"] == 2
    assert summary["roiPct"] == 0.0
    assert summary["averageClvPct"] == 2.0
    assert summary["brierScore"] == 0.065
    assert payload["facets"]["leagues"] == [
        {"value": "premier-league", "label": "Premier League", "count": 2},
    ]


def test_adaptive_forward_evidence_is_separate_from_filtered_formula_results():
    from datetime import UTC, datetime
    from ullebets_v2.ev_model.adaptive import FORMULA, VERSION as fit_version
    from ullebets_v2.read_api.formula_performance import _adaptive_evidence
    from tests.v2.test_read_api_contracts import MemoryCollection, MemoryDatabase

    now = datetime.now(UTC)
    db = MemoryDatabase(adaptive_ev_models=MemoryCollection([{
        "version": fit_version, "status": "shadow_only", "fitted_at": now,
        "matches": 130, "rows": 5396, "v6_weight": 0.0,
    }]))
    assert _adaptive_evidence(db)["evaluation"] is None
    db["job_runs"] = MemoryCollection([{
        "job_name": "refresh_formula_results", "status": "succeeded", "started_at": now,
        "metrics": {"adaptive_forward": {
            "formula_id": FORMULA, "as_of": now, "paired_matches": 1, "paired_rows": 36,
            "selections": 0, "selection_matches": 0, "roi_units": None, "mean_clv_pct": None,
            "brier": {"adaptive": 0.25, "market": 0.25, "v6": 0.28}, "invalid": 0,
            "pending": 522, "status": "unproven",
        }},
    }])
    data = _adaptive_evidence(db)
    assert data["trainingMatches"] == 130 and data["v6Weight"] == 0
    assert data["evaluation"]["pairedMatches"] == 1
    assert data["evaluation"]["roi"] is None and not data["evaluation"]["reviewRequired"]
    assert data["evaluation"]["gates"] is None and data["evaluation"]["selectionMarkets"] is None


def test_shot_fit_and_control_use_only_their_own_forward_report():
    from datetime import UTC, datetime
    from ullebets_v2.ev_model import shot_calibration as shots
    from ullebets_v2.ev_model.adaptive_evaluation import evaluate
    from ullebets_v2.read_api.formula_performance import _adaptive_evidence
    from tests.v2.test_read_api_contracts import MemoryCollection, MemoryDatabase

    now = datetime.now(UTC)
    db = MemoryDatabase(adaptive_ev_models=MemoryCollection([{
        "version": shots.VERSION, "status": "shadow_only", "fitted_at": now,
        "matches": 115, "rows": 1000, "trained_stats": ["shotsOnGoal"],
    }]), job_runs=MemoryCollection([{
        "job_name": "refresh_formula_results", "status": "succeeded", "started_at": now,
        "metrics": {"shot_forward": evaluate([], now=now, formula=shots.FORMULA)},
    }]))
    assert _adaptive_evidence(db) is None
    data = _adaptive_evidence(db, shot_model=True)
    assert data["v6Weight"] is None and data["trainedStats"] == ["shotsOnGoal"]
    assert data["evaluation"]["brier"]["control"] is None
    assert data["evaluation"]["selectionMarkets"] == 0
    assert data["evaluation"]["earlier"] == data["evaluation"]["official"] == 0
    assert data["evaluation"]["roiLower95"] is None and data["evaluation"]["adjustedP"] is None
    assert data["evaluation"]["gates"] == {
        "sample": False, "closing": False, "brier": False, "roi": False, "integrity": True,
    }
    assert data["evaluation"]["roi"] is None


def test_policy_panel_uses_registered_roles_and_ignores_legacy_close_metrics():
    from datetime import UTC, datetime
    from ullebets_v2.read_api.formula_performance import _policy_evidence
    from tests.v2.test_read_api_contracts import MemoryCollection, MemoryDatabase

    row = {
        "policy_id": "v3_all_targets_primary", "selected_bets": 8, "settlement": {"settled": 7},
        "performance": {"roi_pct": -10}, "clv": {"mean_clv_pct": 1.0, "rows_with_clv": 2},
        "cluster_bootstrap": {"clusters": 4, "low_95_pct": -30, "high_95_pct": 10},
        "promotion_gate": {"eligible_for_promotion": False},
    }
    db = MemoryDatabase(audit_reports=MemoryCollection([{
        "audit_type": "ev_score_policy_evaluation", "scope_key": "v3_vs_v4_shadow",
        "generated_at": datetime.now(UTC), "metrics": {"registered_policy_evaluation": {
            "policies": [dict(row, policy_id="diagnostic", performance={"roi_pct": 50}), row],
        }},
    }]))
    data = _policy_evidence(db)
    assert data["evaluated"] == 2 and data["passed"] == 0
    assert len(data["policies"]) == 1 and data["policies"][0]["roiPct"] == -10
    assert data["policies"][0]["official"] is None
    row["clv"]["non_forward_comparisons"] = 1
    assert _policy_evidence(db)["policies"][0]["official"] == 2


def test_formula_performance_filters_checkpoint_and_reports_clustered_evidence() -> None:
    status, payload = dispatch_get(
        _database(),
        "/api/v1/formula-performance",
        {"stat": ["cornerKicks"], "checkpoint": ["T_MINUS_2H"]},
    )

    assert status == HTTPStatus.OK
    assert payload["summary"]["observations"] == 2
    assert payload["summary"]["settled"] == 2
    assert payload["summary"]["uniqueMatches"] == 2
    assert payload["summary"]["stakeUnits"] == 2.0
    assert payload["summary"]["pnlUnits"] == 0.0
    assert payload["summary"]["roiPct"] == 0.0
    assert payload["summary"]["officialClvObservations"] == 2
    assert payload["summary"]["averageClvPct"] == 2.0
    assert payload["summary"]["clvBeatRatePct"] == 50.0
    assert len(payload["groups"]) == 1
    group = payload["groups"][0]
    assert group["formulaId"] == "js:evPct"
    assert group["uniqueMatches"] == 2
    assert group["evidenceLevel"] == "early"
    assert group["brierScore"] == 0.26
    assert group["logLoss"] == 0.7136


def test_formula_performance_facets_preserve_labels_and_server_pagination() -> None:
    status, payload = dispatch_get(
        _database(),
        "/api/v1/formula-performance",
        {"limit": ["1"], "offset": ["0"]},
    )

    assert status == HTTPStatus.OK
    assert payload["page"] == {"limit": 1, "offset": 0, "hasMore": True}
    assert payload["facets"]["formulas"] == [
        {"value": "js:evPct", "label": "Basformel", "count": 2},
        {"value": "ml:v6", "label": "V6", "count": 1},
    ]
    assert payload["facets"]["stats"] == [
        {"value": "cornerKicks", "label": "cornerKicks", "count": 2},
        {"value": "totalShots", "label": "totalShots", "count": 1},
    ]
    assert len(payload["groups"]) == 1


def test_formula_performance_all_scores_mode_keeps_non_positive_rows_but_default_does_not() -> None:
    database = _database()
    negative = _row(key="negative", match_key="match-negative")
    negative.update(
        {
            "is_positive_ev": False,
            "valid_for_performance": False,
            "shadow_stake_units": 0.0,
            "stake_units": 0.0,
            "pnl_units": 0.0,
        }
    )
    database[FORMULA_RESULTS].rows.append(negative)

    _, default_payload = dispatch_get(
        database, "/api/v1/formula-performance", {}
    )
    _, all_payload = dispatch_get(
        database,
        "/api/v1/formula-performance",
        {"mode": ["all_scores"]},
    )

    assert default_payload["summary"]["observations"] == 3
    assert all_payload["summary"]["observations"] == 4


def test_open_shadow_bet_never_renders_zero_roi_before_settlement() -> None:
    pending = _row(key="pending", match_key="match-pending")
    pending.update(
        {
            "settlement_status": "pending_result",
            "settlement_result": None,
            "settlement_valid_for_calibration": False,
            "pnl_units": 0.0,
            "official_clv": False,
            "clv_pct": None,
            "beat_closing_line": None,
        }
    )
    database = FakeDatabase({FORMULA_RESULTS: FakeCollection([pending])})

    _, payload = dispatch_get(database, "/api/v1/formula-performance", {})

    assert payload["summary"]["shadowBets"] == 1
    assert payload["summary"]["settledBets"] == 0
    assert payload["summary"]["stakeUnits"] == 0.0
    assert payload["summary"]["pnlUnits"] == 0.0
    assert payload["summary"]["roiPct"] is None
