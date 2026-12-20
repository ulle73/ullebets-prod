from __future__ import annotations

from typing import Any

from pymongo import UpdateOne
from ullebets_v2.storage.collections import SETTLED_BETS
from ullebets_v2.storage.retry import retry_idempotent


def _persist_outcomes(collection: Any, rows: list[dict[str, Any]]) -> int:
    # The unique settlement_key index rejects a racing second finalization.
    # Completed outcomes, including the original settlement time, are immutable.
    keys = [row["settlement_key"] for row in rows]
    frozen = {
        row["settlement_key"]: row for row in collection.find(
            {"settlement_key": {"$in": keys}, "settlement_status": "settled"},
            projection={"_id": 0},
        )
    }
    operations = []
    for row in rows:
        key = row["settlement_key"]
        if key in frozen:
            if any(row.get(field) != frozen[key].get(field) for field in (
                "settlement_status", "settlement_result", "actual_value", "win",
                "stake_units", "pnl_units", "roi_units",
            )):
                raise RuntimeError(f"immutable settlement conflict for {key}")
            continue
        operations.append(UpdateOne(
            {"settlement_key": key, "settlement_status": {"$ne": "settled"}},
            {"$set": row}, upsert=True,
        ))
    return int(collection.bulk_write(operations, ordered=False).upserted_count) if operations else 0


def persist_settlement_records(
    database: Any,
    *,
    settled_docs: list[dict[str, Any]],
    parity_rows: list[dict[str, Any]],
    audit_rows: list[dict[str, Any]],
    health_rows: list[dict[str, Any]],
) -> dict[str, int]:
    settled_upserts = 0
    for offset in range(0, len(settled_docs), 50):
        batch = settled_docs[offset:offset + 50]
        settled_upserts += retry_idempotent(lambda: _persist_outcomes(database[SETTLED_BETS], batch))

    parity_upserts = 0
    for row in parity_rows:
        result = database["parity_reports"].update_one(
            {"old_workflow": row["old_workflow"], "report_date": row["report_date"]},
            {"$set": row},
            upsert=True,
        )
        parity_upserts += 1 if result.upserted_id is not None else 0

    audit_upserts = 0
    for row in audit_rows:
        result = database["audit_reports"].update_one(
            {
                "audit_type": row["audit_type"],
                "scope_key": row["scope_key"],
                "report_date": row["report_date"],
            },
            {"$set": row},
            upsert=True,
        )
        audit_upserts += 1 if result.upserted_id is not None else 0

    health_upserts = 0
    for row in health_rows:
        result = database["health_reports"].update_one(
            {"job_name": row["job_name"], "report_date": row["report_date"]},
            {"$set": row},
            upsert=True,
        )
        health_upserts += 1 if result.upserted_id is not None else 0

    return {
        "settled_upserts": settled_upserts,
        "parity_upserts": parity_upserts,
        "audit_upserts": audit_upserts,
        "health_upserts": health_upserts,
    }
