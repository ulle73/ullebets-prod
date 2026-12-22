"""Source-proven subperiod offers captured before the mapper correction.

Generated from immutable V2 receipts by scripts/offline_v2/audit_interval_markets.py.
Never infer the observation window from the size of the line.
"""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

DIGEST = "e11bca4bf2e86d90f73b115a1f810a096d6c4a68353fb07f5e1a8778c2a3b2b8"


@lru_cache(maxsize=1)
def excluded_snapshot_keys():
    data = json.loads(Path(__file__).with_name("interval_snapshots.json").read_bytes())
    if sha256(json.dumps(data, sort_keys=True).encode()).hexdigest() != DIGEST:
        raise ValueError("Invalid interval evidence")
    return frozenset(f"sofascore:{i}|sofascore:{i}|{suffix}" for suffix, ids in data.items() for i in ids)


def is_interval_snapshot(row):
    return row.get("snapshot_key") in excluded_snapshot_keys()
