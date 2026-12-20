from __future__ import annotations

from pathlib import Path
from typing import Any

from ullebets_v2.fixtures.live import (
    FixtureSourceConfig,
    Transport,
    build_aggregated_fixture_payload,
    default_transport,
    fetch_live_fixture_batches,
)
from ullebets_v2.fixtures.persistence import persist_fixture_records
from ullebets_v2.source_limits import respect_exhausted_quota
from ullebets_v2.fixtures.reports import build_fixture_audit_rows, build_fixture_parity_rows, build_source_link_documents
from ullebets_v2.fixtures.replay import build_fixture_documents, load_fixture_payload
from ullebets_v2.jobs.job_runs import build_job_run_finished_update, build_job_run_started_doc


def _live_source_path(date_str: str) -> Path:
    return Path("live-fixtures") / f"fixtures-{date_str}.json"


def run_fixture_ingest_window(
    *,
    mode: str,
    dates: list[str],
    support_docs: dict[str, Any],
    source_workflow: str,
    old_payloads_by_date: dict[str, dict[str, Any]],
    source_dir: Path | None,
    replay_source_paths_by_date: dict[str, Path] | None = None,
    database: Any | None = None,
    dry_run: bool = False,
    source_config: FixtureSourceConfig | None = None,
    transport: Transport | None = None,
) -> dict[str, Any]:
    if mode not in {"replay", "live"}:
        raise RuntimeError(f"Unsupported fixture ingest mode: {mode}")
    if mode == "live" and source_config is None:
        raise RuntimeError("source_config is required for live mode.")
    if not dry_run and database is None:
        raise RuntimeError("database is required when dry_run is False.")

    if mode == "live":
        transport = respect_exhausted_quota(transport or default_transport)
    results: list[dict[str, Any]] = []
    missing_dates: list[str] = []
    raw_docs: list[dict[str, Any]] = []
    canonical_docs: list[dict[str, Any]] = []
    source_link_docs: list[dict[str, Any]] = []

    job_collection = None
    run_doc = None
    if not dry_run:
        job_collection = database["job_runs"]
        run_doc = build_job_run_started_doc(
            job_name="ingest_fixtures_window",
            source_workflow=source_workflow,
            target_window={"dates": dates, "mode": mode},
            job_args={"dry_run": False},
        )
        job_collection.insert_one(run_doc)

    try:
        for date_str in dates:
            if mode == "replay":
                payload = old_payloads_by_date.get(date_str)
                source_path = (replay_source_paths_by_date or {}).get(date_str)
                if payload is None and source_dir is not None:
                    candidate_path = source_dir / f"fixtures-{date_str}.json"
                    if candidate_path.exists():
                        payload = load_fixture_payload(candidate_path)
                        source_path = candidate_path
                if payload is None:
                    missing_dates.append(date_str)
                    continue
                live_raw_docs: list[dict[str, Any]] = []
                source_path_for_docs = source_path or Path("legacy-fixtures") / f"fixtures-{date_str}.json"
            else:
                live_raw_docs = fetch_live_fixture_batches(
                    date=date_str,
                    support_docs=support_docs,
                    source_config=source_config,
                    transport=transport,
                )
                payload = build_aggregated_fixture_payload(
                    date=date_str,
                    live_batches=live_raw_docs,
                )
                source_path_for_docs = _live_source_path(date_str) if source_dir is None else source_dir / f"fixtures-{date_str}.json"

            docs = build_fixture_documents(
                payload=payload,
                support_docs=support_docs,
                source_path=source_path_for_docs,
            )
            raw_docs.extend(live_raw_docs)
            raw_docs.append(docs["raw"])
            canonical_docs.extend(docs["canonical"])
            source_link_docs.extend(
                build_source_link_documents(
                    raw_fixture_docs=live_raw_docs or [
                        {
                            "payload_hash": docs["raw"]["payload_hash"],
                            "source_name": f"replay:{date_str}",
                            "source_provider": "replay",
                            "source_date": date_str,
                            "source_url": str(source_path_for_docs),
                            "category_id": None,
                            "events": payload.get("matches", []),
                        }
                    ],
                    canonical_fixture_docs=docs["canonical"],
                )
            )
            results.append(
                {
                    "date": date_str,
                    "source_path": str(source_path_for_docs),
                    "match_count": docs["raw"]["match_count"],
                    "canonical_count": len(docs["canonical"]),
                    "unmatched_count": sum(1 for row in docs["canonical"] if row["mapping_confidence"] == "unmatched"),
                    "raw_doc_count": len(live_raw_docs) + 1,
                }
            )

        parity_rows = build_fixture_parity_rows(
            old_workflow=source_workflow,
            requested_dates=dates,
            successful_source_dates={
                str(doc["source_date"])
                for doc in raw_docs
                if doc.get("event_count") is not None
            },
            old_payloads_by_date=old_payloads_by_date,
            canonical_fixture_docs=canonical_docs,
            source_link_docs=source_link_docs,
        )
        audit_rows = build_fixture_audit_rows(
            source_workflow=source_workflow,
            requested_dates=dates,
            successful_source_dates={
                str(doc["source_date"])
                for doc in raw_docs
                if doc.get("event_count") is not None
            },
            raw_fixture_docs=raw_docs,
            canonical_fixture_docs=canonical_docs,
            source_link_docs=source_link_docs,
            old_payloads_by_date=old_payloads_by_date,
        )

        summary: dict[str, Any] = {
            "job": "ingest_fixtures_window",
            "mode": mode,
            "dates": dates,
            "processed_dates": len(results),
            "missing_dates": missing_dates,
            "raw_docs": len(raw_docs),
            "canonical_docs": len(canonical_docs),
            "source_link_docs": len(source_link_docs),
            "parity_reports": len(parity_rows),
            "audit_reports": len(audit_rows),
            "parity_status_counts": {
                status: sum(1 for row in parity_rows if row["parity_status"] == status)
                for status in sorted({row["parity_status"] for row in parity_rows})
            },
            "audit_status_counts": {
                status: sum(1 for row in audit_rows if row["status"] == status)
                for status in sorted({row["status"] for row in audit_rows})
            },
            "results": results,
        }

        if dry_run:
            return summary

        metrics = persist_fixture_records(
            database,
            raw_fixture_docs=raw_docs,
            canonical_fixture_docs=canonical_docs,
            source_link_docs=source_link_docs,
            parity_rows=parity_rows,
            audit_rows=audit_rows,
        )
        job_collection.update_one(
            {"run_id": run_doc["run_id"]},
            build_job_run_finished_update(
                status="succeeded",
                metrics={
                    **metrics,
                    "processed_dates": len(results),
                    "missing_dates": len(missing_dates),
                    "raw_docs": len(raw_docs),
                    "canonical_docs": len(canonical_docs),
                    "source_link_docs": len(source_link_docs),
                    "parity_reports": len(parity_rows),
                    "audit_reports": len(audit_rows),
                },
            ),
        )
        return summary
    except Exception as exc:
        if job_collection is not None and run_doc is not None:
            job_collection.update_one(
                {"run_id": run_doc["run_id"]},
                build_job_run_finished_update(
                    status="failed",
                    metrics={
                        "processed_dates": len(results),
                        "missing_dates": len(missing_dates),
                    },
                    error={"type": type(exc).__name__, "message": str(exc)},
                ),
            )
        raise
