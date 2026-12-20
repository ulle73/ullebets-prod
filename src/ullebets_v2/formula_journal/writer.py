"""Serialize first-writer publication, without holding a lock during calculation."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
import time
from uuid import uuid4

from pymongo.errors import DuplicateKeyError


@contextmanager
def journal_writer(jobs, match_key, *, wait_seconds=180, sleep=time.sleep):
    # The unique _id is the arbiter across Windows, hosted recovery and
    # closing workers. A killed publisher cannot prevent later recovery.
    identity = f"formula-publication:{match_key}"
    owner = uuid4().hex
    deadline = time.monotonic() + wait_seconds
    while True:
        now = datetime.now(UTC)
        try:
            jobs.update_one(
                {"_id": identity, "$or": [
                    {"owner": owner}, {"expires_at": {"$lte": now}},
                    {"expires_at": {"$exists": False}},
                ]},
                {"$set": {"job_name": "formula_publication", "run_id": identity,
                          "owner": owner, "match_key": match_key, "started_at": now,
                          "expires_at": now + timedelta(minutes=5), "status": "running"}},
                upsert=True,
            )
            break
        except DuplicateKeyError:
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Formula publication in progress for {match_key}") from None
            sleep(2)
    status = "failed"
    try:
        yield
        status = "succeeded"
    finally:
        jobs.update_one(
            {"_id": identity, "owner": owner},
            {"$set": {"finished_at": datetime.now(UTC), "status": status},
             "$unset": {"expires_at": "", "owner": ""}},
        )
