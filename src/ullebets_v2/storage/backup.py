"""A copy of the database on this computer, and the way back. The repository is public, so a copy is never stored as an artifact on GitHub.

  what     every collection except those that are built again from the others, so a new collection is included without anyone thinking of it
  how      one compressed file per collection, documents in the order of _id and exactly as stored (BSON). The list of counts and checksums is written last,
           so a copy that was interrupted has none and is not a copy
  check    the files are read back and compared with the list. Nothing of the database is needed for that
  old      the weekly run keeps the KEEP latest whole copies. An older one is removed only when the new one is whole and holds about as much as the one
           before it, so that a database that has lost its contents never pushes out the good copies
  restore  adds documents that are missing and never changes or removes one. The bets and results in the database always win over the copy
"""
from __future__ import annotations

from datetime import UTC, datetime
import gzip
import hashlib
import json
from pathlib import Path
import re
import shutil
from typing import Any, Iterator

from bson import BSON, decode_file_iter
from pymongo import UpdateOne

LIST = "list.json"
SIZE = 500
KEEP, LEAST = 4, .9
# Built again by scripts/forward_v2: rebuild_formula_performance, build_teamprofiles, build_matchups_*, materialize_*, build_training_exports
REBUILT = frozenset({"formula_observations", "formula_results", "formula_performance", "teamprofiles", "matchups_league_avg", "matchups_score", "matchup_results",
                     "matchup_observations", "training_exports", "job_runs", "health_reports", "audit_reports", "parity_reports"})


def chosen(names: list[str]) -> list[str]:
    return sorted(n for n in names if n not in REBUILT and not n.startswith("system."))


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        while block := file.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def save(collection: Any, path: Path) -> dict:
    count = 0
    with gzip.open(path, "wb", compresslevel=6) as file:
        for document in collection.find({}).sort("_id", 1).batch_size(SIZE):
            file.write(BSON.encode(document))
            count += 1
    return dict(count=count, bytes=path.stat().st_size, sha256=_sha(path))


def finish(folder: Path, files: dict[str, dict], now: datetime) -> None:
    (folder / LIST).write_text(json.dumps(dict(created_at=now.astimezone(UTC).isoformat(), collections=files), indent=1, sort_keys=True), encoding="utf-8")


def read_list(folder: Path) -> dict[str, dict]:
    return json.loads((folder / LIST).read_text(encoding="utf-8"))["collections"]


def documents(folder: Path, name: str) -> Iterator[dict]:
    with gzip.open(folder / f"{name}.bson.gz", "rb") as file:
        yield from decode_file_iter(file)


def check(folder: Path) -> list[str]:
    """The names whose file is missing, changed or does not hold as many documents as the list says."""
    wrong = []
    for name, said in read_list(folder).items():
        path = folder / f"{name}.bson.gz"
        if not path.exists() or _sha(path) != said["sha256"] or sum(1 for _ in documents(folder, name)) != said["count"]:
            wrong.append(name)
    return wrong


def copies(root: Path) -> list[Path]:
    """The whole copies, the oldest first. Only folders named after a day that hold a list."""
    return sorted(p for p in root.iterdir() if re.fullmatch(r"\d{4}-\d{2}-\d{2}", p.name) and (p / LIST).is_file())


def clear(folder: Path) -> None:
    if folder.exists():
        shutil.rmtree(folder)


def remove_old(root: Path, new: Path) -> list[str]:
    """new: the copy just made and checked. Returns the names of those removed."""
    count = lambda folder: sum(f["count"] for f in read_list(folder).values())  # noqa: E731
    before = [p for p in copies(root) if p.name < new.name]
    if not before or count(new) < LEAST * count(before[-1]):
        return []
    old = before[:max(0, len(before) + 1 - KEEP)]
    for folder in old:
        shutil.rmtree(folder)
    return [p.name for p in old]


def restore(collection: Any, rows: Iterator[dict], write: bool) -> dict:
    """Adds what is missing. Without write it only counts."""
    out, batch = dict(read=0, missing=0), []

    def flush() -> None:
        ids = [d["_id"] for d in batch]
        have = {d["_id"] for d in collection.find({"_id": {"$in": ids}}, {"_id": 1})}
        new = [d for d in batch if d["_id"] not in have]
        out["read"] += len(batch)
        out["missing"] += len(new)
        if new and write:
            collection.bulk_write([UpdateOne({"_id": d["_id"]}, {"$setOnInsert": d}, upsert=True) for d in new], ordered=False)
        batch.clear()

    for document in rows:
        batch.append(document)
        if len(batch) == SIZE:
            flush()
    if batch:
        flush()
    return out
