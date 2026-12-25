from datetime import UTC, datetime
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/offline_v2"))
import fill_history_gap as gap


class Rows:
    def __init__(self, rows=()):
        self.rows = list(rows)

    def find(self, *_):
        return self.rows

    def count_documents(self, *_, **__):
        return len(self.rows)


def fixture(**changes):
    return dict(match_key="sofascore:1", identity_key="a", league_key="x", home_team_key="x:1", away_team_key="x:2",
                start_time=datetime(2026, 11, 1, tzinfo=UTC)) | changes


def database(**collections):
    names = ("fixtures_canonical", "raw_results", "raw_match_statistics", "match_results_canonical", "match_stats_canonical")
    return {name: Rows(collections.get(name, ())) for name in names}


def test_a_planned_match_is_completed_but_never_mixed_up_or_overwritten():
    documents = [dict(fixtures_canonical=[fixture()])]
    assert gap.check_target(database(), documents) == dict(new=1, planned_before=0, new_kickoff_time=0)
    planned = database(fixtures_canonical=[fixture(start_time=datetime(2026, 11, 2, tzinfo=UTC))])
    assert gap.check_target(planned, documents) == dict(new=0, planned_before=1, new_kickoff_time=1)
    for other in (fixture(home_team_key="x:9"), fixture(match_key="sofascore:2")):
        with pytest.raises(ValueError, match="Conflicting"):
            gap.check_target(database(fixtures_canonical=[other]), documents)
    with pytest.raises(ValueError, match="Earlier record"):
        gap.check_target(database(match_stats_canonical=[{}]), documents)


def test_requests_stop_before_the_reserve_for_the_daily_jobs(monkeypatch, tmp_path):
    monkeypatch.setattr(gap, "FOLDER", tmp_path)
    monkeypatch.setattr(gap, "PAUSE", 0)
    calls = []

    def transport(url, headers, timeout):
        calls.append(headers["x-rapidapi-key"])
        refused = headers["x-rapidapi-key"] == "blocked"
        return type("R", (), dict(status=403 if refused else 200, data=dict(events=[]),
                                  headers={} if refused else {"X-RateLimit-Requests-Remaining": str(gap.RESERVE)}))

    monkeypatch.setattr(gap, "default_transport", transport)
    source = gap.Source(["blocked", "open"])
    first = source.capture("one", "https://example.test/one", "events")
    assert source.capture("one", "https://example.test/one", "events") == first
    assert calls == ["blocked", "open"]
    with pytest.raises(RuntimeError, match="reserve"):
        source.capture("two", "https://example.test/two", "events")
