"""Collect lineups and referee before kickoff, with one price before and one right after the lineup.

Prices live in their own collection. Existing models, closing lines and frozen
policies read market_snapshots and must not change because lineups are collected.
"""
from __future__ import annotations

from collections import defaultdict
from concurrent.futures import Executor, Future
from datetime import UTC, datetime, timedelta
from statistics import median
from typing import Any, Callable

from ullebets_v2.checkpoints.service import build_market_snapshot_docs
from ullebets_v2.enrichment.live import EnrichmentSourceConfig, default_transport, extract_host, join_url
from ullebets_v2.odds.service import load_fixture_targets_from_database, run_unibet_odds_ingest
from ullebets_v2.storage.bulk import upsert_rows
from ullebets_v2.storage.collections import (
    FIXTURES_CANONICAL, LINEUP_PRICES, RAW_LINEUPS, RAW_MATCH_DETAILS, RAW_ODDS_KAMBI,
)
from ullebets_v2.support.schemas import stable_json_hash

# Start a little before the 75 minutes when the earliest leagues publish.
WINDOW = timedelta(minutes=80)
POLL_EVERY = timedelta(minutes=5)
PRICE_RETRY = timedelta(minutes=3)
REFEREE_RETRY = timedelta(minutes=20)
KEY_PAUSE = timedelta(hours=1)
BEFORE, AFTER = "LINEUP_BEFORE", "LINEUP_AFTER"
STATS = ("cornerKicks", "shotsOnGoal", "totalShots")
NOT_PLAYED = {"postponed", "cancelled", "canceled", "abandoned"}


def utc_now() -> datetime:
    return datetime.now(UTC)


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def lineup_state(payload: Any) -> str:
    """Only an explicit confirmation with eleven starters per team counts."""
    if not isinstance(payload, dict):
        return "missing"
    teams = [(payload.get(side) or {}).get("players") or [] for side in ("home", "away")]
    if not all(teams):
        return "missing"
    eleven = all(sum(not player.get("substitute") for player in team) == 11 for team in teams)
    return "confirmed" if payload.get("confirmed") is True and eleven else "predicted"


def referee_state(payload: Any) -> str:
    """The match detail counts as missing until it names a referee."""
    event = payload.get("event", payload) if isinstance(payload, dict) else None
    referee = event.get("referee") if isinstance(event, dict) else None
    return "named" if isinstance(referee, dict) and referee.get("name") else "missing"


def venue_state(payload: Any) -> str:
    """The match detail counts as missing until it says where the match is played. The day before, many have a venue but no referee."""
    event = payload.get("event", payload) if isinstance(payload, dict) else None
    venues = [event.get("venue"), (event.get("homeTeam") or {}).get("venue")] if isinstance(event, dict) else []
    return "placed" if any(((v or {}).get("venueCoordinates") or {}).get("latitude") is not None for v in venues) else "missing"


class LineupSource:
    """Two providers that both state whether a lineup is confirmed and name the referee."""

    def __init__(self, config: EnrichmentSourceConfig, *, transport: Any = default_transport,
                 clock: Callable[[], datetime] = utc_now) -> None:
        self.keys, self.transport, self.clock = config.rapidapi_keys, transport, clock
        # Statistics import uses the second provider first, so spare its quota.
        fast, second = config.rapidapi_sport_api_real_time_base_url, config.rapidapi_sofascore_base_url
        self.lineup_urls = (("sport-api-real-time", join_url(fast, "/matches/lineups")),
                            ("sofascore", join_url(second, "/matches/get-lineups")))
        self.detail_urls = (("sport-api-real-time", join_url(fast, "/matches/details")),
                            ("sofascore", join_url(second, "/matches/detail")))
        self.paused: dict[tuple[str, int], datetime] = {}
        self.working: dict[str, int] = {}

    def fetch(self, match_id: str) -> tuple[str, Any, str | None]:
        return self._ask(self.lineup_urls, match_id, lineup_state)

    def fetch_details(self, match_id: str) -> tuple[str, Any, str | None]:
        return self._ask(self.detail_urls, match_id, referee_state)

    def fetch_venue(self, match_id: str) -> tuple[str, Any, str | None]:
        """The match detail as soon as it has a venue, with or without a referee."""
        return self._ask(self.detail_urls, match_id, venue_state)

    def _ask(self, urls, match_id: str, classify: Callable[[Any], str]) -> tuple[str, Any, str | None]:
        answered = None
        for name, url in urls:
            first = self.working.get(name, 0)
            for slot in sorted(range(len(self.keys)), key=lambda item: item != first):
                if self.paused.get((name, slot), datetime.min.replace(tzinfo=UTC)) > self.clock():
                    continue
                response = self.transport(f"{url}?matchId={match_id}", {
                    "accept": "application/json", "user-agent": "ullebets-v2-enrichment/1.0",
                    "x-rapidapi-key": self.keys[slot], "x-rapidapi-host": extract_host(url)}, 15)
                if response.status in (401, 403, 429):
                    self.paused[name, slot] = self.clock() + KEY_PAUSE
                    continue
                self.working[name] = slot
                if response.status not in (200, 404):
                    break
                payload = response.data
                if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
                    payload = payload["data"]
                state = classify(payload)
                if state != "missing":
                    return state, payload, name
                answered = name
                break
        return ("missing" if answered else "error"), None, answered


def _capture_prices(database, *, targets, label, support_docs, source_workflow, now, transport) -> set[str]:
    due = [{**row, "checkpoint_key": label, "checkpoint_snapshot_type": "lineup"} for row in targets]
    documents = run_unibet_odds_ingest(
        targets=due, support_docs=support_docs, source_workflow=source_workflow, dry_run=True,
        transport=transport, fetched_at=now, return_documents=True)["documents"]
    rows = [row for row in build_market_snapshot_docs(
        due_targets=due, market_offer_docs=documents["market_offer_docs"],
        snapshot_time=now, source_workflow=source_workflow) if not row["invalid_for_model"]]
    raw = [row for row in documents["raw_docs"] if row["payload_kind"] == "event_odds"]
    if raw:
        upsert_rows(database[RAW_ODDS_KAMBI], raw, key_fields=("raw_key",), insert_only=True)
    if rows:
        # The first complete price per phase is the observation. Never replace it.
        upsert_rows(database[LINEUP_PRICES], rows, key_fields=("snapshot_key",), insert_only=True)
    return {row["match_key"] for row in rows}


def capture_lineups(database: Any, *, source: LineupSource, support_docs: dict[str, Any], source_workflow: str,
                    attempts: dict[tuple[str, str], datetime], now: datetime | None = None,
                    clock: Callable[[], datetime] = utc_now, transport: Any | None = None) -> dict[str, int]:
    """One pass. The database holds progress; attempts only spaces out requests."""
    now = now or clock()
    summary = {"checked": 0, "confirmed": 0, "before_prices": 0, "after_prices": 0, "referees": 0}
    targets = {row["match_key"]: row for row in load_fixture_targets_from_database(
        database=database, max_days_ahead=1, reference_time=now, forward_only=True)
        if now < _utc(row["start_time"]) <= now + WINDOW and row["match_key"].startswith("sofascore:")}
    if not targets:
        return summary
    query = {"match_key": {"$in": list(targets)}}
    confirmed = {row["match_key"] for row in database[RAW_LINEUPS].find(
        {**query, "state": "confirmed"}, {"_id": 0, "match_key": 1})}
    priced = {(row["match_key"], row["snapshot_label"]) for row in database[LINEUP_PRICES].find(
        query, {"_id": 0, "match_key": 1, "snapshot_label": 1})}

    def claim(match_key: str, kind: str, spacing: timedelta) -> bool:
        last = attempts.get((match_key, kind))
        if last is not None and now - last < spacing:
            return False
        attempts[match_key, kind] = now
        return True

    def prices(keys: list[str], label: str) -> int:
        due = [targets[key] for key in keys if (key, label) not in priced and claim(key, label, PRICE_RETRY)]
        return len(_capture_prices(database, targets=due, label=label, support_docs=support_docs,
                                   source_workflow=source_workflow, now=now, transport=transport)) if due else 0

    summary["before_prices"] = prices([key for key in targets if key not in confirmed], BEFORE)
    for key, target in targets.items():
        if key in confirmed or not claim(key, "lineup", POLL_EVERY):
            continue
        state, payload, provider = source.fetch(key.split(":", 1)[1])
        seen_at, start = clock(), _utc(target["start_time"])
        if seen_at >= start:
            continue
        payload_hash = stable_json_hash(payload)
        database[RAW_LINEUPS].update_one(
            {"lineup_key": f"{key}|{state}|{payload_hash}"},
            {"$setOnInsert": {"match_key": key, "state": state, "payload": payload, "payload_hash": payload_hash,
                              "source_provider": provider, "source_workflow": source_workflow,
                              "league_key": target.get("league_key"), "first_seen_at": seen_at},
             "$set": {"last_seen_at": seen_at, "match_start_time": start}, "$inc": {"poll_count": 1}},
            upsert=True)
        summary["checked"] += 1
        if state == "confirmed":
            confirmed.add(key)
            summary["confirmed"] += 1
    summary["after_prices"] = prices([key for key in targets if key in confirmed], AFTER)
    # Last, so that the referee never delays a price. The raw detail also keeps
    # the referee's career counts as they stood before this match.
    named = {row["match_key"] for row in database[RAW_MATCH_DETAILS].find(query, {"_id": 0, "match_key": 1})}
    for key, target in targets.items():
        if key in named or not claim(key, "referee", REFEREE_RETRY):
            continue
        state, payload, provider = source.fetch_details(key.split(":", 1)[1])
        seen_at, start = clock(), _utc(target["start_time"])
        if state != "named" or seen_at >= start:
            continue
        payload_hash = stable_json_hash(payload)
        summary["referees"] += upsert_rows(database[RAW_MATCH_DETAILS], [{
            "detail_key": f"{key}|{payload_hash}", "match_key": key, "payload": payload,
            "payload_hash": payload_hash, "referee": payload.get("event", payload)["referee"],
            "source_provider": provider, "source_workflow": source_workflow,
            "league_key": target.get("league_key"), "match_start_time": start, "fetched_at": seen_at,
        }], key_fields=("detail_key",), insert_only=True)
    return summary


class BackgroundTick:
    """Run a task beside the closing watch. It can neither block nor fail the watch."""

    def __init__(self, executor: Executor, task: Callable[[datetime], dict[str, int]]) -> None:
        self.executor, self.task = executor, task
        self.running: Future | None = None
        self.totals: dict[str, Any] = {"runs": 0, "errors": 0}

    def _collect(self) -> None:
        try:
            for name, value in self.running.result().items():
                self.totals[name] = self.totals.get(name, 0) + value
            self.totals["runs"] += 1
        except Exception as exc:
            self.totals["errors"] += 1
            # The type is enough. Messages can carry connection details.
            self.totals["last_error"] = type(exc).__name__
        self.running = None

    def __call__(self, now: datetime) -> None:
        if self.running is not None:
            if not self.running.done():
                return
            self._collect()
        self.running = self.executor.submit(self.task, now)

    def finish(self) -> dict[str, Any]:
        if self.running is not None:
            self._collect()
        return self.totals


def _probability(row: dict[str, Any]) -> float | None:
    over, under = row.get("over_odds"), row.get("under_odds")
    return (1 / over) / (1 / over + 1 / under) if over and under and over > 1 and under > 1 else None


def read_lineup_coverage(database: Any, *, now: datetime | None = None) -> dict[str, Any]:
    """Read-only. How often and how early lineups arrive, and whether prices then move."""
    now = now or utc_now()
    lineups, prices = defaultdict(list), defaultdict(list)
    for row in database[RAW_LINEUPS].find({}, {"_id": 0, "payload": 0}):
        lineups[row["match_key"]].append(row)
    if not lineups:
        return {"since": None, "leagues": {}, "price_movement": {}}
    since = min(_utc(row["first_seen_at"]) for rows in lineups.values() for row in rows)
    # Every fixture whose whole window came after the first poll counts, also those never polled.
    fixtures = [row for row in database[FIXTURES_CANONICAL].find(
        {"start_time": {"$gte": since + WINDOW, "$lte": now}},
        {"_id": 0, "match_key": 1, "league_key": 1, "start_time": 1, "status_type": 1})
        if row.get("status_type") not in NOT_PLAYED]
    keys = [row["match_key"] for row in fixtures]
    if keys:
        for row in database[LINEUP_PRICES].find({"match_key": {"$in": keys}}, {"_id": 0}):
            if row.get("stat_key") in STATS:
                prices[row["match_key"]].append(row)
    referees = {row["match_key"] for row in database[RAW_MATCH_DETAILS].find(
        {"match_key": {"$in": keys}}, {"_id": 0, "match_key": 1})} if keys else set()
    leagues: dict[str, dict[str, Any]] = {}
    moves: dict[str, list[float]] = defaultdict(list)
    for fixture in fixtures:
        key, start = fixture["match_key"], _utc(fixture["start_time"])
        league = leagues.setdefault(str(fixture.get("league_key")), {"matches": 0, "confirmed": 0, "complete": 0,
                                                                     "referee": 0, "minutes": []})
        league["matches"] += 1
        league["referee"] += key in referees
        seen = [_utc(row["first_seen_at"]) for row in lineups[key] if row["state"] == "confirmed"]
        if not seen or min(seen) >= start:
            continue
        arrived = min(seen)
        league["confirmed"] += 1
        league["minutes"].append((start - arrived).total_seconds() / 60)
        after = {row["offer_key"]: row for row in prices[key]
                 if row["snapshot_label"] == AFTER and arrived <= _utc(row["snapshot_time"]) < start}
        league["complete"] += bool(after)
        # Movement needs proof that the lineup was still unconfirmed after the first price.
        waiting = [_utc(row["last_seen_at"]) for row in lineups[key] if row["state"] in ("predicted", "missing")]
        for row in prices[key]:
            if row["snapshot_label"] != BEFORE or not waiting or _utc(row["snapshot_time"]) > max(waiting):
                continue
            old, new = _probability(row), _probability(after.get(row["offer_key"], {}))
            if old is not None and new is not None:
                moves[row["stat_key"]].append(abs(new - old))
    for league in leagues.values():
        minutes = league.pop("minutes")
        league["median_minutes_before"] = round(median(minutes), 1) if minutes else None
        league["complete_share"] = round(league["complete"] / league["matches"], 3)
    return {"since": since.isoformat(), "leagues": leagues, "price_movement": {
        stat: {"pairs": len(rows), "moved_share": round(sum(value > 1e-9 for value in rows) / len(rows), 3),
               "mean_probability_change": round(sum(rows) / len(rows), 4)} for stat, rows in moves.items()}}
