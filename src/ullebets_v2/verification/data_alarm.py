"""Read-only alarm for stopped jobs, matches with incomplete price or result data, and paper bets that are not graded as they should."""
from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from ullebets_v2.odds.other_books import BET365_LEAGUES
from ullebets_v2.settlement.common import result_is_finished
from ullebets_v2.verification.bet_alarm import read_bet_alarm

STATS = ("cornerKicks", "shotsOnGoal", "totalShots")
# Hours without a successful run. Normal maxima 20-24 Dec 2026: 8.2, 1.5, 2.1, 19.0.
MAX_AGE_HOURS = {
    "ingest_fixtures_window": 14,
    "capture_odds_checkpoints": 4,
    "ingest_match_enrichment": 6,
    "build_teamprofiles": 40,
    "train_count_model": 40,
    "train_average_model": 40,
    "place_count_bets": 4,
    "collect_other_books": 6,
    "backup_database": 240,  # once a week on the owner's computer, which can be turned off for some days
}
# The closing watch should live from four hours before a match. It is a fault when a match is this near and the watch has been silent
# this long. Read back over 21-29 Dec 2026 that happened once, when the watch really had not started.
WATCH_AHEAD = (timedelta(minutes=35), timedelta(hours=3))
WATCH_SILENT_HOURS = 0.75
# Minutes before kickoff that count as the last price, with half a minute rounding.
LAST_PRICE = (4.5, 30.5)
# A finished match gets this long for statistics to arrive.
RESULT_GRACE = timedelta(hours=8)
WINDOW = timedelta(hours=36)
# The odds a day before kickoff are read by then, so a match without any can still be saved.
AHEAD = timedelta(hours=18)
# Every match in bet365's leagues is read from this day on, so one without any reading is a fault.
BET365_FROM = datetime(2026, 12, 29, tzinfo=UTC)
NOT_PLAYED = {"postponed", "cancelled", "canceled", "abandoned"}


def _utc(value):
    if not isinstance(value, datetime):
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _jobs(database, now):
    rows = {}
    for name, limit in MAX_AGE_HOURS.items():
        run = database["job_runs"].find_one({"job_name": name, "status": "succeeded"},
                                            {"_id": 0, "started_at": 1}, sort=[("started_at", -1)])
        at = _utc((run or {}).get("started_at"))
        age = None if at is None else (now - at).total_seconds() / 3600
        rows[name] = {"last_success": at.isoformat() if at else None,
                      "age_hours": None if age is None else round(age, 1),
                      "max_hours": limit, "ok": age is not None and age <= limit}
    return rows


def _watch(database, now):
    """The closing watch is only needed when a match is near, so it has a rule of its own."""
    at = _utc((database["closing_watch_sessions"].find_one({"session_key": "closing-watch:global"}) or {}).get("last_heartbeat_at"))
    age = None if at is None else (now - at).total_seconds() / 3600
    near = any(row.get("status_type") not in NOT_PLAYED for row in database["fixtures_canonical"].find(
        {"start_time": {"$gte": now + WATCH_AHEAD[0], "$lte": now + WATCH_AHEAD[1]}}, {"_id": 0, "status_type": 1}))
    return {"last_success": at.isoformat() if at else None, "age_hours": None if age is None else round(age, 1),
            "max_hours": WATCH_SILENT_HOURS, "ok": not near or (age is not None and age <= WATCH_SILENT_HOURS)}


def _matches(database, now):
    fixtures = [row for row in database["fixtures_canonical"].find(
        {"start_time": {"$gte": now - WINDOW, "$lte": now + AHEAD}},
        {"_id": 0, "match_key": 1, "start_time": 1, "status_type": 1, "home_team_name": 1, "away_team_name": 1, "league_key": 1},
    ) if row.get("status_type") not in NOT_PLAYED]
    keys = [row["match_key"] for row in fixtures]
    prices, results, stats = defaultdict(list), {}, defaultdict(set)
    at_bet365 = set()
    if keys:
        query = {"match_key": {"$in": keys}}
        for row in database["market_snapshots"].find(
            query, {"_id": 0, "match_key": 1, "stat_key": 1, "snapshot_time": 1, "invalid_for_model": 1},
        ):
            if row.get("stat_key") in STATS and not row.get("invalid_for_model"):
                prices[row["match_key"]].append(_utc(row["snapshot_time"]))
        at_bet365 = {row["match_key"] for row in database["other_book_prices"].find({**query, "book": "bet365"}, {"_id": 0, "match_key": 1})}
        for row in database["match_results_canonical"].find(query, {"_id": 0}):
            results[row["match_key"]] = row
        for row in database["match_stats_canonical"].find(
            {**query, "stat_key": {"$in": list(STATS)}},
            {"_id": 0, "match_key": 1, "stat_key": 1, "period": 1, "actual_value": 1},
        ):
            if row.get("period") == "ALL" and row.get("actual_value") is not None:
                stats[row["match_key"]].add(row["stat_key"])
    problems = []
    for row in sorted(fixtures, key=lambda item: item["start_time"]):
        key, start = row["match_key"], _utc(row["start_time"])
        before = [(start - at).total_seconds() / 60 for at in prices[key] if at and at < start]
        missing = []
        if not before:
            missing.append("odds")
        elif start <= now and not any(LAST_PRICE[0] <= minutes <= LAST_PRICE[1] for minutes in before):
            missing.append("last_price")
        if BET365_FROM <= start <= now and row.get("league_key") in BET365_LEAGUES and key not in at_bet365:
            missing.append("bet365")
        if now - start >= RESULT_GRACE:
            if not result_is_finished(results.get(key) or {}):
                missing.append("result")
            if stats[key] != set(STATS):
                missing.append("statistics")
        if missing:
            problems.append({"match_key": key, "start": start.isoformat(), "missing": missing,
                             "match": f"{row.get('home_team_name')} - {row.get('away_team_name')}"})
    return len(fixtures), problems


def read_data_alarm(database: Any, *, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    jobs = _jobs(database, now) | {"closing_watch": _watch(database, now)}
    checked, problems = _matches(database, now)
    stopped = [name for name, row in jobs.items() if not row["ok"]]
    bets = read_bet_alarm(database, now)
    # A match without a result is already reported, and its bets can only wait.
    known = {row["match_key"] for row in problems if {"result", "statistics"} & set(row["missing"])}
    bets["ungraded"] = [row for row in bets["ungraded"] if row["match_key"] not in known]
    wrong = stopped or problems or bets["ungraded"] or bets["last_odds"] or bets["failed_parts"]
    return {"status": "alarm" if wrong else "ok", "generatedAt": now.isoformat(),
            "stopped_jobs": stopped, "jobs": jobs, "matches_checked": checked, "problems": problems, "bets": bets}
