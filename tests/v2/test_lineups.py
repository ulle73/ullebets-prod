from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from threading import Event
from types import SimpleNamespace

import pytest

from ullebets_v2 import lineups
from ullebets_v2.enrichment.live import EnrichmentSourceConfig, HttpJsonResponse
from ullebets_v2.lineups import BackgroundTick, LineupSource, capture_lineups, lineup_state, read_lineup_coverage, referee_state

START = datetime(2026, 12, 26, 15, tzinfo=UTC)
KEY = "sofascore:1"


def at(minutes):
    return START - timedelta(minutes=minutes)


def payload(confirmed, starters=11):
    team = {"players": [{"substitute": False}] * starters + [{"substitute": True}] * 9}
    return {"confirmed": confirmed, "home": team, "away": team}


def matches(row, query):
    for name, want in query.items():
        value = row.get(name)
        if not isinstance(want, dict):
            if value != want:
                return False
        elif ("$in" in want and value not in want["$in"] or "$gte" in want and not value >= want["$gte"]
              or "$lte" in want and not value <= want["$lte"]):
            return False
    return True


class Collection:
    def __init__(self, rows=()):
        self.rows = list(rows)

    def find(self, query, *_, **__):
        return [deepcopy(row) for row in self.rows if matches(row, query)]

    def update_one(self, query, update, upsert):
        row = next((row for row in self.rows if matches(row, query)), None)
        new = row is None
        if new:
            row = {**query, **update.get("$setOnInsert", {})}
            self.rows.append(row)
        row.update(update.get("$set", {}))
        for name, value in update.get("$inc", {}).items():
            row[name] = row.get(name, 0) + value
        return new

    def bulk_write(self, operations, ordered):
        return SimpleNamespace(upserted_count=sum(
            self.update_one(op._filter, op._doc, True) for op in operations))


def database(**fixture):
    row = {"match_key": KEY, "start_time": START, "status_type": "notstarted", "league_key": "pl", **fixture}
    return {"fixtures_canonical": Collection([row]), "raw_lineups": Collection(), "lineup_prices": Collection(),
            "raw_match_details": Collection(), "raw_odds_kambi": Collection()}


class Source:
    def __init__(self, *answers):
        self.answers, self.calls = list(answers), 0
        self.details, self.detail_calls = ["missing", "named"], 0

    def fetch(self, match_id):
        assert match_id == "1"
        self.calls += 1
        state = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        return state, payload(state == "confirmed") if state in ("confirmed", "predicted") else None, "test"


    def fetch_details(self, match_id):
        self.detail_calls += 1
        state = self.details.pop(0) if len(self.details) > 1 else self.details[0]
        return state, {"id": 1, "referee": {"name": "R", "games": 5}} if state == "named" else None, "test"


@pytest.fixture
def odds(monkeypatch):
    box = SimpleNamespace(price=1.8, offers=True, targets=[])

    def ingest(*, targets, fetched_at, **_):
        box.targets.append([(row["match_key"], row["checkpoint_key"]) for row in targets])
        offers = [{"match_key": row["match_key"], "offer_key": f"{row['match_key']}|cornerKicks", "over_odds": box.price,
                   "under_odds": 2.0, "stat_key": "cornerKicks", "payload_kind": "event_odds",
                   "updated_at": fetched_at} for row in targets] if box.offers else []
        return {"documents": {"market_offer_docs": offers, "raw_docs": [
            {"raw_key": "list", "payload_kind": "list_view"},
            {"raw_key": f"event|{fetched_at}", "payload_kind": "event_odds"}]}}

    monkeypatch.setattr(lineups, "run_unibet_odds_ingest", ingest)
    return box


def run(db, source, minutes, attempts):
    return capture_lineups(db, source=source, support_docs={}, source_workflow="t", attempts=attempts,
                           now=at(minutes), clock=lambda: at(minutes))


def test_only_an_explicit_confirmation_with_eleven_starters_counts():
    assert lineup_state(payload(True)) == "confirmed"
    assert lineup_state(payload(False)) == "predicted"
    assert lineup_state({**payload(True), "confirmed": None}) == "predicted"
    assert lineup_state(payload(True, starters=10)) == "predicted"
    assert [lineup_state(value) for value in (None, {"error": {}}, {"home": None, "away": {}})] == ["missing"] * 3


def test_price_before_then_lineup_then_a_new_price_right_after(odds):
    db, attempts, source = database(), {}, Source("predicted", "predicted", "confirmed")
    assert run(db, source, 81, attempts)["checked"] == 0
    run(db, source, 78, attempts)
    run(db, source, 76, attempts)  # Too soon to ask the source again.
    assert source.calls == 1
    run(db, source, 73, attempts)
    odds.price = 1.6
    assert run(db, source, 60, attempts) == {"checked": 1, "confirmed": 1, "before_prices": 0, "after_prices": 1,
                                             "referees": 0}
    odds.price = 1.1
    run(db, source, 50, attempts)
    run(db, source, 50, {})  # A restarted runner continues from the database.
    assert source.calls == 3
    assert odds.targets == [[(KEY, "LINEUP_BEFORE")], [(KEY, "LINEUP_AFTER")]]
    assert [(row["snapshot_label"], row["over_odds"], row["minutes_to_kickoff"])
            for row in db["lineup_prices"].rows] == [("LINEUP_BEFORE", 1.8, 78), ("LINEUP_AFTER", 1.6, 60)]
    assert [(row["state"], row["poll_count"]) for row in db["raw_lineups"].rows] == [("predicted", 2), ("confirmed", 1)]
    assert {row["payload_kind"] for row in db["raw_odds_kambi"].rows} == {"event_odds"}
    report = read_lineup_coverage(db, now=at(-5))
    assert report["leagues"] == {}  # First poll came less than a full window before kickoff.


def test_missing_price_is_retried_and_nothing_happens_after_kickoff(odds):
    db, attempts, source = database(), {}, Source("confirmed")
    odds.offers = False
    run(db, source, 40, attempts)
    odds.offers = True
    assert run(db, source, 39, attempts)["after_prices"] == 0
    assert run(db, source, 36, attempts)["after_prices"] == 1
    assert run(database(), Source("confirmed"), 0, {})["checked"] == 0
    assert run(database(status_type="postponed"), Source("confirmed"), 40, {})["checked"] == 0


def test_answer_received_after_kickoff_is_not_stored(odds):
    db = database()
    capture_lineups(db, source=Source("confirmed"), support_docs={}, source_workflow="t", attempts={},
                    now=at(1), clock=lambda: START)
    assert db["raw_lineups"].rows == []


def test_referee_is_retried_slowly_and_saved_once(odds):
    db, attempts, source = database(), {}, Source("predicted")
    for minutes in (78, 70, 58, 38):
        run(db, source, minutes, attempts)
    run(db, source, 30, {})  # A restarted runner sees it in the database.
    assert source.detail_calls == 2
    [row] = db["raw_match_details"].rows
    assert (row["match_key"], row["referee"]["name"], row["fetched_at"]) == (KEY, "R", at(58))


def test_referee_answer_after_kickoff_is_not_stored(odds):
    db, source = database(), Source("predicted")
    source.details = ["named"]
    capture_lineups(db, source=source, support_docs={}, source_workflow="t", attempts={},
                    now=at(1), clock=lambda: START)
    assert db["raw_match_details"].rows == []


def test_referee_needs_a_name_and_falls_back_to_second_provider():
    assert referee_state({"event": {"referee": {"name": "R"}}}) == referee_state({"referee": {"name": "R"}}) == "named"
    assert [referee_state(value) for value in (None, {}, {"event": None}, {"referee": {"id": 1}})] == ["missing"] * 4
    source, calls, _ = source_with(lambda host, key: (
        200, {}, {"event": {"referee": {"name": "R"}} if host == "sofascore" else {}}))
    assert source.fetch_details("1")[::2] == ("named", "sofascore")
    assert len(calls) == 2


def source_with(answer):
    calls = []

    def transport(url, headers, timeout):
        calls.append((headers["x-rapidapi-host"].split(".")[0], headers["x-rapidapi-key"]))
        return HttpJsonResponse(*answer(*calls[-1]))

    clock = SimpleNamespace(now=START)
    return LineupSource(EnrichmentSourceConfig.from_env({"RAPIDAPI_KEYS": "a,b"}), transport=transport,
                        clock=lambda: clock.now), calls, clock


def test_source_skips_blocked_keys_and_reuses_the_working_one():
    source, calls, clock = source_with(lambda host, key: (429, {}, None) if key == "a" else (200, {}, payload(True)))
    assert source.fetch("1")[::2] == ("confirmed", "sport-api-real-time")
    source.fetch("1")
    assert [key for _, key in calls] == ["a", "b", "b"]
    source.working.clear()
    clock.now += timedelta(hours=2)
    source.fetch("1")
    assert [key for _, key in calls][3:] == ["a", "b"]


def test_source_uses_second_provider_and_separates_missing_from_error():
    source, calls, _ = source_with(lambda host, key: (
        (404, {}, None) if host == "sport-api-real-time" else (200, {}, {"data": payload(False)})))
    assert source.fetch("1")[::2] == ("predicted", "sofascore")
    assert len(calls) == 2
    assert source_with(lambda host, key: (404, {}, None))[0].fetch("1")[0] == "missing"
    assert source_with(lambda host, key: (500, {}, None))[0].fetch("1")[0] == "error"
    assert source_with(lambda host, key: (403, {}, None))[0].fetch("1")[0] == "error"


def test_background_tick_never_blocks_or_raises():
    gate, seen = Event(), []

    def task(now):
        seen.append(now)
        if now == 1:
            gate.wait(5)
            return {"checked": 2}
        raise RuntimeError("secret detail")

    with ThreadPoolExecutor(1) as executor:
        tick = BackgroundTick(executor, task)
        tick(1)
        tick(2)
        assert seen in ([], [1])
        gate.set()
        tick.running.result()
        tick(3)
        totals = tick.finish()
    assert seen == [1, 3]
    assert totals == {"runs": 1, "errors": 1, "checked": 2, "last_error": "RuntimeError"}


def test_coverage_counts_matches_never_polled_and_measures_movement():
    db = database()
    db["fixtures_canonical"].rows += [
        {"match_key": "sofascore:2", "start_time": START, "status_type": "finished", "league_key": "pl"},
        {"match_key": "sofascore:3", "start_time": START, "status_type": "postponed", "league_key": "pl"}]
    old = START - timedelta(days=1)
    db["raw_lineups"].rows = [
        {"match_key": "sofascore:0", "state": "missing", "first_seen_at": old, "last_seen_at": old},
        {"match_key": KEY, "state": "predicted", "first_seen_at": at(78), "last_seen_at": at(65)},
        {"match_key": KEY, "state": "confirmed", "first_seen_at": at(60), "last_seen_at": at(60)}]
    db["raw_match_details"].rows = [{"match_key": KEY}]
    price = {"match_key": KEY, "stat_key": "cornerKicks", "offer_key": "o", "under_odds": 2.0}
    db["lineup_prices"].rows = [{**price, "snapshot_label": "LINEUP_BEFORE", "snapshot_time": at(78), "over_odds": 2.0},
                                {**price, "snapshot_label": "LINEUP_AFTER", "snapshot_time": at(60), "over_odds": 1.6}]
    report = read_lineup_coverage(db, now=START + timedelta(hours=1))
    assert report["leagues"] == {"pl": {"matches": 2, "confirmed": 1, "complete": 1, "referee": 1,
                                        "median_minutes_before": 60.0, "complete_share": 0.5}}
    assert report["price_movement"] == {
        "cornerKicks": {"pairs": 1, "moved_share": 1.0, "mean_probability_change": 0.0556}}
    # Without proof that the lineup was still open, the pair says nothing about movement.
    db["raw_lineups"].rows.pop(1)
    assert read_lineup_coverage(db, now=START + timedelta(hours=1))["price_movement"] == {}
    assert read_lineup_coverage({**db, "raw_lineups": Collection()})["since"] is None
