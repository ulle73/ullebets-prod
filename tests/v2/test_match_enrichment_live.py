from __future__ import annotations

from datetime import UTC, datetime

import pytest

from ullebets_v2.enrichment.backfill import build_canonical_match_enrichment_from_raw
from ullebets_v2.fixtures.replay import canonical_json_hash

from ullebets_v2.enrichment.live import (
    EnrichmentSourceConfig,
    HttpJsonResponse,
    build_live_match_enrichment_source_rows,
    default_transport,
)
from ullebets_v2.enrichment.replay import build_match_enrichment_documents
from ullebets_v2.enrichment.service import run_live_match_enrichment_window
from ullebets_v2.support.schemas import build_support_documents


def build_support_docs() -> dict:
    return build_support_documents(
        leagues={
            "A-League Men": {
                "leagueId": 136,
                "categoryId": 34,
                "seasonId": 82603,
                "slug": "a-league-men",
                "teams": [
                    {"id": 2946, "name": "Adelaide United", "slug": "adelaide-united"},
                    {"id": 42210, "name": "Melbourne City", "slug": "melbourne-city"},
                ],
            }
        },
        league_urls={"A-League Men": "https://example.test/a-league-men"},
        ranking_rows=[],
        captured_at=datetime(2026, 6, 23, 10, 0, tzinfo=UTC),
    )


def build_fixture_target() -> dict:
    return {
        "match_key": "sofascore:14671649",
        "source_match_id": 14671649,
        "source_date": "2025-11-21",
        "start_time": datetime(2025, 11, 21, 8, 35, tzinfo=UTC),
        "league_key": "a-league-men",
        "league_name": "A-League Men",
        "home_team_key": "a-league-men:adelaide-united",
        "away_team_key": "a-league-men:melbourne-city",
        "home_team_name": "Adelaide United",
        "away_team_name": "Melbourne City",
        "source_path": r"C:\dev\frontend\ullebets-vecel\matches-for-date\fixtures-2025-11-21.json",
    }


def test_default_transport_normalizes_socket_timeout(
    monkeypatch,
) -> None:
    def timed_out(*args, **kwargs):  # noqa: ANN002, ANN003, ARG001
        raise TimeoutError("read operation timed out")

    monkeypatch.setattr(
        "ullebets_v2.enrichment.live.urlopen",
        timed_out,
    )

    response = default_transport(
        "https://example.test/event/1",
        {},
        1,
    )

    assert response == HttpJsonResponse(
        status=0,
        headers={},
        data=None,
    )


def test_build_live_match_enrichment_source_rows_preserves_raw_metadata() -> None:
    def transport(url: str, headers: dict[str, str], timeout_seconds: int) -> HttpJsonResponse:  # noqa: ARG001
        if url.endswith("/event/14671649"):
            return HttpJsonResponse(
                status=200,
                headers={"content-type": "application/json"},
                data={
                    "event": {"status": {"type": "finished"},
                        "homeTeam": {"id": 2946, "name": "Adelaide United"},
                        "awayTeam": {"id": 42210, "name": "Melbourne City"},
                        "homeScore": {"current": 2},
                        "awayScore": {"current": 1},
                    }
                },
            )
        if url.endswith("/event/14671649/statistics"):
            return HttpJsonResponse(
                status=200,
                headers={"content-type": "application/json"},
                data={
                    "statistics": [
                        {
                            "period": "ALL",
                            "groups": [
                                {
                                    "groupName": "Match overview",
                                    "statisticsItems": [
                                        {"key": "totalShotsOnGoal", "homeValue": 11, "awayValue": 10},
                                        {"key": "shotsOnGoal", "homeValue": 4, "awayValue": 3},
                                        {"key": "cornerKicks", "homeValue": 6, "awayValue": 5},
                                    ],
                                }
                            ],
                        }
                    ]
                },
            )
        if url.endswith("/event/14671649/incidents"):
            return HttpJsonResponse(
                status=200,
                headers={"content-type": "application/json"},
                data={"incidents": [{"incidentType": "goal", "homeScore": 1, "awayScore": 0, "time": 5}]},
            )
        if url.endswith("/event/14671649/shotmap"):
            return HttpJsonResponse(
                status=200,
                headers={"content-type": "application/json"},
                data={"shotmap": [{"isHome": True, "time": 10}]},
            )
        return HttpJsonResponse(status=404, headers={}, data=None)

    live_rows = build_live_match_enrichment_source_rows(
        targets=[build_fixture_target()],
        source_config=EnrichmentSourceConfig.from_env({}),
        transport=transport,
        fetched_at=datetime(2026, 6, 23, 10, 5, tzinfo=UTC),
    )

    assert len(live_rows["source_rows"]) == 1
    assert live_rows["match_rows"][0]["error"] is None

    docs = build_match_enrichment_documents(
        source_rows=live_rows["source_rows"],
        support_docs=build_support_docs(),
    )

    assert docs["raw_match_statistics"][0]["source_name"] == "sofascore-public-statistics"
    assert docs["raw_incidents"][0]["source_name"] == "sofascore-public-incidents"
    assert docs["raw_shotmaps"][0]["source_name"] == "sofascore-public-shotmap"
    assert docs["raw_results"][0]["source_name"] == "sofascore-public-event"
    assert docs["match_results"][0]["home_score"] == 2
    assert docs["match_results"][0]["away_score"] == 1
    assert docs["raw_results"][0]["payload"]["status"]["type"] == "finished"
    raw = {name: docs[name] for name in ("raw_results", "raw_match_statistics", "raw_incidents", "raw_shotmaps")}
    rebuilt = build_canonical_match_enrichment_from_raw(fixtures=docs["fixtures_canonical"], **raw)
    outcome = rebuilt["match_results"][0]
    assert (outcome["home_score"], outcome["away_score"]) == (2, 1)
    assert outcome["start_time"] == build_fixture_target()["start_time"]
    for minute in [5, 6]:
        fresh = build_live_match_enrichment_source_rows(
            targets=[build_fixture_target()], source_config=EnrichmentSourceConfig.from_env({}),
            transport=transport, fetched_at=datetime(2026, 6, 23, 10, minute, tzinfo=UTC),
        )
        replayed = build_match_enrichment_documents(source_rows=fresh["source_rows"], support_docs=build_support_docs())
        for kind, original in raw.items():
            saved = replayed[kind][0]
            assert saved["payload_hash"] == canonical_json_hash(saved["payload"]) == original[0]["payload_hash"]
            assert (saved["raw_key"] == original[0]["raw_key"]) == (minute == 5)
    live_rows["source_rows"][0]["matches"][0]["_resultPayload"]["status"]["type"] = "inprogress"
    with pytest.raises(ValueError, match="payload changed"):
        build_match_enrichment_documents(source_rows=live_rows["source_rows"], support_docs=build_support_docs())


def test_live_write_uses_completed_fetch_for_raw_and_canonical_availability(monkeypatch):
    from tests.v2.test_match_enrichment import FakeDatabase, FakeReadCollection

    completed = datetime(2026, 6, 23, 10, 5, 48, 298000, tzinfo=UTC)
    clock = [datetime(2026, 6, 23, 10, 5, tzinfo=UTC)]
    monkeypatch.setattr("ullebets_v2.enrichment.live.utc_now", lambda: clock[0])

    def transport(url, headers, timeout_seconds):
        if url.endswith("/statistics"):
            return HttpJsonResponse(200, {}, {"statistics": [{"period": "ALL", "groups": [
                {"statisticsItems": [{"key": "totalShots", "homeValue": 9, "awayValue": 7}]}
            ]}]})
        if url.endswith("/incidents"):
            return HttpJsonResponse(200, {}, {"incidents": [{"incidentType": "period", "text": "FT"}]})
        if url.endswith("/shotmap"):
            clock[0] = completed
            return HttpJsonResponse(200, {}, {"shotmap": [{"isHome": True}]})
        return HttpJsonResponse(200, {}, {"event": {"status": {"type": "finished"},
                                                    "homeScore": {"current": 2}, "awayScore": {"current": 1}}})

    db = FakeDatabase()
    db["job_runs"].insert_one = db["job_runs"].docs.append
    db["match_results_canonical"].find = FakeReadCollection([]).find
    run_live_match_enrichment_window(
        targets=[build_fixture_target()], support_docs=build_support_docs(), database=db,
        source_workflow="test", source_config=EnrichmentSourceConfig.from_env({}), transport=transport,
    )
    for collection in ("match_results_canonical", "raw_results", "raw_match_statistics",
                       "raw_incidents", "raw_shotmaps"):
        [record] = db[collection].docs
        assert record["fetched_at"] == completed


def test_incomplete_half_statistics_cannot_create_a_full_time_outcome():
    def transport(url, headers, timeout_seconds):
        if url.endswith("/event/14671649"):
            return HttpJsonResponse(200, {}, {"event": {"status": {"type": "finished"}}})
        if url.endswith("/statistics"):
            return HttpJsonResponse(200, {}, {"statistics": [
                {"period": p, "groups": [{"statisticsItems": [
                    {"key": "totalShotsOnGoal", "homeValue": 1, "awayValue": 1}
                ]}]} for p in ("ALL", "1ST")
            ]})
        return HttpJsonResponse(404, {}, None)

    live = build_live_match_enrichment_source_rows(
        targets=[build_fixture_target()], source_config=EnrichmentSourceConfig.from_env({}),
        transport=transport,
    )
    assert not live["source_rows"]
    assert live["match_rows"][0]["error"]["type"] == "incomplete_statistics"


def test_live_enrichment_uses_fixture_product_date_when_source_date_drifted() -> None:
    target = {
        **build_fixture_target(),
        "source_date": "2025-11-30",
        "fixture_date_stockholm": "2025-11-21",
    }

    def transport(url: str, headers: dict[str, str], timeout_seconds: int) -> HttpJsonResponse:  # noqa: ARG001
        if url.endswith("/event/14671649"):
            return HttpJsonResponse(
                status=200,
                headers={"content-type": "application/json"},
                data={"event": {"status": {"type": "finished"},"homeScore": {"current": 2}, "awayScore": {"current": 1}}},
            )
        if url.endswith("/event/14671649/statistics"):
            return HttpJsonResponse(
                status=200,
                headers={"content-type": "application/json"},
                data={
                    "statistics": [
                        {
                            "period": "ALL",
                            "groups": [
                                {
                                    "groupName": "Match overview",
                                    "statisticsItems": [
                                        {"key": "cornerKicks", "homeValue": 6, "awayValue": 5}
                                    ],
                                }
                            ],
                        }
                    ]
                },
            )
        return HttpJsonResponse(status=404, headers={}, data=None)

    live_rows = build_live_match_enrichment_source_rows(
        targets=[target],
        source_config=EnrichmentSourceConfig.from_env({}),
        transport=transport,
        fetched_at=datetime(2025, 11, 22, 1, 0, tzinfo=UTC),
    )

    assert live_rows["match_rows"][0]["source_date"] == "2025-11-21"
    assert live_rows["source_rows"][0]["matches"][0]["date"] == "2025-11-21"

    summary = run_live_match_enrichment_window(
        targets=[target],
        support_docs=build_support_docs(),
        source_workflow="postmatch-recovery.yml",
        source_config=EnrichmentSourceConfig.from_env({}),
        dry_run=True,
        transport=transport,
    )

    assert summary["dates"] == ["2025-11-21"]
    assert summary["parity_status_counts"] == {"matched": 1}


def test_build_live_match_enrichment_source_rows_preserves_fixture_team_keys_without_source_ids() -> None:
    target = build_fixture_target()

    def transport(url: str, headers: dict[str, str], timeout_seconds: int) -> HttpJsonResponse:  # noqa: ARG001
        if url.endswith("/event/14671649"):
            return HttpJsonResponse(
                status=200,
                headers={"content-type": "application/json"},
                data={
                    "event": {"status": {"type": "finished"},
                        "homeTeam": {"name": "Adelaide United"},
                        "awayTeam": {"name": "Melbourne City"},
                        "homeScore": {"current": 2},
                        "awayScore": {"current": 1},
                    }
                },
            )
        if url.endswith("/event/14671649/statistics"):
            return HttpJsonResponse(
                status=200,
                headers={"content-type": "application/json"},
                data={
                    "statistics": [
                        {
                            "period": "ALL",
                            "groups": [
                                {
                                    "groupName": "Match overview",
                                    "statisticsItems": [
                                        {"key": "cornerKicks", "homeValue": 6, "awayValue": 5},
                                    ],
                                }
                            ],
                        }
                    ]
                },
            )
        if url.endswith("/event/14671649/incidents"):
            return HttpJsonResponse(
                status=200,
                headers={"content-type": "application/json"},
                data={"incidents": [{"incidentType": "goal", "homeScore": 1, "awayScore": 0, "time": 5}]},
            )
        if url.endswith("/event/14671649/shotmap"):
            return HttpJsonResponse(
                status=200,
                headers={"content-type": "application/json"},
                data={"shotmap": [{"isHome": True, "time": 10}]},
            )
        return HttpJsonResponse(status=404, headers={}, data=None)

    live_rows = build_live_match_enrichment_source_rows(
        targets=[target],
        source_config=EnrichmentSourceConfig.from_env({}),
        transport=transport,
        fetched_at=datetime(2026, 6, 23, 10, 5, tzinfo=UTC),
    )

    docs = build_match_enrichment_documents(
        source_rows=live_rows["source_rows"],
        support_docs=build_support_docs(),
    )

    assert docs["match_results"][0]["home_team_key"] == target["home_team_key"]
    assert docs["match_results"][0]["away_team_key"] == target["away_team_key"]
    assert docs["fixtures_canonical"][0]["home_team_key"] == target["home_team_key"]
    assert docs["fixtures_canonical"][0]["away_team_key"] == target["away_team_key"]


def test_run_live_match_enrichment_window_flags_missing_statistics() -> None:
    def transport(url: str, headers: dict[str, str], timeout_seconds: int) -> HttpJsonResponse:  # noqa: ARG001
        if url.endswith("/event/14671649"):
            return HttpJsonResponse(
                status=200,
                headers={"content-type": "application/json"},
                data={
                    "event": {"status": {"type": "finished"},
                        "homeTeam": {"id": 2946, "name": "Adelaide United"},
                        "awayTeam": {"id": 42210, "name": "Melbourne City"},
                    }
                },
            )
        return HttpJsonResponse(status=404, headers={}, data=None)

    summary = run_live_match_enrichment_window(
        targets=[build_fixture_target()],
        support_docs=build_support_docs(),
        source_workflow="update-teamstats-and-teamprofiles.yml",
        source_config=EnrichmentSourceConfig.from_env({}),
        dry_run=True,
        transport=transport,
    )

    assert summary["target_matches"] == 1
    assert summary["matched_targets"] == 0
    assert summary["errors"] == 1
    assert summary["raw_match_statistics"] == 0
    assert summary["match_results_canonical"] == 0
    assert summary["parity_status_counts"] == {"mismatch": 1}
    assert summary["audit_status_counts"] == {"warn": 1}


def test_run_live_match_enrichment_window_recovers_scores_from_incidents() -> None:
    def transport(url: str, headers: dict[str, str], timeout_seconds: int) -> HttpJsonResponse:  # noqa: ARG001
        if url.endswith("/event/14671649"):
            return HttpJsonResponse(status=403, headers={}, data=None)
        if url.endswith("/event/14671649/statistics"):
            return HttpJsonResponse(
                status=200,
                headers={"content-type": "application/json"},
                data={
                    "statistics": [
                        {
                            "period": "ALL",
                            "groups": [
                                {
                                    "groupName": "Match overview",
                                    "statisticsItems": [
                                        {"key": "cornerKicks", "homeValue": 6, "awayValue": 5},
                                    ],
                                }
                            ],
                        }
                    ]
                },
            )
        if url.endswith("/event/14671649/incidents"):
            return HttpJsonResponse(
                status=200,
                headers={"content-type": "application/json"},
                data={
                    "incidents": [
                        {"text": "HT", "homeScore": 1, "awayScore": 0, "time": 45, "addedTime": 999},
                        {"text": "FT", "homeScore": 2, "awayScore": 1, "time": 90, "addedTime": 999},
                    ]
                },
            )
        if url.endswith("/event/14671649/shotmap"):
            return HttpJsonResponse(
                status=200,
                headers={"content-type": "application/json"},
                data={"shotmap": [{"isHome": True, "time": 10}]},
            )
        return HttpJsonResponse(status=404, headers={}, data=None)

    summary = run_live_match_enrichment_window(
        targets=[build_fixture_target()],
        support_docs=build_support_docs(),
        source_workflow="update-teamstats-and-teamprofiles.yml",
        source_config=EnrichmentSourceConfig.from_env({}),
        dry_run=True,
        transport=transport,
    )

    assert summary["errors"] == 0
    assert summary["matched_targets"] == 1
    assert summary["match_results_canonical"] == 1
    assert summary["parity_status_counts"] == {"matched": 1}
    assert summary["audit_status_counts"] == {"ok": 1}
    assert summary["match_rows"][0]["result_source"] == "sofascore-public-incidents"
    assert summary["match_rows"][0]["has_scores"] == True


def test_mismatched_event_never_grades_an_archived_prediction():
    for fields in ({"id": 77}, {"homeTeam": {"id": 42210}}, {"awayTeam": {"id": 2946}},
                   {"startTimestamp": 1797854400}):
        calls = []

        def transport(url, headers, timeout_seconds):
            calls.append(url)
            return HttpJsonResponse(status=200, headers={}, data={
                "event": {"status": {"type": "finished"}, **fields}
            })

        result = build_live_match_enrichment_source_rows(
            targets=[{**build_fixture_target(), "home_team_id": 2946, "away_team_id": 42210}],
            transport=transport, source_config=EnrichmentSourceConfig.from_env({}),
        )
        assert len(calls) == 1 and not result["source_rows"]
        assert result["match_rows"][0]["error"]["type"] == "fixture_mismatch"


def test_nonfinal_fallback_event_never_settles_from_partial_stats():
    calls = []

    def transport(url, headers, timeout_seconds):
        calls.append(url)
        if len(calls) == 1:
            return HttpJsonResponse(status=403, headers={}, data=None)
        return HttpJsonResponse(status=200, headers={}, data={
            "event": {"status": {"type": "inprogress"}, "homeScore": 2, "awayScore": 1}
        })

    result = build_live_match_enrichment_source_rows(
        targets=[build_fixture_target()], transport=transport,
        source_config=EnrichmentSourceConfig.from_env({"RAPIDAPI_KEY": "test"}),
    )
    assert len(calls) == 2 and result["source_rows"] == []
    assert result["match_rows"][0]["error"]["type"] == "not_finished"
