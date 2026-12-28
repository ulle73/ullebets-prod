from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace

from ullebets_v2.odds.discovery import extract_event_list, find_unibet_event_for_match
from ullebets_v2.odds.mapper import map_unibet_odds
from ullebets_v2.odds.persistence import persist_odds_records
from ullebets_v2.odds.service import build_smoke_targets_for_league, load_legacy_backtest_targets, run_unibet_odds_ingest


class FakeUpdateResult:
    def __init__(self, *, upserted: bool) -> None:
        self.upserted_id = "new" if upserted else None


class FakeCollection:
    def __init__(self) -> None:
        self.docs: list[dict] = []

    def _matches(self, doc: dict, query: dict) -> bool:
        return all(doc.get(key) == value for key, value in query.items())

    def update_one(self, query: dict, update: dict, upsert: bool = False) -> FakeUpdateResult:
        for doc in self.docs:
            if self._matches(doc, query):
                doc.update(update.get("$set", {}))
                return FakeUpdateResult(upserted=False)
        if not upsert:
            return FakeUpdateResult(upserted=False)
        new_doc = dict(query)
        new_doc.update(update.get("$setOnInsert", {}))
        new_doc.update(update.get("$set", {}))
        self.docs.append(new_doc)
        return FakeUpdateResult(upserted=True)

    def insert_one(self, doc: dict) -> None:
        self.docs.append(dict(doc))

    def bulk_write(self, operations, *, ordered=False):
        assert ordered is False
        count = sum(self.update_one(op._filter, op._doc, upsert=op._upsert).upserted_id is not None for op in operations)
        return SimpleNamespace(upserted_count=count)

    def find(self, query: dict | None = None, projection: dict | None = None):  # noqa: ARG002
        query = query or {}
        return [doc for doc in self.docs if self._matches(doc, query)]

    def count_documents(self, query: dict | None = None) -> int:
        if not query:
            return len(self.docs)
        return sum(1 for doc in self.docs if self._matches(doc, query))


class FakeDatabase(dict):
    def __getitem__(self, collection_name: str) -> FakeCollection:
        if collection_name not in self:
            self[collection_name] = FakeCollection()
        return dict.__getitem__(self, collection_name)


class FakeHistoricalCollection:
    def __init__(self, docs: list[dict]) -> None:
        self.docs = docs
        self.find_calls = 0

    def find(self, query: dict | None = None, projection: dict | None = None):  # noqa: ARG002
        self.find_calls += 1
        query = query or {}
        rows = list(self.docs)
        if "matchDate" in query:
            match_date_value = query["matchDate"]
            if isinstance(match_date_value, dict) and "$in" in match_date_value:
                rows = [row for row in rows if row.get("matchDate") in set(match_date_value["$in"])]
            else:
                rows = [row for row in rows if row.get("matchDate") == match_date_value]
        return rows


class FakeHistoricalDatabase(dict):
    def __getitem__(self, collection_name: str):
        return dict.__getitem__(self, collection_name)


class FakeOracle:
    def lookup_event(self, match_info: dict) -> dict:
        return {
            "eventId": "evt-1",
            "homeTeam": match_info["homeTeam"],
            "awayTeam": match_info["awayTeam"],
        }

    def map_odds(self, bet_offers: list[dict], home_team: str, away_team: str) -> list[dict]:
        return map_unibet_odds(bet_offers, home_team, away_team)


class BrokenOracle:
    def lookup_event(self, match_info: dict) -> dict:  # noqa: ARG002
        raise RuntimeError("legacy oracle unavailable")

    def map_odds(self, bet_offers: list[dict], home_team: str, away_team: str) -> list[dict]:  # noqa: ARG002
        raise RuntimeError("legacy mapper unavailable")


def build_support_docs() -> dict:
    return {
        "leagues": [
            {
                "league_key": "premier-league",
                "league_name": "Premier League",
                "unibet_base_url": "https://example.test/premier-league/listview.json",
                "unibet_lookup_slugs": ["premier league"],
            }
        ],
        "teams": [
            {"team_name": "Arsenal", "league_key": "premier-league", "team_key": "premier-league:arsenal"},
            {"team_name": "Bournemouth", "league_key": "premier-league", "team_key": "premier-league:bournemouth"},
        ],
    }


def build_list_view_payload() -> dict:
    return {
        "events": [
            {
                "event": {
                    "id": "evt-2",
                    "homeName": "Arsenal",
                    "awayName": "Bournemouth",
                    "start": "2026-06-23T18:00:00Z",
                    "group": "Wrong League",
                }
            },
            {
                "event": {
                    "id": "evt-1",
                    "homeName": "Bournemouth",
                    "awayName": "Arsenal",
                    "start": "2026-06-22T18:00:00Z",
                    "group": "Premier League",
                }
            },
        ]
    }


def build_event_payload() -> dict:
    return {
        "betOffers": [
            {
                "criterion": {"label": "Antal hörnor"},
                "outcomes": [
                    {"label": "Över", "englishLabel": "Over", "odds": 1500, "line": 3500},
                    {"label": "Under", "englishLabel": "Under", "odds": 2500, "line": 3500},
                ],
            }
        ]
    }


def fake_transport(url: str, headers: dict[str, str], timeout_seconds: int):  # noqa: ARG001
    class Response:
        def __init__(self, status: int, data: dict) -> None:
            self.status = status
            self.data = data
            self.headers = {}

    if "betoffer/event/" in url:
        return Response(200, build_event_payload())
    return Response(200, build_list_view_payload())


def build_legacy_backtest_doc(*, with_snapshots: bool = False) -> dict:
    doc = {
        "matchDate": "2025-10-08",
        "matchId": 14689178,
        "league": "Premier League",
        "homeTeam": "Arsenal",
        "awayTeam": "Bournemouth",
        "eventId": "evt-legacy",
        "url": "https://legacy.test/event/evt-legacy",
        "generatedAt": "2025-10-08T10:00:00Z",
        "lines": [
            {
                "statKey": "cornerKicks",
                "scope": "total",
                "period": "ALL",
                "condition": "över",
                "line": 10.5,
                "odds": 1.95,
                "value": 8.4,
                "evDetails": {"evPctUniversalOptimized": 8.4},
                "homeTeam": "Arsenal",
                "awayTeam": "Bournemouth",
            },
            {
                "statKey": "cornerKicks",
                "scope": "total",
                "period": "ALL",
                "condition": "under",
                "line": 10.5,
                "odds": 1.87,
                "value": -2.1,
                "evDetails": {"evPctUniversalOptimized": -2.1},
                "homeTeam": "Arsenal",
                "awayTeam": "Bournemouth",
            },
            {
                "statKey": "totalShots",
                "scope": "home",
                "period": "ALL",
                "condition": "över",
                "line": 11.5,
                "odds": 1.72,
                "value": 3.5,
                "evDetails": {"evPctUniversalOptimized": 3.5},
                "homeTeam": "Arsenal",
                "awayTeam": "Bournemouth",
            },
        ],
    }
    if with_snapshots:
        doc["snapshots"] = [
            {
                "type": "forward",
                "fetchedAt": datetime(2025, 10, 5, 10, 0, tzinfo=UTC),
                "lines": [
                    {
                        "statKey": "cornerKicks",
                        "scope": "total",
                        "period": "ALL",
                        "condition": "över",
                        "line": 10.5,
                        "odds": 1.81,
                        "value": 4.0,
                        "homeTeam": "Arsenal",
                        "awayTeam": "Bournemouth",
                    }
                ],
            },
            {
                "type": "forward",
                "fetchedAt": datetime(2025, 10, 6, 10, 0, tzinfo=UTC),
                "lines": [
                    {
                        "statKey": "cornerKicks",
                        "scope": "total",
                        "period": "ALL",
                        "condition": "över",
                        "line": 10.5,
                        "odds": 1.89,
                        "value": 5.0,
                        "homeTeam": "Arsenal",
                        "awayTeam": "Bournemouth",
                    }
                ],
            },
            {
                "type": "backtest",
                "fetchedAt": datetime(2025, 10, 8, 10, 0, tzinfo=UTC),
                "lines": doc["lines"],
            },
            {
                "type": "closing",
                "fetchedAt": datetime(2025, 10, 8, 17, 52, tzinfo=UTC),
                "lines": [
                    {
                        "statKey": "cornerKicks",
                        "scope": "total",
                        "period": "ALL",
                        "condition": "över",
                        "line": 10.5,
                        "odds": 2.02,
                        "value": 6.1,
                        "homeTeam": "Arsenal",
                        "awayTeam": "Bournemouth",
                    }
                ],
            },
        ]
    return doc


def test_map_unibet_odds_matches_original_mapper_behavior() -> None:
    legacy = map_unibet_odds(
        [
            {
                "criterion": {"label": "Totala hörnor"},
                "outcomes": [
                    {"label": "Över", "englishLabel": "Over", "odds": 1500, "line": 3500},
                    {"label": "Under", "englishLabel": "Under", "odds": 2500, "line": 3500},
                ],
            }
        ],
        "Arsenal",
        "Bournemouth",
    )
    player_specific = map_unibet_odds(
        [
            {
                "criterion": {"label": "Antal skott på mål av spelaren (avgörs genom Opta Data)"},
                "outcomes": [
                    {"label": "Över", "englishLabel": "Over", "odds": 5800, "line": 500},
                ],
            }
        ],
        "Arsenal",
        "Bournemouth",
    )

    assert len(legacy) == 1
    assert legacy[0]["statKey"] == "cornerKicks"
    assert legacy[0]["odds"] == {"over": 1.5, "under": 2.5}
    assert player_specific == []


def test_interval_quotes_never_become_regulation_or_half_markets() -> None:
    outcome = {"englishLabel": "Over", "odds": 2170, "line": 1500}
    offers = [
        {"criterion": {"label": "Totala hörnor för Bologna - 0:00-14:59"}},
        {"criterion": {"label": "Totala hörnor för Bologna - 0:00–4:59"}},
        {"criterion": {"label": "Totala hörnor", "order": [0, 14]}},
        {"criterion": {"label": "Totala hörnor", "englishLabel": "Total Corners Interval"}},
        {"criterion": {"label": "Antal skott på mål", "id": 2100121908}},
        {"betOffer": {"criterion": {"label": "Antal skott på mål", "order": [15, 29]}}},
        {"criterion": {"label": "Totala skott - 15:00 - 29:59"}},
        {"criterion": {"label": "Totala hörnor - första halvlek - 0:00-14:59"}},
    ]
    for offer in offers:
        assert not map_unibet_odds([{**offer, "outcomes": [outcome]}], "Fiorentina", "Bologna")

    valid = {"criterion": {"label": "Antal skott på mål", "order": [], "lifetime": "FULL_TIME"},
             "outcomes": [outcome]}
    half = {"criterion": {"label": "Totala hörnor - andra halvlek", "order": []},
            "outcomes": [outcome]}
    mapped = map_unibet_odds([valid, half, {**offers[4], "outcomes": [outcome]}])
    assert [(row["statKey"], row["period"], row["line"]) for row in mapped] == [
        ("shotsOnGoal", "ALL", 1.5), ("cornerKicks", "2ND", 1.5),
    ]


def test_map_unibet_odds_includes_goal_kicks_and_throw_ins() -> None:
    mapped = map_unibet_odds(
        [
            {
                "criterion": {"label": "Totalt antal insparkar - Arsenal - första halvlek"},
                "outcomes": [
                    {"englishLabel": "Over", "odds": 1900, "line": 4500},
                    {"englishLabel": "Under", "odds": 1800, "line": 4500},
                ],
            },
            {
                "criterion": {"label": "Totala inkast"},
                "outcomes": [
                    {"englishLabel": "Over", "odds": 2050, "line": 39500},
                    {"englishLabel": "Under", "odds": 1700, "line": 39500},
                ],
            },
        ],
        "Arsenal",
        "Bournemouth",
    )

    assert mapped == [
        {
            "statKey": "goalKicks",
            "scope": "home",
            "period": "1ST",
            "line": 4.5,
            "odds": {"over": 1.9, "under": 1.8},
        },
        {
            "statKey": "throwIns",
            "scope": "total",
            "period": "ALL",
            "line": 39.5,
            "odds": {"over": 2.05, "under": 1.7},
        },
    ]


def test_find_unibet_event_for_match_prefers_league_and_swapped_team_order() -> None:
    support_docs = build_support_docs()
    match = {
        "match_key": "match-1",
        "league_name": "Premier League",
        "home_team_name": "Arsenal",
        "away_team_name": "Bournemouth",
        "start_time": datetime(2026, 6, 22, 18, 0, tzinfo=UTC),
    }

    discovered = find_unibet_event_for_match(
        match=match,
        list_view_events=extract_event_list(build_list_view_payload()),
        support_docs=support_docs,
    )

    assert discovered is not None
    assert discovered.event_id == "evt-1"
    assert discovered.home_team_name == "Arsenal"
    assert discovered.away_team_name == "Bournemouth"


def test_find_unibet_event_for_match_handles_brazil_regional_suffix_aliases() -> None:
    support_docs = {
        "leagues": [
            {
                "league_key": "brasileirao-serie-a",
                "league_name": "Brasileirão Série A",
                "unibet_base_url": "https://example.test/brasileirao/listview.json",
                "unibet_lookup_slugs": ["brasileirao serie a"],
            }
        ],
        "teams": [],
    }
    match = {
        "match_key": "match-brasil",
        "league_name": "Brasileirão Série A",
        "home_team_name": "Corinthians",
        "away_team_name": "Athletico",
        "start_time": datetime(2026, 7, 30, 22, 30, tzinfo=UTC),
    }
    list_view_events = [
        {
            "id": "evt-brasil",
            "homeName": "Corinthians-SP",
            "awayName": "Athletico Paranaense-PR",
            "start": "2026-07-30T22:30:00Z",
            "group": "Brasileirao Serie A",
        }
    ]

    discovered = find_unibet_event_for_match(
        match=match,
        list_view_events=list_view_events,
        support_docs=support_docs,
    )

    assert discovered is not None
    assert discovered.event_id == "evt-brasil"
    assert discovered.home_team_name == "Corinthians"
    assert discovered.away_team_name == "Athletico"


def test_build_smoke_targets_for_league_filters_to_requested_window() -> None:
    targets = build_smoke_targets_for_league(
        league_name="Premier League",
        support_docs=build_support_docs(),
        transport=fake_transport,
        limit=5,
        fetched_at=datetime(2026, 6, 22, 10, 0, tzinfo=UTC),
        reference_time=datetime(2026, 6, 22, 10, 0, tzinfo=UTC),
        max_days_ahead=2,
    )

    assert [target["match_key"] for target in targets] == ["smoke:evt-1"]


def test_persist_odds_records_is_rerun_safe() -> None:
    database = FakeDatabase()
    metrics_first = persist_odds_records(
        database,
        raw_docs=[
            {
                "raw_key": "list_view|premier-league|2026-06-22T10:00:00+00:00|abc",
                "payload_hash": "abc",
                "payload_kind": "list_view",
            }
        ],
        event_link_docs=[{"event_id": "evt-1", "match_key": "match-1"}],
        market_offer_docs=[{"match_key": "match-1", "offer_key": "match-1|cornerKicks|total|ALL|3.5"}],
        parity_rows=[
            {
                "old_workflow": "run-unibet-forward.yml",
                "report_date": "2026-06-22",
            }
        ],
        audit_rows=[
            {
                "audit_type": "odds_ingest",
                "scope_key": "run-unibet-forward.yml",
                "report_date": "2026-06-22",
            }
        ],
        health_rows=[
            {
                "job_name": "ingest_unibet_odds",
                "report_date": "2026-06-22",
            }
        ],
    )
    metrics_second = persist_odds_records(
        database,
        raw_docs=[
            {
                "raw_key": "list_view|premier-league|2026-06-22T10:00:00+00:00|abc",
                "payload_hash": "abc",
                "payload_kind": "list_view",
            }
        ],
        event_link_docs=[{"event_id": "evt-1", "match_key": "match-1"}],
        market_offer_docs=[{"match_key": "match-1", "offer_key": "match-1|cornerKicks|total|ALL|3.5"}],
        parity_rows=[
            {
                "old_workflow": "run-unibet-forward.yml",
                "report_date": "2026-06-22",
            }
        ],
        audit_rows=[
            {
                "audit_type": "odds_ingest",
                "scope_key": "run-unibet-forward.yml",
                "report_date": "2026-06-22",
            }
        ],
        health_rows=[
            {
                "job_name": "ingest_unibet_odds",
                "report_date": "2026-06-22",
            }
        ],
    )

    assert metrics_first["raw_upserts"] == 1
    assert metrics_second["raw_upserts"] == 0
    assert database["raw_odds_kambi"].count_documents() == 1
    assert database["unibet_event_links"].count_documents() == 1
    assert database["market_offers"].count_documents() == 1
    assert database["parity_reports"].count_documents() == 1
    assert database["audit_reports"].count_documents() == 1
    assert database["health_reports"].count_documents() == 1


def test_persist_odds_records_dedupes_market_offers_by_offer_key() -> None:
    database = FakeDatabase()

    metrics = persist_odds_records(
        database,
        raw_docs=[],
        event_link_docs=[],
        market_offer_docs=[
            {"match_key": "match-1", "offer_key": "match-1|cornerKicks|total|ALL|3.5", "event_id": "evt-1"},
            {"match_key": "match-1", "offer_key": "match-1|cornerKicks|total|ALL|3.5", "event_id": "evt-1"},
        ],
        parity_rows=[],
        audit_rows=[],
        health_rows=[],
    )

    assert metrics["market_offer_upserts"] == 1
    assert database["market_offers"].count_documents() == 1


def test_persist_odds_records_reuses_existing_market_offer_by_offer_key_only() -> None:
    database = FakeDatabase()

    metrics_first = persist_odds_records(
        database,
        raw_docs=[],
        event_link_docs=[],
        market_offer_docs=[
            {"match_key": None, "offer_key": "shared-offer", "event_id": "evt-1", "line": 3.5},
        ],
        parity_rows=[],
        audit_rows=[],
        health_rows=[],
    )
    metrics_second = persist_odds_records(
        database,
        raw_docs=[],
        event_link_docs=[],
        market_offer_docs=[
            {"match_key": "match-1", "offer_key": "shared-offer", "event_id": "evt-2", "line": 4.5},
        ],
        parity_rows=[],
        audit_rows=[],
        health_rows=[],
    )

    assert metrics_first["market_offer_upserts"] == 1
    assert metrics_second["market_offer_upserts"] == 0
    assert database["market_offers"].count_documents() == 1
    assert database["market_offers"].docs[0]["match_key"] == "match-1"
    assert database["market_offers"].docs[0]["event_id"] == "evt-2"
    assert database["market_offers"].docs[0]["line"] == 4.5


def test_run_unibet_odds_ingest_dry_run_matches_oracle() -> None:
    summary = run_unibet_odds_ingest(
        targets=[
            {
                "match_key": "match-1",
                "league_key": "premier-league",
                "league_name": "Premier League",
                "home_team_name": "Arsenal",
                "away_team_name": "Bournemouth",
                "start_time": datetime(2026, 6, 22, 18, 0, tzinfo=UTC),
            }
        ],
        support_docs=build_support_docs(),
        source_workflow="run-unibet-forward.yml",
        dry_run=True,
        transport=fake_transport,
        oracle=FakeOracle(),
        fetched_at=datetime(2026, 6, 22, 10, 0, tzinfo=UTC),
        return_documents=True,
    )

    assert summary["matched_events"] == 1
    assert summary["raw_docs"] == 2
    assert summary["event_links"] == 1
    assert summary["market_offers"] == 1
    assert summary["parity_status_counts"] == {"matched": 1}
    assert summary["audit_status_counts"] == {"ok": 1}
    assert summary["health_status_counts"] == {"ok": 1}
    assert summary["match_rows"][0]["v2_event_id"] == "evt-1"
    assert summary["match_rows"][0]["oracle_event_id"] == "evt-1"
    assert summary["documents"]["raw_docs"][0]["source_date"] == "2026-06-22"
    assert summary["documents"]["market_offer_docs"][0]["source_provider"] == "kambi"
    assert summary["documents"]["market_offer_docs"][0]["payload_kind"] == "event_odds"


def test_run_unibet_odds_ingest_dry_run_native_mode_is_clean_without_legacy_reference() -> None:
    summary = run_unibet_odds_ingest(
        targets=[
            {
                "match_key": "match-1",
                "league_key": "premier-league",
                "league_name": "Premier League",
                "home_team_name": "Arsenal",
                "away_team_name": "Bournemouth",
                "start_time": datetime(2026, 6, 22, 18, 0, tzinfo=UTC),
            }
        ],
        support_docs=build_support_docs(),
        source_workflow="run-unibet-forward.yml",
        dry_run=True,
        transport=fake_transport,
        fetched_at=datetime(2026, 6, 22, 10, 0, tzinfo=UTC),
    )

    assert summary["matched_events"] == 1
    assert summary["raw_docs"] == 2
    assert summary["event_links"] == 1
    assert summary["market_offers"] == 1
    assert summary["parity_status_counts"] == {"matched": 1}
    assert summary["audit_status_counts"] == {"ok": 1}
    assert summary["health_status_counts"] == {"ok": 1}
    assert summary["match_rows"][0]["oracle_requested"] is False
    assert summary["match_rows"][0]["oracle_event_id"] is None


def test_run_unibet_odds_ingest_dry_run_handles_empty_target_window() -> None:
    summary = run_unibet_odds_ingest(
        targets=[],
        support_docs=build_support_docs(),
        source_workflow="run-unibet-forward.yml",
        dry_run=True,
        fetched_at=datetime(2026, 6, 22, 10, 0, tzinfo=UTC),
    )

    assert summary["target_matches"] == 0
    assert summary["raw_docs"] == 0
    assert summary["event_links"] == 0
    assert summary["market_offers"] == 0
    assert summary["parity_status_counts"] == {"no_targets": 1}
    assert summary["audit_status_counts"] == {"ok": 1}
    assert summary["health_status_counts"] == {"ok": 1}


def test_run_unibet_odds_ingest_dry_run_continues_when_legacy_oracle_fails() -> None:
    summary = run_unibet_odds_ingest(
        targets=[
            {
                "match_key": "match-1",
                "league_key": "premier-league",
                "league_name": "Premier League",
                "home_team_name": "Arsenal",
                "away_team_name": "Bournemouth",
                "start_time": datetime(2026, 6, 22, 18, 0, tzinfo=UTC),
            }
        ],
        support_docs=build_support_docs(),
        source_workflow="run-unibet-forward.yml",
        dry_run=True,
        transport=fake_transport,
        oracle=BrokenOracle(),
        fetched_at=datetime(2026, 6, 22, 10, 0, tzinfo=UTC),
    )

    assert summary["matched_events"] == 1
    assert summary["market_offers"] == 1
    assert summary["errors"] == 0
    assert summary["oracle_errors"] == 1
    assert summary["parity_status_counts"] == {"missing_oracle": 1}
    assert summary["audit_status_counts"] == {"ok": 1}
    assert summary["health_status_counts"] == {"ok": 1}
    assert summary["match_rows"][0]["oracle_error"]["message"] == "legacy oracle unavailable"


def test_run_unibet_odds_ingest_marks_missing_historical_replay_source() -> None:
    historical_database = FakeHistoricalDatabase()
    historical_database["unibet-backtest"] = FakeHistoricalCollection([])

    summary = run_unibet_odds_ingest(
        targets=[
            {
                "match_key": "match-legacy-gap",
                "source_match_id": 14689178,
                "league_key": "premier-league",
                "league_name": "Premier League",
                "home_team_name": "Arsenal",
                "away_team_name": "Bournemouth",
                "start_time": datetime(2025, 10, 8, 18, 0, tzinfo=UTC),
                "source_date": "2025-10-08",
            }
        ],
        support_docs=build_support_docs(),
        source_workflow="run-unibet-backtests.yml",
        dry_run=True,
        transport=fake_transport,
        legacy_backtest_database=historical_database,
        fetched_at=datetime(2026, 6, 22, 10, 0, tzinfo=UTC),
    )

    assert summary["matched_events"] == 0
    assert summary["historical_source_missing"] == 1
    assert summary["parity_status_counts"] == {"missing_oracle": 1}
    assert summary["audit_status_counts"] == {"warn": 1}
    assert summary["health_status_counts"] == {"warn": 1}
    assert summary["match_rows"][0]["historical_source_checked"] is True


def test_run_unibet_odds_ingest_replays_historical_source_without_live_fetch() -> None:
    historical_database = FakeHistoricalDatabase()
    historical_collection = FakeHistoricalCollection([build_legacy_backtest_doc()])
    historical_database["unibet-backtest"] = historical_collection

    def failing_transport(url: str, headers: dict[str, str], timeout_seconds: int):  # noqa: ARG001
        raise AssertionError(f"live transport should not be used in replay mode: {url}")

    summary = run_unibet_odds_ingest(
        targets=[
            {
                "match_key": "match-legacy-present",
                "source_match_id": 14689178,
                "league_key": "premier-league",
                "league_name": "Premier League",
                "home_team_name": "Arsenal",
                "away_team_name": "Bournemouth",
                "start_time": datetime(2025, 10, 8, 18, 0, tzinfo=UTC),
                "source_date": "2025-10-08",
            }
        ],
        support_docs=build_support_docs(),
        source_workflow="run-unibet-backtests.yml",
        dry_run=True,
        transport=failing_transport,
        legacy_backtest_database=historical_database,
        fetched_at=datetime(2026, 6, 22, 10, 0, tzinfo=UTC),
        return_documents=True,
    )

    assert summary["matched_events"] == 1
    assert summary["raw_docs"] == 1
    assert summary["event_links"] == 1
    assert summary["market_offers"] == 2
    assert summary["historical_source_missing"] == 0
    assert summary["parity_status_counts"] == {"matched": 1}
    assert summary["audit_status_counts"] == {"ok": 1}
    assert summary["health_status_counts"] == {"ok": 1}
    assert summary["match_rows"][0]["v2_event_id"] == "evt-legacy"
    assert summary["match_rows"][0]["historical_offer_count"] == 2
    assert summary["match_rows"][0]["historical_source_found"] is True
    assert summary["documents"]["raw_docs"][0]["source_provider"] == "legacy_unibet_backtest"
    assert summary["documents"]["raw_docs"][0]["source_date"] == "2025-10-08"
    assert summary["documents"]["event_link_docs"][0]["source_provider"] == "legacy_unibet_backtest"
    assert summary["documents"]["event_link_docs"][0]["source_date"] == "2025-10-08"
    assert summary["documents"]["market_offer_docs"][0]["source_provider"] == "legacy_unibet_backtest"
    assert summary["documents"]["market_offer_docs"][0]["payload_kind"] == "legacy_unibet_backtest"
    assert summary["documents"]["market_offer_docs"][0]["source_date"] == "2025-10-08"
    assert historical_collection.find_calls == 1


def test_run_unibet_odds_ingest_reuses_legacy_date_cache_across_multiple_matches() -> None:
    historical_database = FakeHistoricalDatabase()
    historical_collection = FakeHistoricalCollection([build_legacy_backtest_doc()])
    historical_database["unibet-backtest"] = historical_collection

    summary = run_unibet_odds_ingest(
        targets=[
            {
                "match_key": "match-legacy-present-1",
                "source_match_id": 14689178,
                "league_key": "premier-league",
                "league_name": "Premier League",
                "home_team_name": "Arsenal",
                "away_team_name": "Bournemouth",
                "start_time": datetime(2025, 10, 8, 18, 0, tzinfo=UTC),
                "source_date": "2025-10-08",
            },
            {
                "match_key": "match-legacy-present-2",
                "source_match_id": 14689178,
                "league_key": "premier-league",
                "league_name": "Premier League",
                "home_team_name": "Arsenal",
                "away_team_name": "Bournemouth",
                "start_time": datetime(2025, 10, 8, 20, 0, tzinfo=UTC),
                "source_date": "2025-10-08",
            },
        ],
        support_docs=build_support_docs(),
        source_workflow="run-unibet-backtests.yml",
        dry_run=True,
        transport=fake_transport,
        legacy_backtest_database=historical_database,
        fetched_at=datetime(2026, 6, 22, 10, 0, tzinfo=UTC),
    )

    assert summary["matched_events"] == 2
    assert summary["historical_source_missing"] == 0
    assert historical_collection.find_calls == 1


def test_load_legacy_backtest_targets_reuses_legacy_match_scans_for_shared_dates() -> None:
    historical_database = FakeHistoricalDatabase()
    historical_database["unibet-backtest"] = FakeHistoricalCollection(
        [
            build_legacy_backtest_doc(),
            {
                **build_legacy_backtest_doc(),
                "matchId": 14689179,
                "homeTeam": "Bournemouth",
                "awayTeam": "Arsenal",
            },
        ]
    )
    historical_database["match-for-date"] = FakeHistoricalCollection(
        [
            {
                "full": [
                    {
                        "date": "2025-10-08",
                        "matches": [
                            {
                                "id": 14689178,
                                "startTimestamp": 1759946400,
                                "homeTeam": {"name": "Arsenal"},
                                "awayTeam": {"name": "Bournemouth"},
                            },
                            {
                                "id": 14689179,
                                "startTimestamp": 1759953600,
                                "homeTeam": {"name": "Bournemouth"},
                                "awayTeam": {"name": "Arsenal"},
                            },
                        ],
                    }
                ]
            }
        ]
    )
    historical_database["teamstats"] = FakeHistoricalCollection([])

    targets = load_legacy_backtest_targets(
        dates=["2025-10-08"],
        support_docs=build_support_docs(),
        legacy_backtest_database=historical_database,
        legacy_match_database=historical_database,
    )

    assert len(targets) == 2
    assert historical_database["match-for-date"].find_calls == 1
    assert historical_database["teamstats"].find_calls == 0


def test_run_unibet_odds_ingest_marks_empty_historical_offer_set() -> None:
    historical_database = FakeHistoricalDatabase()
    historical_database["unibet-backtest"] = FakeHistoricalCollection(
        [
            {
                "matchDate": "2025-10-08",
                "matchId": 14689178,
                "league": "Premier League",
                "homeTeam": "Arsenal",
                "awayTeam": "Bournemouth",
                "eventId": "evt-legacy",
            }
        ]
    )

    summary = run_unibet_odds_ingest(
        targets=[
            {
                "match_key": "match-legacy-present",
                "source_match_id": 14689178,
                "league_key": "premier-league",
                "league_name": "Premier League",
                "home_team_name": "Arsenal",
                "away_team_name": "Bournemouth",
                "start_time": datetime(2025, 10, 8, 18, 0, tzinfo=UTC),
                "source_date": "2025-10-08",
            }
        ],
        support_docs=build_support_docs(),
        source_workflow="run-unibet-backtests.yml",
        dry_run=True,
        legacy_backtest_database=historical_database,
        fetched_at=datetime(2026, 6, 22, 10, 0, tzinfo=UTC),
    )

    assert summary["matched_events"] == 1
    assert summary["market_offers"] == 0
    assert summary["historical_source_missing"] == 0
    assert summary["parity_status_counts"] == {"matched": 1}
    assert summary["audit_status_counts"] == {"warn": 1}
    assert summary["health_status_counts"] == {"warn": 1}
    assert summary["match_rows"][0]["historical_source_found"] is True


def test_criterion_scope_beats_canonical_aliases_and_overlapping_names():
    def offer(criterion, label):
        return {"criterion": {"id": criterion, "label": label},
                "outcomes": [{"line": 3500, "odds": 2100, "englishLabel": "Over"}]}

    markets = [offer(1002035672, "Antal skott på mål av Sydney"),
               offer("2100044968", "Antal hörnor för Western Sydney Wanderers - Första halvlek"),
               offer(1004544391, "Antal skott av Western Sydney Wanderers"),
               offer(1001159897, "Antal hörnor")]
    for home in ("Sydney FC", "Sydney"):
        rows = map_unibet_odds(markets, home, "Western Sydney Wanderers")
        assert [r["scope"] for r in rows] == ["home", "away", "away", "total"]
    assert not map_unibet_odds([offer(1002035672, "Antal skott av Sydney")])
    assert not map_unibet_odds([offer(2100044968, "Antal hörnor för Sydney")])
    event = find_unibet_event_for_match(
        match={"home_team_name": "Western Sydney Wanderers", "away_team_name": "Sydney FC"},
        list_view_events=[{"id": 12, "homeName": "Sydney", "awayName": "Western Sydney Wanderers"}],
        support_docs={"teams": [{"team_name": "Sydney FC"}]})
    assert event.source_reversed
    reversed_rows = map_unibet_odds(markets, event.home_team_name, event.away_team_name,
                                    source_reversed=event.source_reversed)
    assert [r["scope"] for r in reversed_rows] == ["away", "home", "home", "total"]


def test_verified_team_aliases_still_require_the_exact_opponent_and_window():
    for official, bookmaker in [
        ("M\xe1laga CF", "M\xe1laga"), ("Hull City", "Hull "), ("Deportivo de A Coru\xf1a", "Dep. La Coru\xf1a")
    ]:
        match = {"home_team_name": "Opponent", "away_team_name": official, "start_time": "2026-12-20T13:00:00Z"}
        event = {"homeName": "Opponent", "awayName": bookmaker, "start": match["start_time"], "id": 123}
        assert find_unibet_event_for_match(match=match, list_view_events=[event], support_docs={}).event_id == "123"
        for changes in ({"homeName": "Wrong"}, {"start": "2026-12-22T13:00:00Z"}):
            assert not find_unibet_event_for_match(match=match, list_view_events=[{**event, **changes}], support_docs={})


def test_the_short_swedish_names_at_unibet_find_their_matches() -> None:
    # Unibet's own list 2026-12-28. Five teams never got any odds, since the list in Swedish uses other names than the one in English.
    start = "2026-12-29T19:45:00Z"
    for home, away, there_home, there_away in (
        ("Swansea City", "Queens Park Rangers", "Swansea", "QPR"), ("Bristol City", "Stoke City", "Bristol City", "Stoke"),
        ("West Bromwich Albion", "Preston North End", "West Bromwich", "Preston"), ("Real Racing Club", "Athletic Club", "Racing Santander", "Athletic Bilbao"),
    ):
        event = {"id": 7, "homeName": there_home, "awayName": there_away, "start": start}
        match = {"home_team_name": home, "away_team_name": away, "start_time": start}
        found = find_unibet_event_for_match(match=match, list_view_events=[event], support_docs={})
        assert found and found.event_id == "7" and not found.source_reversed
        assert find_unibet_event_for_match(match={**match, "away_team_name": "Bristol Rovers"}, list_view_events=[event], support_docs={}) is None
