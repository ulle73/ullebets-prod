from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from ullebets_v2.formula_journal.recovery import JOB, pending_matches, resume_formula_results
from ullebets_v2.formula_journal.results import (
    FormulaResultConflict,
    build_formula_result_docs,
    persist_formula_results,
    refresh_formula_results,
)
from ullebets_v2.storage.collections import (
    CLOSING_LINES,
    FORMULA_OBSERVATIONS,
    FORMULA_RESULTS,
    MATCH_RESULTS_CANONICAL,
    MATCH_STATS_CANONICAL,
)


NOW = datetime(2026, 8, 23, 21, 0, tzinfo=UTC)
KICKOFF = NOW - timedelta(hours=3)
SNAPSHOT = KICKOFF - timedelta(hours=2)


def _observation(
    *,
    key: str = "obs-1",
    positive: bool = True,
    valid: bool = True,
    direction: str = "over",
) -> dict:
    return {
        "observation_key": key,
        "source_type": "js_formula",
        "formula_id": "js:evPct",
        "formula_label": "Basformel",
        "formula_family": "heuristic",
        "formula_version": "a" * 64,
        "observation_schema_version": "js-v3",
        "match_key": "match-1",
        "league_key": "premier-league",
        "league_name": "Premier League",
        "home_team_name": "Arsenal",
        "away_team_name": "Bournemouth",
        "snapshot_key": "snapshot-1",
        "offer_key": "offer-1",
        "snapshot_label": "T_MINUS_2H",
        "snapshot_type": "forward",
        "odds_snapshot_time": SNAPSHOT,
        "prediction_created_at": SNAPSHOT,
        "match_start_time": KICKOFF,
        "stat_key": "cornerKicks",
        "scope": "total",
        "period": "ALL",
        "direction": direction,
        "line_value": 4.5,
        "offered_odds": 2.0,
        "predicted_win_probability": 0.55,
        "expected_roi_units": 0.10 if positive else -0.10,
        "expected_ev_pct": 10.0 if positive else -10.0,
        "domain_status": "formula_emitted",
        "valid_for_comparison": valid,
        "is_positive_ev": positive,
        "shadow_stake_units": 1.0 if positive and valid else 0.0,
        "exclusion_reason": None if positive and valid else "not_positive_ev",
    }


def _stats(actual: float = 6) -> list[dict]:
    return [
        {
            "match_key": "match-1",
            "stat_key": "cornerKicks",
            "period": "ALL",
            "scope": "total",
            "actual_value": actual,
        }
    ]


def _results() -> list[dict]:
    return [{"match_key": "match-1", "home_score": 2, "away_score": 1}]


def _closing() -> list[dict]:
    return [
        {
            "closing_key": "offer-1",
            "offer_key": "offer-1",
            "match_key": "match-1",
            "stat_key": "cornerKicks",
            "period": "ALL",
            "scope": "total",
            "line": 4.5,
            "opening_over_odds": 2.1,
            "latest_over_odds": 1.8,
            "closing_over_odds": 1.8,
            "closing_snapshot_label": "T_MINUS_10M",
            "closing_snapshot_time": KICKOFF - timedelta(minutes=10),
            "closing_quality": "t10",
            "closing_age_minutes": 10,
            "prematch_observation_count": 4,
            "price_history": [],
        }
    ]


def test_settlement_queue_prioritizes_actuals_and_prices_and_rechecks_overlaps():
    now = datetime(2026, 12, 20, 15, tzinfo=UTC)
    starts = {
        "new_quote": now + timedelta(hours=5),
        "close": now + timedelta(minutes=9),
        "actual": now - timedelta(hours=3),
        "archive": now - timedelta(days=30),
        "stable": now - timedelta(hours=4),
    }
    before = now - timedelta(minutes=5)
    during = now - timedelta(minutes=3)
    after = now - timedelta(minutes=1)
    db = {
        "fixtures_canonical": FakeCollection([
            {"match_key": k, "start_time": v} for k, v in starts.items()
        ]),
        "job_runs": FakeCollection([
            *[{"job_name": JOB, "match_key": k, "kickoff": starts[k],
               "started_at": before, "finished_at": after, "pending": 0}
              for k in ("actual", "close", "stable")],
            {"job_name": "formula_publication", "match_key": "close", "finished_at": during},
            {"job_name": "materialize_formula_journal", "started_at": before,
             "target_window": {"requested_match_keys": ["new_quote"]}},
        ]),
        "match_results_canonical": FakeCollection([
            {"match_key": k, "home_score": 0, "away_score": 1, "fetched_at": ts}
            for k, ts in (("actual", during), ("stable", before - timedelta(seconds=1)))
        ]),
        "closing_lines": FakeCollection([{"match_key": "close", "refreshed_at": before}]),
    }
    assert pending_matches(db, now) == ["actual", "close", "new_quote", "archive"]
    db["job_runs"].rows[0]["started_at"] = after
    db["job_runs"].rows[1]["started_at"] = after
    assert pending_matches(db, now) == ["new_quote", "archive"]


class FakeCollection:
    def __init__(self, rows=()) -> None:
        self.rows = [deepcopy(row) for row in rows]
        self.bulk_write_calls = 0

    @staticmethod
    def _matches(row: dict, query: dict) -> bool:
        for key, expected in query.items():
            if key == "$or":
                if not any(FakeCollection._matches(row, branch) for branch in expected):
                    return False
                continue
            actual = row.get(key)
            if isinstance(expected, dict) and "$in" in expected:
                if actual not in expected["$in"]:
                    return False
            elif actual != expected:
                return False
        return True

    def find(self, query=None, projection=None):  # noqa: ARG002
        return [deepcopy(row) for row in self.rows if self._matches(row, query or {})]

    def find_one(self, query, projection=None):  # noqa: ARG002
        rows = self.find(query)
        return rows[0] if rows else None

    def update_one(self, query, update, *, upsert=False):
        for index, row in enumerate(self.rows):
            if self._matches(row, query):
                if "$set" in update:
                    self.rows[index] = {**row, **deepcopy(update["$set"])}
                return SimpleNamespace(upserted_id=None, modified_count=1)
        if not upsert:
            return SimpleNamespace(upserted_id=None, modified_count=0)
        doc = deepcopy({**query, **update.get("$setOnInsert", {}), **update.get("$set", {})})
        self.rows.append(doc)
        return SimpleNamespace(upserted_id=str(len(self.rows)), modified_count=0)

    def insert_many(self, docs, *, ordered):
        assert not ordered and 0 < len(docs) <= 100
        self.rows.extend(deepcopy(docs))
        return SimpleNamespace(inserted_ids=[row["observation_key"] for row in docs])

    def bulk_write(self, operations, *, ordered=False):
        assert ordered is False
        self.bulk_write_calls += 1
        upserted_count = 0
        matched_count = 0
        for operation in operations:
            existing_index = next(
                (
                    index
                    for index, row in enumerate(self.rows)
                    if self._matches(row, operation._filter)
                ),
                None,
            )
            if existing_index is not None:
                matched_count += 1
                if "$set" in operation._doc:
                    self.rows[existing_index] = {
                        **self.rows[existing_index],
                        **deepcopy(operation._doc["$set"]),
                    }
            elif operation._upsert:
                self.rows.append(
                    deepcopy(
                        operation._doc.get("$setOnInsert")
                        or operation._doc.get("$set")
                        or {}
                    )
                )
                upserted_count += 1
        return SimpleNamespace(
            upserted_count=upserted_count,
            matched_count=matched_count,
        )


class FakeDatabase(dict):
    def __getitem__(self, key):
        if key not in self:
            self[key] = FakeCollection()
        return super().__getitem__(key)


def test_source_revision_holds_entire_market_before_writes_and_allows_other_settlements(monkeypatch):
    from ullebets_v2.formula_journal import recovery

    monkeypatch.setattr(recovery, "publish_projection", lambda *args, **kwargs: None)
    observations = [_observation(key=str(i)) for i in range(102)]
    db = FakeDatabase({
        FORMULA_OBSERVATIONS: FakeCollection(observations),
        MATCH_STATS_CANONICAL: FakeCollection(_stats(4)),
        MATCH_RESULTS_CANONICAL: FakeCollection(_results()),
        "fixtures_canonical": FakeCollection([dict(match_key="match-1", start_time=KICKOFF)]),
    })
    refresh_formula_results(database=db, refreshed_at=NOW)
    frozen = deepcopy(db[FORMULA_RESULTS].rows)
    db[MATCH_STATS_CANONICAL].rows[0]["actual_value"] = 5
    db[MATCH_STATS_CANONICAL].rows.append(dict(_stats()[0], stat_key="totalShots"))
    db[FORMULA_OBSERVATIONS].rows.extend([_observation(key="new"), dict(_observation(key="shots"), stat_key="totalShots")])
    db[CLOSING_LINES].rows = _closing()

    def run(dry=False):
        return resume_formula_results(database=db, match_keys=["match-1"], now=NOW, dry_run=dry)

    preview = run(True)
    assert preview["retained"] == 102 and db[FORMULA_RESULTS].rows == frozen
    report = run()
    assert report["source_revisions"] == preview["source_revisions"]
    [issue] = report["source_revisions"]["match-1"]
    assert issue["withheld"] == 103 and issue["new_withheld"] == 1
    assert issue["changed_rows"] == issue["changed_outcomes"] == issue["staked_outcomes"] == 102
    assert issue["original"]["actual_value"] == 4 and issue["current"]["actual_value"] == 5
    assert report["settled"] == 103 and report["persistence"]["inserted"] == 1
    assert db[FORMULA_RESULTS].rows[:102] == frozen
    assert db["job_runs"].rows[0]["status"] == "quarantined"
    quiet = resume_formula_results(database=db, now=NOW, dry_run=True)
    assert quiet["completed_scopes"] == 0 and quiet["source_revisions"] == report["source_revisions"]
    db[MATCH_STATS_CANONICAL].rows[0]["actual_value"] = 4
    restored = run()
    assert not restored["source_revisions"] and restored["settled"] == 104
    assert db["job_runs"].rows[0]["status"] == "succeeded"


def test_changed_terms_are_not_mistaken_for_a_source_revision():
    db = FakeDatabase({
        FORMULA_OBSERVATIONS: FakeCollection([_observation()]),
        MATCH_STATS_CANONICAL: FakeCollection(_stats(4)),
        MATCH_RESULTS_CANONICAL: FakeCollection(_results()),
    })
    refresh_formula_results(database=db, match_key="match-1", refreshed_at=NOW)
    db[MATCH_STATS_CANONICAL].rows[0]["actual_value"] = 5
    db[FORMULA_OBSERVATIONS].rows[0]["offered_odds"] = 3.
    with pytest.raises(FormulaResultConflict):
        refresh_formula_results(database=db, match_key="match-1", refreshed_at=NOW)


def test_positive_shadow_observation_is_settled_and_gets_official_clv() -> None:
    [row] = build_formula_result_docs(
        observations=[_observation()],
        match_stats_canonical=_stats(),
        match_results_canonical=_results(),
        closing_line_docs=_closing(),
        refreshed_at=NOW,
    )

    assert row["settlement_status"] == "settled"
    assert row["settlement_result"] == "win"
    assert row["pnl_units"] == 1.0
    assert row["stake_units"] == 1.0
    assert row["official_clv"] is True
    assert row["clv_status"] == "tracked"
    assert row["clv_pct"] == 11.1
    assert row["beat_closing_line"] is True
    assert row["valid_for_performance"] is True


def test_non_positive_score_is_settled_for_calibration_without_virtual_pnl() -> None:
    [row] = build_formula_result_docs(
        observations=[_observation(positive=False)],
        match_stats_canonical=_stats(),
        match_results_canonical=_results(),
        closing_line_docs=_closing(),
        refreshed_at=NOW,
    )

    assert row["settlement_result"] == "win"
    assert row["settlement_valid_for_calibration"] is True
    assert row["stake_units"] == 0.0
    assert row["pnl_units"] == 0.0
    assert row["valid_for_performance"] is False


def test_invalid_domain_observation_is_excluded_from_settlement_and_clv() -> None:
    [row] = build_formula_result_docs(
        observations=[_observation(valid=False)],
        match_stats_canonical=_stats(),
        match_results_canonical=_results(),
        closing_line_docs=_closing(),
        refreshed_at=NOW,
    )

    assert row["settlement_status"] == "excluded"
    assert row["settlement_result"] is None
    assert row["clv_status"] == "excluded"
    assert row["valid_for_performance"] is False


def test_superseded_unversioned_js_observation_is_audited_but_never_staked() -> None:
    observation = _observation()
    observation.pop("observation_schema_version")

    [row] = build_formula_result_docs(
        observations=[observation],
        match_stats_canonical=_stats(),
        match_results_canonical=_results(),
        closing_line_docs=_closing(),
        refreshed_at=NOW,
    )

    assert row["settlement_status"] == "excluded"
    assert row["stake_units"] == 0.0
    assert row["valid_for_performance"] is False
    assert row["exclusion_reason"] == "superseded_js_observation_schema"


def test_superseded_v2_js_observation_is_audited_but_never_staked() -> None:
    observation = _observation()
    observation["observation_schema_version"] = "js-v2"

    [row] = build_formula_result_docs(
        observations=[observation],
        match_stats_canonical=_stats(),
        match_results_canonical=_results(),
        closing_line_docs=_closing(),
        refreshed_at=NOW,
    )

    assert row["settlement_status"] == "excluded"
    assert row["stake_units"] == 0.0
    assert row["valid_for_performance"] is False
    assert row["exclusion_reason"] == "superseded_js_observation_schema"


def test_persisted_settled_outcome_is_immutable_but_clv_can_refresh() -> None:
    [row] = build_formula_result_docs(
        observations=[_observation()],
        match_stats_canonical=_stats(),
        match_results_canonical=_results(),
        closing_line_docs=[],
        refreshed_at=NOW,
    )
    collection = FakeCollection()
    assert persist_formula_results(collection, [row])["inserted"] == 1

    official = deepcopy(row)
    official.update({"clv_status": "tracked", "official_clv": True, "clv_pct": 11.1})
    assert persist_formula_results(collection, [official])["updated"] == 1
    assert collection.bulk_write_calls == 1

    changed_outcome = deepcopy(official)
    changed_outcome["settlement_result"] = "loss"
    with pytest.raises(FormulaResultConflict):
        persist_formula_results(collection, [changed_outcome])


@pytest.mark.parametrize("at", [SNAPSHOT, SNAPSHOT - timedelta(seconds=1), KICKOFF])
def test_price_cannot_be_its_own_or_a_retroactive_close(at):
    [result] = build_formula_result_docs(
        observations=[_observation()], match_stats_canonical=_stats(),
        match_results_canonical=_results(),
        closing_line_docs=[{**_closing()[0], "closing_snapshot_time": at}],
        refreshed_at=NOW,
    )
    assert not result["official_clv"]
    assert result["clv_pct"] is None and result["beat_closing_line"] is None


def test_refresh_formula_results_reads_only_active_schema_and_is_idempotent() -> None:
    superseded = _observation(key="old-obs")
    superseded["observation_schema_version"] = "js-v2"
    database = FakeDatabase(
        {
            FORMULA_OBSERVATIONS: FakeCollection([_observation(), superseded]),
            MATCH_STATS_CANONICAL: FakeCollection(_stats()),
            MATCH_RESULTS_CANONICAL: FakeCollection(_results()),
            CLOSING_LINES: FakeCollection(_closing()),
            FORMULA_RESULTS: FakeCollection(),
        }
    )

    first = refresh_formula_results(database=database, refreshed_at=NOW)
    second = refresh_formula_results(database=database, refreshed_at=NOW)

    assert first["result_docs"] == 1
    assert first["observations"] == 1
    assert first["persistence"]["inserted"] == 1
    assert second["persistence"]["unchanged"] == 1
