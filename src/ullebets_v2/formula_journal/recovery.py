"""Bounded formula settlement. Work is discovered independently of new odds writes."""
from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta
import time
from typing import Any

from ullebets_v2.formula_journal.results import refresh_formula_results
from ullebets_v2.formula_journal.performance import PROJECTION, build_projection, publish_projection
from ullebets_v2.settlement.common import result_is_finished
from ullebets_v2.storage.retry import retry_idempotent

JOB = "formula_result_match_v1"


def pending_matches(database: Any, now: datetime) -> list[str]:
    # The fixture list also covers early journal runs without a match scope.
    # Never distinct/scan the million-row formula collection on every tick.
    fixtures = {
        row["match_key"]: row["start_time"]
        for row in database["fixtures_canonical"].find(
            {}, projection={"match_key": 1, "start_time": 1}
        ) if isinstance(row.get("start_time"), datetime)
    }
    finished = {
        row["match_key"]: row
        for row in database["job_runs"].find({"job_name": JOB}, projection={
            "match_key": 1, "started_at": 1, "finished_at": 1, "pending": 1, "kickoff": 1,
        })
    }
    # Inputs are read before result persistence, which can take minutes.
    # A publication during that interval may not be in the read snapshot.
    def newer(key: str, timestamp: datetime) -> bool:
        marker = finished.get(key)
        return not marker or timestamp >= (marker.get("started_at") or marker["finished_at"])

    dirty = set()
    for row in database["job_runs"].find(
        {"job_name": "materialize_formula_journal"},
        projection={"target_window": 1, "started_at": 1, "finished_at": 1},
    ):
        for key in row["target_window"].get("requested_match_keys", []):
            if newer(key, row.get("finished_at") or row["started_at"]):
                dirty.add(key)
    for row in database["job_runs"].find(
        {"job_name": "formula_publication"}, projection={"match_key": 1, "finished_at": 1},
    ):
        if row.get("finished_at") and newer(row["match_key"], row["finished_at"]):
            dirty.add(row["match_key"])
    actuals, closing = set(), set()
    for row in database["match_results_canonical"].find({}, projection={
        "match_key": 1, "fetched_at": 1, "home_score": 1, "away_score": 1,
    }):
        key = row["match_key"]
        if result_is_finished(row):
            actuals.add(key)
        if key in finished and isinstance(row.get("fetched_at"), datetime) and newer(key, row["fetched_at"]):
            dirty.add(key)
    for row in database["closing_lines"].find({}, projection={"match_key": 1, "refreshed_at": 1}):
        key = row["match_key"]
        closing.add(key)
        if isinstance(row.get("refreshed_at"), datetime) and newer(key, row["refreshed_at"]):
            dirty.add(key)

    def needs_work(key: str) -> bool:
        marker = finished.get(key)
        if not marker or marker.get("kickoff") != fixtures[key] or key in dirty:
            return True
        # A concurrent capture may finish after the journal job was started.
        # Always reconcile once after kickoff, and retry incomplete actuals.
        if (marker.get("started_at") or marker["finished_at"]) < fixtures[key] <= now:
            return True
        return bool(marker["pending"] and fixtures[key] < now
                    and now - marker["finished_at"] >= timedelta(hours=6))

    candidates = [key for key in fixtures if needs_work(key)]
    def priority(key: str) -> tuple:
        # Settle recent finals before CLV, new prices and archive catch-up.
        if fixtures[key] >= now - timedelta(days=2):
            if key in actuals:
                return (0, -fixtures[key].timestamp(), key)
            if key in dirty:
                return (1 if key in closing else 2, fixtures[key].timestamp(), key)
        return (3, key not in dirty, key in finished, -fixtures[key].timestamp(), key)

    return sorted(candidates, key=priority)


def resume_formula_results(
    database: Any, *, now: datetime, dry_run: bool, max_seconds: float = 720,
    match_keys: list[str] | None = None,
) -> dict[str, Any]:
    deadline = time.monotonic() + max_seconds
    keys = list(dict.fromkeys(match_keys or pending_matches(database, now)))
    # Keep unresolved revisions visible on quiet runs too. A new publication
    # or result receipt reopens its fixture via pending_matches.
    held = {
        r["match_key"]: r["metrics"]["source_revisions"]
        for r in database["job_runs"].find(
            {"job_name": JOB, "status": "quarantined"},
            projection={"match_key": 1, "metrics.source_revisions": 1},
        ) if not match_keys or r["match_key"] in keys
    }
    totals = Counter(dict.fromkeys((
        "observations", "match_keys", "match_stats", "match_results",
        "closing_lines", "result_docs", "settled", "pending", "excluded", "official_clv", "retained",
    ), 0))
    writes = Counter(dict.fromkeys(("inserted", "updated", "unchanged", "conflicts"), 0))
    completed = 0
    for key in keys:
        if time.monotonic() >= deadline:
            break
        started = datetime.now(UTC)
        fixture = database["fixtures_canonical"].find_one({"match_key": key}, projection={"start_time": 1})
        if not fixture:
            raise RuntimeError(f"Unknown fixture: {key}")
        report = refresh_formula_results(
            database=database, match_key=key, refreshed_at=now, dry_run=dry_run,
        )
        totals.update({field: report[field] for field in totals})
        writes.update(report["persistence"])
        if report["source_revisions"]:
            held[key] = report["source_revisions"]
        else:
            held.pop(key, None)
        if not dry_run:
            if report["result_docs"]:
                # Read only committed results. Include prior rows for this
                # match, even when today's input covers a smaller scope.
                read_at = datetime.now(UTC)
                rows = retry_idempotent(lambda: list(database["formula_results"].find(
                    {"match_key": key}, projection=PROJECTION,
                )))
                if len(rows) < report["result_docs"]:
                    raise RuntimeError(f"Incomplete formula results for {key}")
                projection = build_projection(key, rows)
                retry_idempotent(lambda: publish_projection(database, projection, started_at=read_at))
            identity = f"{JOB}:{key}"
            marker = {
                "run_id": identity, "job_name": JOB, "match_key": key,
                "kickoff": fixture["start_time"], "pending": report["pending"],
                "status": "quarantined" if key in held else "succeeded", "started_at": started,
                "finished_at": datetime.now(UTC), "metrics": report,
            }
            retry_idempotent(lambda: database["job_runs"].update_one(
                {"_id": identity}, {"$set": marker}, upsert=True,
            ))
        completed += 1
    return {
        **totals, "persistence": dict(writes), "dry_run": dry_run,
        "source_revisions": held,
        "completed_scopes": completed, "remaining_scopes": len(keys) - completed,
    }
