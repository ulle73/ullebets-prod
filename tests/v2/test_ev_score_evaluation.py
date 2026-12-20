from __future__ import annotations

from datetime import UTC, datetime

import pytest

from ullebets_v2.ev_model.score_evaluation import (
    _evaluate_selection_clv,
    build_registered_policy_evaluation,
    build_score_policy_evaluation,
    filter_policy_scores,
    fingerprint_policy_registry,
)


@pytest.mark.parametrize("hour", [9, 10, 11])
def test_policy_clv_must_follow_the_actual_score_creation(hour):
    row = _score(model_id="v3", direction="over", probability=0.6, odds=2.0)
    report = _evaluate_selection_clv([row], closing_lines=[{
        "offer_key": row["offer_key"], "closing_over_odds": 1.8,
        "closing_snapshot_time": datetime(2026, 7, 30, hour, tzinfo=UTC),
        "closing_snapshot_label": "T_MINUS_10M",
    }])
    assert report["rows_with_clv"] == 0
    assert report["selected_bets"] == 1
    assert report["mean_clv_pct"] is None
    assert report["non_forward_comparisons"] == 1


def test_score_evaluation_reports_t30_without_using_it_for_official_clv() -> None:
    report = _evaluate_selection_clv(
        [
            {
                "offer_key": "offer-1",
                "direction": "over",
                "offered_odds": 2.0,
                "odds_snapshot_time": datetime(2026, 7, 30, 11, tzinfo=UTC),
                "score_created_at": datetime(2026, 7, 30, 12, tzinfo=UTC),
                "match_start_time": datetime(2026, 7, 30, 14, tzinfo=UTC),
            }
        ],
        closing_lines=[
            {
                "offer_key": "offer-1",
                "closing_snapshot_time": datetime(2026, 7, 30, 13, 30, tzinfo=UTC),
                "closing_snapshot_label": "T_MINUS_30M",
                "closing_quality": "t30_fallback",
                "closing_over_odds": 1.8,
            }
        ],
    )

    assert report["rows_with_clv"] == 0
    assert report["coverage_pct"] == 0.0
    assert report["fallback_t30_rows"] == 1
    assert report["fallback_t30_coverage_pct"] == 100.0


def test_score_evaluation_respects_explicit_promotion_clv_eligibility() -> None:
    report = _evaluate_selection_clv(
        [
            {
                "offer_key": "offer-1",
                "direction": "over",
                "offered_odds": 2.0,
                "odds_snapshot_time": datetime(2026, 7, 30, 11, tzinfo=UTC),
                "score_created_at": datetime(2026, 7, 30, 12, tzinfo=UTC),
                "match_start_time": datetime(2026, 7, 30, 14, tzinfo=UTC),
            }
        ],
        closing_lines=[
            {
                "offer_key": "offer-1",
                "closing_snapshot_time": datetime(2026, 7, 30, 13, 50, tzinfo=UTC),
                "closing_snapshot_label": "T_MINUS_10M",
                "closing_quality": "t10",
                "closing_is_official": True,
                "eligible_for_promotion_clv": False,
                "closing_over_odds": 1.8,
            }
        ],
    )

    assert report["rows_with_clv"] == 0
    assert report["coverage_pct"] == 0.0


def _score(
    *,
    model_id: str,
    direction: str,
    probability: float,
    odds: float,
    snapshot_key: str = "snap-1",
    created_hour: int = 11,
    stat_key: str = "cornerKicks",
    scope: str = "total",
) -> dict:
    return {
        "score_key": (
            f"{model_id}|{snapshot_key}|{stat_key}|{scope}|"
            f"{direction}"
        ),
        "model_id": model_id,
        "match_key": "match-1",
        "sample_key": (
            f"match-1|{stat_key}|ALL|{scope}"
        ),
        "side_key": (
            f"match-1|{stat_key}|ALL|{scope}|{direction}"
        ),
        "snapshot_key": snapshot_key,
        "offer_key": (
            f"match-1|{stat_key}|{scope}|ALL|10.5"
        ),
        "stat_key": stat_key,
        "period": "ALL",
        "scope": scope,
        "line_value": 10.5,
        "direction": direction,
        "offered_odds": odds,
        "predicted_win_probability": probability,
        "expected_roi_units": probability * odds - 1.0,
        "odds_snapshot_time": datetime(
            2026, 7, 30, 10, tzinfo=UTC
        ),
        "score_created_at": datetime(
            2026, 7, 30, created_hour, tzinfo=UTC
        ),
        "match_start_time": datetime(
            2026, 7, 30, 14, tzinfo=UTC
        ),
        "valid_for_policy_evaluation": True,
        "invalid_for_model": False,
    }


def test_score_policy_evaluation_settles_selected_sides_without_mutation() -> None:
    scores = [
        _score(
            model_id="v3",
            direction="over",
            probability=0.60,
            odds=2.0,
        ),
        _score(
            model_id="v3",
            direction="under",
            probability=0.40,
            odds=2.0,
        ),
        _score(
            model_id="v4",
            direction="over",
            probability=0.45,
            odds=2.0,
        ),
        _score(
            model_id="v4",
            direction="under",
            probability=0.55,
            odds=2.0,
        ),
    ]

    report = build_score_policy_evaluation(
        scores=scores,
        match_stats=[
            {
                "match_key": "match-1",
                "stat_key": "cornerKicks",
                "period": "ALL",
                "scope": "all",
                "actual_value": 12,
            }
        ],
        match_results=[
            {
                "match_key": "match-1",
                "home_score": 2,
                "away_score": 1,
            }
        ],
        model_ids=["v3", "v4"],
        minimum_ev=0.075,
        maximum_ev=0.25,
        bootstrap_iterations=100,
    )

    by_model = {
        row["model_id"]: row
        for row in report["models"]
    }
    assert by_model["v3"]["selected_bets"] == 1
    assert by_model["v3"]["settlement"]["win"] == 1
    assert by_model["v3"]["performance"]["roi_pct"] == 100.0
    assert by_model["v4"]["selected_bets"] == 1
    assert by_model["v4"]["settlement"]["loss"] == 1
    assert by_model["v4"]["performance"]["roi_pct"] == -100.0
    assert report["common_scored_markets"] == 1
    assert all("actual_value" not in row for row in scores)


def test_score_policy_freezes_first_eligible_batch_per_match() -> None:
    early_over = _score(
        model_id="v3",
        direction="over",
        probability=0.55,
        odds=2.0,
    )
    later_under = _score(
        model_id="v3",
        direction="under",
        probability=0.60,
        odds=2.0,
        snapshot_key="snap-2",
        created_hour=12,
    )

    report = build_score_policy_evaluation(
        scores=[early_over, later_under],
        match_stats=[
            {
                "match_key": "match-1",
                "stat_key": "cornerKicks",
                "period": "ALL",
                "scope": "all",
                "actual_value": 12,
            }
        ],
        match_results=[
            {
                "match_key": "match-1",
                "home_score": 1,
                "away_score": 0,
            }
        ],
        model_ids=["v3"],
        minimum_ev=0.075,
        maximum_ev=0.25,
        bootstrap_iterations=100,
    )

    model = report["models"][0]
    assert model["selected_bets"] == 1
    assert model["settlement"]["win"] == 1
    assert model["performance"]["roi_pct"] == 100.0


def test_registered_policy_filters_are_frozen_before_settlement() -> None:
    scores = [
        _score(
            model_id="v4",
            direction="over",
            probability=0.60,
            odds=2.0,
            stat_key="cornerKicks",
            scope="away",
        ),
        _score(
            model_id="v4",
            direction="over",
            probability=0.61,
            odds=2.0,
            stat_key="cornerKicks",
            scope="home",
        ),
        _score(
            model_id="v4",
            direction="over",
            probability=0.59,
            odds=2.0,
            stat_key="cornerKicks",
            scope="total",
        ),
        _score(
            model_id="v4",
            direction="over",
            probability=0.62,
            odds=2.0,
            stat_key="shotsOnGoal",
            scope="home",
        ),
    ]
    policies = [
        {
            "policy_id": "v4-corners-away-total",
            "model_id": "v4",
            "minimum_ev": 0.075,
            "maximum_ev": 0.25,
            "maximum_bets_per_match": 1,
            "filters": {
                "stat_keys": ["cornerKicks"],
                "scopes": ["away", "total"],
            },
        },
        {
            "policy_id": "v4-shots",
            "model_id": "v4",
            "minimum_ev": 0.075,
            "maximum_ev": 0.25,
            "filters": {
                "stat_keys": ["shotsOnGoal"],
            },
        },
    ]

    report = build_registered_policy_evaluation(
        scores=scores,
        match_stats=[],
        match_results=[],
        policies=policies,
        bootstrap_iterations=100,
    )
    by_policy = {
        row["policy_id"]: row
        for row in report["policies"]
    }

    assert (
        by_policy["v4-corners-away-total"]["selected_bets"]
        == 1
    )
    assert (
        by_policy["v4-corners-away-total"][
            "maximum_bets_per_match"
        ]
        == 1
    )
    assert by_policy["v4-shots"]["selected_bets"] == 1
    assert all(
        row["settlement"]["pending"] == 1
        for row in by_policy.values()
    )
    assert report["policy_registry_fingerprint"]


def test_policy_filter_any_of_keeps_only_supported_stat_directions() -> None:
    scores = [
        _score(
            model_id="v6",
            direction=direction,
            probability=0.60,
            odds=2.0,
            snapshot_key=f"{stat_key}-{direction}",
            stat_key=stat_key,
            scope="home",
        )
        for stat_key in (
            "cornerKicks",
            "shotsOnGoal",
            "totalShots",
            "fouls",
        )
        for direction in ("over", "under")
    ]

    filtered = filter_policy_scores(
        scores,
        {
            "periods": ["ALL"],
            "scopes": ["home", "away", "total"],
            "any_of": [
                {
                    "stat_keys": ["cornerKicks"],
                    "directions": ["over", "under"],
                },
                {
                    "stat_keys": ["shotsOnGoal", "totalShots"],
                    "directions": ["over"],
                },
            ],
        },
    )

    assert [
        (row["stat_key"], row["direction"])
        for row in filtered
    ] == [
        ("cornerKicks", "over"),
        ("cornerKicks", "under"),
        ("shotsOnGoal", "over"),
        ("totalShots", "over"),
    ]
def test_registry_fingerprint_covers_promotion_gate() -> None:
    registry = {
        "registry_id": "v1",
        "promotion_gate": {"minimum_settled_bets": 300},
        "policies": [{"policy_id": "primary"}],
    }
    changed = {
        **registry,
        "promotion_gate": {"minimum_settled_bets": 500},
    }

    assert fingerprint_policy_registry(
        registry
    ) != fingerprint_policy_registry(changed)
    assert fingerprint_policy_registry(registry) == (
        fingerprint_policy_registry(
            {
                "policies": [{"policy_id": "primary"}],
                "promotion_gate": {
                    "minimum_settled_bets": 300
                },
                "registry_id": "v1",
            }
        )
    )


def test_registered_policy_reports_clv_and_promotion_gate() -> None:
    policy = {
        "policy_id": "primary",
        "model_id": "v3",
        "minimum_ev": 0.075,
        "maximum_ev": 0.25,
        "filters": {"stat_keys": ["cornerKicks"]},
    }
    gate = {
        "minimum_settled_bets": 300,
        "minimum_match_clusters": 150,
        "minimum_clv_coverage_pct": 80,
        "require_positive_clustered_95pct_lower_bound": True,
        "require_positive_mean_clv": True,
        "require_multiple_comparison_adjusted_p_below": 0.05,
        "require_zero_timing_outcome_duplicate_feature_audit_errors": True,
    }

    report = build_registered_policy_evaluation(
        scores=[
            _score(
                model_id="v3",
                direction="over",
                probability=0.60,
                odds=2.0,
            )
        ],
        match_stats=[],
        match_results=[],
        closing_lines=[
            {
                "offer_key": (
                    "match-1|cornerKicks|total|ALL|10.5"
                ),
                "closing_snapshot_time": datetime(
                    2026, 7, 30, 13, 50, tzinfo=UTC
                ),
                "closing_snapshot_label": "T_MINUS_10M",
                "match_start_time": datetime(
                    2026, 7, 30, 14, tzinfo=UTC
                ),
                "closing_over_odds": 1.80,
                "closing_under_odds": 2.00,
            }
        ],
        policies=[policy],
        promotion_gate=gate,
        multiple_comparison_family_size=10,
        bootstrap_iterations=100,
    )
    row = report["policies"][0]

    assert row["clv"]["coverage_pct"] == 100.0
    assert row["clv"]["mean_clv_pct"] == pytest.approx(
        11.1111111111
    )
    assert (
        row["promotion_gate"]["eligible_for_promotion"]
        is False
    )
    assert row["promotion_gate"]["status"] == (
        "insufficient_evidence"
    )


def test_registered_policy_excludes_out_of_domain_scores() -> None:
    score = _score(
        model_id="v3",
        direction="over",
        probability=0.60,
        odds=2.0,
    )
    score["feature_values"] = {
        "league_name_normalized": "Brasileirão Série A",
        "period": "ALL",
        "scope": "total",
        "stat_key": "cornerKicks",
    }

    report = build_registered_policy_evaluation(
        scores=[score],
        match_stats=[],
        match_results=[],
        policies=[
            {
                "policy_id": "primary",
                "model_id": "v3",
                "minimum_ev": 0.075,
                "maximum_ev": 0.25,
                "filters": {"stat_keys": ["cornerKicks"]},
            }
        ],
        training_domain_by_model={
            "v3": {
                "league_name_normalized": ("Serie A",),
                "period": ("ALL",),
                "scope": ("total",),
                "stat_key": ("cornerKicks",),
            }
        },
        bootstrap_iterations=100,
    )
    row = report["policies"][0]

    assert row["scores"] == 1
    assert row["in_domain_scores"] == 0
    assert row["selected_bets"] == 0
    assert row["domain"]["status"] == (
        "out_of_domain_scores_excluded"
    )
    assert row["domain"]["unknown_category_counts"] == {
        "league_name_normalized": {
            "Brasileirão Série A": 1
        }
    }
