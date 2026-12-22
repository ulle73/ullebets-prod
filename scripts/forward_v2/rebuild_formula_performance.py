"""Bootstrap or repair the match projections. Use --apply to publish."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import zlib
from datetime import datetime, UTC
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from ullebets_v2.config import V2Config
from ullebets_v2.formula_journal.performance import (
    FIELDS, PROJECTION, VERSION, build_projection, publish_projection, _matching_rows,
)
from ullebets_v2.formula_journal.recovery import JOB
from ullebets_v2.odds.interval_evidence import is_interval_snapshot
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.collections import FORMULA_PERFORMANCE, FORMULA_RESULTS, JOB_RUNS
from ullebets_v2.storage.indexes import bootstrap_indexes, build_formula_journal_index_plan
from ullebets_v2.storage.mongo import get_database
from ullebets_v2.storage.retry import retry_idempotent


def stream_matches(db):
    # Sorting or grouping the whole archive server-side exceeds the DB
    # command deadline. Stream only the reporting fields, buffering deflated
    # batches so resident memory scales with compressed data, not Python rows.
    chunks = defaultdict(list)
    batch = defaultdict(list)
    total = 0

    def flush():
        for key, values in batch.items():
            chunks[key].append(zlib.compress(json.dumps(values, allow_nan=False).encode(), 1))
        batch.clear()

    cursor = db[FORMULA_RESULTS].find({}, projection=PROJECTION).batch_size(3000)
    for row in cursor:
        batch[row["match_key"]].append([row.get(k) for k in FIELDS])
        total += 1
        if total % 10000 == 0:
            flush()
            if total % 50000 == 0:
                print("streamed", total, flush=True)
    flush()
    if not chunks or not all(chunks):
        raise RuntimeError("Missing or empty formula inventory")
    for key in sorted(chunks):
        yield key, [dict(zip(FIELDS, values, strict=True))
                    for chunk in chunks.pop(key) for values in json.loads(zlib.decompress(chunk))]


def rebuild(db, *, apply, force=False):
    if apply:
        if db.name != "ullebets_v2":
            raise ValueError("Unexpected write database")
        bootstrap_indexes(db, plan=build_formula_journal_index_plan())
    expected = Counter()
    read_at = datetime.now(UTC)
    existing = {r["match_key"]: r for r in db[FORMULA_PERFORMANCE].find(
        {"version": VERSION}, projection={"match_key": 1, "source_count": 1, "published_at": 1},
    )}
    markers = {r["match_key"]: r["started_at"] for r in db[JOB_RUNS].find(
        {"job_name": JOB}, projection={"match_key": 1, "started_at": 1},
    )}
    changed = 0
    verified = 0
    for key, rows in stream_matches(db):
        count = expected[key] = len(rows)
        prior = existing.get(key)
        if (not force and prior and prior["source_count"] == count
                and (key not in markers or markers[key] < prior["published_at"])):
            continue
        doc = build_projection(key, rows)
        # Sparse historical rows can have absent fields. A round trip must
        # preserve every value used by filters, scores, settlement and CLV.
        eligible = (r for r in rows if not is_interval_snapshot(r))
        for source, rebuilt in zip(eligible, _matching_rows([doc], {}), strict=True):
            if tuple(source.get(field) for field in FIELDS) != rebuilt:
                raise RuntimeError(f"Projection mismatch for {key}")
        if apply:
            retry_idempotent(lambda: publish_projection(db, doc, started_at=read_at))
        changed += 1
        verified += count
        if changed % 10 == 0:
            print("verified", changed, verified, flush=True)
    if apply:
        stored = {r["match_key"]: r["source_count"] for r in db[FORMULA_PERFORMANCE].find(
            {"version": VERSION}, projection={"match_key": 1, "source_count": 1},
        )}
        if stored != expected or sum(stored.values()) != db[FORMULA_RESULTS].count_documents({}):
            raise RuntimeError("Journal changed during rebuild, rerun before activation")
        db[FORMULA_PERFORMANCE].replace_one(
            {"_id": VERSION}, {"_id": VERSION, "complete": True, "built_at": datetime.now(UTC)},
            upsert=True,
        )
    return {"applied": apply, "matches": len(expected), "rows": sum(expected.values()),
            "rebuilt_matches": changed, "verified_rows": verified}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    try:
        print(json.dumps(rebuild(db, apply=args.apply, force=args.force)))
    finally:
        db.client.close()
