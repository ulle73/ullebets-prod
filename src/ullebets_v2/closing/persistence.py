from __future__ import annotations

from typing import Any

from ullebets_v2.checkpoints.persistence import persist_checkpoint_records
from ullebets_v2.storage.bulk import upsert_rows
from ullebets_v2.storage.collections import CLOSING_LINES


def persist_closing_records(
    database: Any,
    *,
    market_snapshot_docs: list[dict[str, Any]],
    closing_line_docs: list[dict[str, Any]],
    parity_rows: list[dict[str, Any]],
    audit_rows: list[dict[str, Any]],
    health_rows: list[dict[str, Any]],
) -> dict[str, int]:
    counts = persist_checkpoint_records(
        database, market_snapshot_docs=market_snapshot_docs,
        parity_rows=parity_rows, audit_rows=audit_rows, health_rows=health_rows,
    )
    counts["closing_line_upserts"] = upsert_rows(
        database[CLOSING_LINES], closing_line_docs, key_fields=("closing_key",)
    )
    return counts
