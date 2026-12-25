"""Fill in the goals, cards, substitutions and shot maps of finished matches that lack them.

The daily import only looks at recent days, so a longer stop leaves a hole that never closes by itself.
Raw rows are only added, never replaced, and an answer that contradicts the saved result is not used.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Callable

from ullebets_v2.enrichment.live import (
    EnrichmentSourceConfig, HttpJsonResponse, Transport, _build_raw_source_meta, fetch_match_incidents, fetch_match_shotmap,
)
from ullebets_v2.enrichment.replay import _build_raw_artifact_doc
from ullebets_v2.settlement.common import result_is_finished
from ullebets_v2.storage.bulk import upsert_rows

SETTLED_AFTER = timedelta(hours=12)
MAX_FAILURES = 3
SHOTS_APART = 2  # the map and the team statistic may differ by a blocked or corrected shot
KINDS = {"incidents": ("raw_incidents", fetch_match_incidents), "shotmap": ("raw_shotmaps", fetch_match_shotmap)}


def sparing(transport: Transport, reserve: int) -> Transport:
    """Leave `reserve` requests on every key, and never ask again for what one key was already told is not there."""
    left: dict[tuple[str, str], int] = {}
    answered: dict[str, HttpJsonResponse] = {}

    def fetch(url: str, headers: dict[str, str], timeout_seconds: int) -> HttpJsonResponse:
        if url in answered:
            return answered[url]
        key = headers.get("x-rapidapi-host", ""), headers.get("x-rapidapi-key", "")
        if not key[1] or left.get(key, reserve + 1) <= reserve:  # the public site refuses programs
            return HttpJsonResponse(status=429, headers={}, data=None)
        response = transport(url, headers, timeout_seconds)
        value = {name.lower(): value for name, value in response.headers.items()}.get("x-ratelimit-requests-remaining")
        # An answer that does not say what is left cannot be rationed, so that key is not used again.
        left[key] = int(value) if str(value).isdigit() else 0
        if response.status in {200, 204, 404}:
            answered[url] = response
        return response

    return fetch


def agrees(kind: str, payload: Any, match: dict[str, Any], shots: dict[str, float]) -> bool:
    rows = [row for row in payload if isinstance(row, dict)] if isinstance(payload, list) else []
    if kind == "incidents":
        goals = [row for row in rows if row.get("incidentType") == "goal"]
        return bool(rows) and all(sum(row.get("isHome") is home for row in goals) == match[f"{side}_score"]
                                  for side, home in (("home", True), ("away", False)))
    return bool(rows) and all(side in shots and abs(sum(row.get("isHome") is home for row in rows) - shots[side]) <= SHOTS_APART
                              for side, home in (("home", True), ("away", False)))


def missing_events(database: Any, now: datetime, limit: int) -> list[tuple[dict[str, Any], list[str]]]:
    """Finished matches with the kinds they lack, newest first."""
    stored = {kind: set(database[name].distinct("match_key")) for kind, (name, _) in KINDS.items()}
    out = []
    for row in database["match_results_canonical"].find({}, {"_id": 0}):
        start = row.get("start_time")
        if not start or not str(row.get("match_key", "")).startswith("sofascore:") or not result_is_finished(row):
            continue
        start = start if start.tzinfo else start.replace(tzinfo=UTC)
        lacking = [kind for kind in KINDS if row["match_key"] not in stored[kind]]
        if lacking and start <= now - SETTLED_AFTER:
            out.append(({**row, "start_time": start}, lacking))
    return sorted(out, key=lambda item: item[0]["start_time"], reverse=True)[:limit]


def fill_events(database: Any, *, source: EnrichmentSourceConfig, transport: Transport, now: datetime, limit: int,
                write: bool, pause: Callable[[], None] = lambda: None) -> dict[str, Any]:
    matches = missing_events(database, now, limit)
    shots: dict[str, dict[str, float]] = {}
    for row in database["match_stats_canonical"].find(
            {"match_key": {"$in": [match["match_key"] for match, _ in matches]}, "stat_key": "totalShots", "period": "ALL",
             "scope": {"$in": ["home", "away"]}}, {"_id": 0, "match_key": 1, "scope": 1, "actual_value": 1}):
        if row["actual_value"] is not None:
            shots.setdefault(row["match_key"], {})[row["scope"]] = float(row["actual_value"])
    summary: dict[str, Any] = {"matches": len(matches), "asked": 0, "stopped": False,
                               **{kind: {"usable": 0, "stored": 0, "rejected": [], "absent": []} for kind in KINDS}}
    failed = 0
    for match, lacking in matches:
        key = match["match_key"]
        for kind in lacking:
            collection, fetch = KINDS[kind]
            statuses: list[int] = []

            def noting(url: str, headers: dict[str, str], timeout_seconds: int) -> HttpJsonResponse:
                response = transport(url, headers, timeout_seconds)
                statuses.append(response.status)
                return response

            result = fetch(match_id=key.split(":", 1)[1], source_config=source, transport=noting)
            summary["asked"] += 1
            if not result.success or not result.data:
                if any(status in {200, 204, 404} for status in statuses):
                    failed = 0
                    summary[kind]["absent"].append(key)
                    continue
                failed += 1
                if failed >= MAX_FAILURES:  # out of quota, or the source is down
                    summary["stopped"] = True
                    return summary
                continue
            failed = 0
            if not agrees(kind, result.data, match, shots.get(key, {})):
                summary[kind]["rejected"].append(key)
                continue
            summary[kind]["usable"] += 1
            if write:
                day = str(match.get("source_date") or match["start_time"].date())
                meta = _build_raw_source_meta(artifact_type=kind, match_key=key, payload=result.data, fetch_result=result, fetched_at=now)
                document = _build_raw_artifact_doc(
                    match={"_rawSources": {kind: meta}}, source_file=f"history:{day}:{key.split(':', 1)[1]}", source_role=None,
                    match_key=key, source_match_id=key.split(":", 1)[1], source_date=day, fetched_at=now,
                    artifact_field=kind, artifact_type=kind, payload=result.data)
                summary[kind]["stored"] += upsert_rows(database[collection], [document], key_fields=("raw_key",), insert_only=True)
        pause()
    return summary
