from datetime import datetime, UTC

import pytest

from tests.v2.test_fixture_live import build_old_fixture_payload, build_support_docs
from ullebets_v2.enrichment.missing_history import build, final_identity, validate


def captured():
    event = build_old_fixture_payload()["matches"][0]
    event.update(status=dict(type="finished", code=100, description="Ended"),
                 homeScore=dict(current=2, display=2, normaltime=2, period1=1, period2=1),
                 awayScore=dict(current=1, display=1, normaltime=1, period1=1, period2=0))
    schedule = dict(name="schedule", source_date="2025-10-08", category_id=13,
                    url="https://example.test/events", fetched="2025-10-12T12:00:00+00:00",
                    payload=dict(events=[event]))
    periods = []
    for period, n in [("ALL", 2), ("1ST", 1), ("2ND", 1)]:
        items = [dict(key=k, home=str(h * n), away=str(a * n), homeValue=h * n, awayValue=a * n)
                 for k, h, a in (("cornerKicks", 3, 2), ("totalShotsOnGoal", 8, 7), ("shotsOnGoal", 4, 3))]
        periods.append(dict(period=period, groups=[dict(statisticsItems=items)]))
    stats = dict(name="statistics", url="https://example.test/stats", fetched="2025-10-13T23:59:59+00:00",
                 payload=dict(statistics=periods))
    return event, schedule, stats, build_support_docs()


def test_late_fetched_history_cannot_be_backdated_and_canonical_counts_must_match():
    docs = build(*captured())
    assert validate(docs) == "verified"
    assert docs["match_results"][0]["fetched_at"] == datetime(2025, 10, 13, 23, 59, 59, tzinfo=UTC)
    for name in ("raw_results", "raw_match_statistics"):
        assert docs[name][0]["fetched_at"] == docs["match_results"][0]["fetched_at"]
    rows = docs["match_stats_canonical"]
    assert len(rows) == 27
    assert {r["stat_key"] for r in rows} == {"totalShots", "shotsOnGoal", "cornerKicks"}
    next(r for r in rows if r["period"] == "1ST" and r["stat_key"] == "totalShots")["actual_value"] += 1
    assert validate(docs) == "canonical_mismatch"


def test_reject_suspended_unlinked_or_ambiguous_source_data():
    event, schedule, stats, support = captured()
    with pytest.raises(ValueError, match="regulation"):
        final_identity(dict(event, status=dict(type="postponed")))
    with pytest.raises(ValueError, match="score"):
        final_identity(dict(event, homeScore=dict(event["homeScore"], normaltime=1)))
    with pytest.raises(ValueError, match="linkage"):
        build(event, dict(schedule, payload=dict(events=[])), stats, support)
    docs = build(event, schedule, stats, support)
    docs["raw_results"][0]["payload_hash"] = "altered"
    assert validate(docs) == "source_integrity"


def test_a_promoted_team_is_kept_under_its_own_source_id():
    event, schedule, stats, support = captured()
    event["homeTeam"] = dict(event["homeTeam"], id=987654, name="Promoted", slug="promoted")
    docs = build(event, schedule, stats, support)
    fixture, = docs["fixtures_canonical"]
    assert fixture["mapping_confidence"] == "league_only"
    assert fixture["home_team_key"] == f'{fixture["league_key"]}:987654'
    assert validate(docs) == "verified"
