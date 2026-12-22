"""Immutable exclusions for source-proven incorrect Kambi market identities."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

from ullebets_v2.odds import interval_evidence

SCOPE_DIGEST = "a7428840d56360e05b5035294e406d7c248503b81d92b72041ccd5681c5c915b"


@lru_cache(maxsize=1)
def scope_keys():
    data = json.loads(Path(__file__).with_name("scope_snapshots.json").read_bytes())
    if data != sorted(set(data)) or sha256(json.dumps(data).encode()).hexdigest() != SCOPE_DIGEST:
        raise ValueError("Invalid scope evidence")
    return frozenset(data)


@lru_cache(maxsize=1)
def excluded_snapshot_keys():
    return scope_keys() | interval_evidence.excluded_snapshot_keys()


def excluded_market(row):
    return row.get("snapshot_key") in excluded_snapshot_keys()
