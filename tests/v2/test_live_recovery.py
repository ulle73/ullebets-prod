from datetime import UTC, datetime, timedelta

from pymongo.errors import DuplicateKeyError
import pytest

from scripts.forward_v2.ingest_fixtures_window import due_dates
from ullebets_v2.fixtures.live import HttpJsonResponse
from ullebets_v2.formula_journal.writer import journal_writer
from ullebets_v2.source_limits import respect_exhausted_quota


def test_only_fresh_complete_live_imports_are_reusable():
    now = datetime(2026, 12, 20, 23, 30, tzinfo=UTC)
    dates = ["2026-12-21", "2026-12-22", "2026-12-23", "2026-12-26"]
    success = {"status": "succeeded", "metrics": {"missing_dates": 0},
               "target_window": {"mode": "live", "dates": dates}}
    jobs = [{**success, "started_at": now - timedelta(hours=5)},
            {**success, "started_at": now, "status": "failed"},
            {**success, "started_at": now, "metrics": {"missing_dates": 1}},
            {**success, "started_at": now, "target_window": {"mode": "replay", "dates": dates}}]
    assert due_dates(dates, jobs, now) == dates[:2]
    assert due_dates(dates, [], now) == dates
    assert due_dates(dates, [{**success, "started_at": now}], now) == []


def test_provider_exhaustion_is_scoped_to_the_batch_and_host():
    calls = []

    def transport(url, headers, timeout):
        calls.append(url)
        if url.startswith("https://a.example/"):
            return HttpJsonResponse(429, {"X-RateLimit-Requests-Remaining": "0"}, None)
        return HttpJsonResponse(200, {}, {"events": []})

    fetch = respect_exhausted_quota(transport)
    headers = {"x-rapidapi-key": "test"}
    assert fetch("https://a.example/one", headers, 5).status == 429
    assert fetch("https://a.example/two", headers, 5).status == 429
    assert fetch("https://b.example/two", headers, 5).status == 200
    assert len(calls) == 2


class Jobs:
    def __init__(self):
        self.owners = {}

    def update_one(self, query, update, upsert=False):
        identity = query["_id"]
        if upsert:
            if identity in self.owners:
                raise DuplicateKeyError("busy")
            self.owners[identity] = update["$set"]["owner"]
        elif self.owners.get(identity) == query["owner"]:
            del self.owners[identity]


def test_two_writers_for_a_fixture_cannot_both_publish_and_failures_release():
    jobs = Jobs()
    with journal_writer(jobs, "a"):
        with journal_writer(jobs, "b"):
            with pytest.raises(TimeoutError), journal_writer(jobs, "a", wait_seconds=0):
                pytest.fail("second publisher entered")
    assert jobs.owners == {}
    with pytest.raises(ValueError), journal_writer(jobs, "a"):
        raise ValueError("aborted")
    assert jobs.owners == {}
