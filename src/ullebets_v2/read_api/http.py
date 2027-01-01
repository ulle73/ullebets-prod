from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from gzip import compress as gzip_compress
from hashlib import sha256
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import RLock, Thread
from time import monotonic
from typing import Any, Callable
from urllib.parse import parse_qs, unquote, urlparse

from ullebets_v2.read_api.service import (
    DEFAULT_PAGE_LIMIT,
    read_auto,
    read_dashboard,
    read_forecasts,
    read_match_detail,
    read_matchup_evaluation,
    read_matches,
    read_schedule,
    read_model,
    read_results,
    read_system_status,
)
from ullebets_v2.read_api.bet365_bets import read_bet365_bets
from ullebets_v2.read_api.book_comparison import read_book_comparison
from ullebets_v2.read_api.disagreement_bets import read_disagreement_bets, read_pinnacle_bets
from ullebets_v2.read_api.bet365_goals import read_adaptive_corners, read_asian_corners, read_corner_lines, read_fresh_corners, read_fresh_goals, read_goal_bets, read_corner_halves, read_team_corners, read_team_shots, read_team_targets
from ullebets_v2.read_api.daily_bets import read_daily
from ullebets_v2.read_api.standing_bets import read_standing_bets
from ullebets_v2.read_api.tipster_bets import read_tipster_bets
from ullebets_v2.read_api.count_bets import read_count_bets
from ullebets_v2.read_api.agreement_bets import read_agreement_bets
from ullebets_v2.read_api.style_bets import read_style_bets
from ullebets_v2.read_api.best_price_bets import read_best_price_bets
from ullebets_v2.read_api.conditions_bets import read_conditions_bets
from ullebets_v2.read_api.leaderboard import read_leaderboard
from ullebets_v2.read_api.lock_bets import read_lock_bets
from ullebets_v2.read_api.lineup_bets import read_lineup_bets
from ullebets_v2.read_api.drilldowns import read_league, read_team
from ullebets_v2.read_api.formula_performance import read_formula_performance
from ullebets_v2.read_api.habits import read_habits
from ullebets_v2.read_api.lineups import read_referees
from ullebets_v2.read_api.plus_lines import read_plus_lines
from ullebets_v2.read_api.prices import read_prices
from ullebets_v2.verification.data_alarm import read_data_alarm


def _json_bytes(payload: Any) -> bytes:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"), default=str).encode("utf-8")


def _semantic_etag_body(body: bytes) -> bytes:
    try:
        payload = json.loads(body)
    except (TypeError, ValueError):
        return body
    if not isinstance(payload, dict) or "generatedAt" not in payload:
        return body
    # Response-generation time should not invalidate otherwise identical read data.
    return _json_bytes({key: value for key, value in payload.items() if key != "generatedAt"})


def _first(query: dict[str, list[str]], key: str) -> str | None:
    values = query.get(key) or []
    value = values[0].strip() if values else ""
    return value or None


def _positive_int(query: dict[str, list[str]], key: str, default: int, *, minimum: int = 0) -> int:
    value = _first(query, key)
    if value is None:
        return default
    try:
        parsed = int(value)
    except ValueError:
        return default
    return max(minimum, parsed)


def _match_keys(query: dict[str, list[str]]) -> list[str]:
    values = list(query.get("key") or [])
    joined = _first(query, "keys")
    if joined:
        values.extend(joined.split(","))
    return list(dict.fromkeys(value.strip() for value in values if value.strip()))


@dataclass(frozen=True)
class _CachePolicy:
    max_age: int
    stale_while_revalidate: int


@dataclass(frozen=True)
class _CachedResponse:
    body: bytes
    etag: str
    expires_at: float
    stale_until: float
    cache_control: str


class _ResponseCache:
    def __init__(self, *, max_entries: int = 256) -> None:
        self._max_entries = max_entries
        self._entries: OrderedDict[str, _CachedResponse] = OrderedDict()
        self._refreshing: set[str] = set()
        self._lock = RLock()

    def get(self, key: str) -> tuple[_CachedResponse, str] | None:
        now = monotonic()
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            if entry.stale_until <= now:
                del self._entries[key]
                return None
            self._entries.move_to_end(key)
            return entry, "HIT" if entry.expires_at > now else "STALE"

    def put(self, key: str, body: bytes, *, policy: _CachePolicy) -> _CachedResponse:
        expires_at = monotonic() + policy.max_age
        entry = _CachedResponse(
            body=body,
            etag=f'W/"{sha256(_semantic_etag_body(body)).hexdigest()}"',
            expires_at=expires_at,
            stale_until=expires_at + policy.stale_while_revalidate,
            cache_control=(
                f"private, max-age={policy.max_age}, "
                f"stale-while-revalidate={policy.stale_while_revalidate}"
            ),
        )
        with self._lock:
            self._entries[key] = entry
            self._entries.move_to_end(key)
            while len(self._entries) > self._max_entries:
                self._entries.popitem(last=False)
        return entry

    def begin_refresh(self, key: str) -> bool:
        with self._lock:
            if key in self._refreshing:
                return False
            self._refreshing.add(key)
            return True

    def end_refresh(self, key: str) -> None:
        with self._lock:
            self._refreshing.discard(key)


def _cache_policy(path_with_query: str) -> _CachePolicy | None:
    parsed = urlparse(path_with_query)
    path = parsed.path.rstrip("/") or "/"
    # The page shows an answer past max_age at once and asks again a few seconds later (frontend/src/data/freshness.ts), so the
    # second number is how old the first glimpse may be: a day for what is built once a night, an hour at most for odds and bets.
    if path == "/api/v1/dashboard":
        return _CachePolicy(max_age=30, stale_while_revalidate=600)
    if path == "/api/v1/system":
        return _CachePolicy(max_age=10, stale_while_revalidate=30)
    if path.startswith(("/api/v1/teams/", "/api/v1/leagues/")) or path in {"/api/v1/habits", "/api/v1/model", "/api/v1/referees"}:
        return _CachePolicy(max_age=300, stale_while_revalidate=86400)
    if path in {"/api/v1/auto", "/api/v1/results", "/api/v1/formula-performance", "/api/v1/matchups/evaluation"}:
        return _CachePolicy(max_age=30, stale_while_revalidate=3600)
    if path.startswith(("/api/v1/matches/", "/api/v1/prices/", "/api/v1/forecasts/")):
        return _CachePolicy(max_age=30, stale_while_revalidate=3600)
    if path in {"/api/v1/schedule", "/api/v1/bets", "/api/v1/bets/bet365", "/api/v1/bets/compare", "/api/v1/bets/lineups", "/api/v1/bets/standing", "/api/v1/bets/best-price", "/api/v1/bets/conditions", "/api/v1/bets/locks", "/api/v1/bets/leaderboard", "/api/v1/bets/agreement", "/api/v1/bets/style", "/api/v1/bets/goals", "/api/v1/bets/asian-corners", "/api/v1/bets/corner-lines", "/api/v1/bets/adaptive", "/api/v1/bets/fresh-goals", "/api/v1/bets/fresh-corners", "/api/v1/bets/team-corners", "/api/v1/bets/corner-halves", "/api/v1/bets/team-shots", "/api/v1/bets/team-targets", "/api/v1/bets/daily", "/api/v1/bets/tipster-copy", "/api/v1/plus"}:
        return _CachePolicy(max_age=30, stale_while_revalidate=900)
    return None


def dispatch_get(database: Any, path: str, query: dict[str, list[str]]) -> tuple[HTTPStatus, Any]:
    normalized_path = path.rstrip("/") or "/"
    if normalized_path == "/api/v1/health":
        database.command("ping")
        return HTTPStatus.OK, {"status": "ok"}
    if normalized_path == "/api/v1/data-alarm":
        # 503 lets any external uptime monitor act on it without parsing the body.
        alarm = read_data_alarm(database)
        return (HTTPStatus.OK if alarm["status"] == "ok" else HTTPStatus.SERVICE_UNAVAILABLE), alarm
    if normalized_path == "/api/v1/dashboard":
        return HTTPStatus.OK, read_dashboard(database, source_date=_first(query, "date"))
    if normalized_path == "/api/v1/matchups/evaluation":
        date_from = _first(query, "dateFrom")
        date_to = _first(query, "dateTo")
        if date_from and date_to and date_to < date_from:
            return HTTPStatus.BAD_REQUEST, {"error": "invalid_date_range"}
        return HTTPStatus.OK, read_matchup_evaluation(
            database,
            date_from=date_from,
            date_to=date_to,
            league_key=_first(query, "league"),
            stat_key=_first(query, "stat"),
            period=_first(query, "period"),
            scope=_first(query, "scope"),
            ranking_method=_first(query, "method"),
            evidence_class=_first(query, "evidence"),
        )
    if normalized_path == "/api/v1/matches":
        return HTTPStatus.OK, read_matches(database, match_keys=_match_keys(query))
    if normalized_path == "/api/v1/schedule":
        return HTTPStatus.OK, read_schedule(database)
    if normalized_path == "/api/v1/referees":
        return HTTPStatus.OK, read_referees(database)
    if normalized_path == "/api/v1/habits":
        return HTTPStatus.OK, read_habits(database)
    if normalized_path == "/api/v1/bets":
        return HTTPStatus.OK, read_count_bets(
            database,
            stat=_first(query, "stat"),
            stage=_first(query, "stage"),
            match_key=_first(query, "match"),
            status=_first(query, "status"),
            model=_first(query, "model"),
            safe=_first(query, "safe") == "1",
            once=_first(query, "once") == "1",
            limit=_positive_int(query, "limit", DEFAULT_PAGE_LIMIT, minimum=1),
            stakes=_first(query, "stakes"),
        )
    if normalized_path == "/api/v1/bets/compare":
        return HTTPStatus.OK, read_book_comparison(database)
    if normalized_path == "/api/v1/bets/leaderboard":
        return HTTPStatus.OK, read_leaderboard(database, safe=_first(query, "safe") == "1", stat=_first(query, "stat"), book=_first(query, "book"), stakes=_first(query, "stakes"))
    if normalized_path in ("/api/v1/bets/disagreement", "/api/v1/bets/pinnacle"):
        read = read_pinnacle_bets if normalized_path.endswith("pinnacle") else read_disagreement_bets
        return HTTPStatus.OK, read(
            database,
            stat=_first(query, "stat"),
            status=_first(query, "status"),
            limit=_positive_int(query, "limit", DEFAULT_PAGE_LIMIT, minimum=1),
            stakes=_first(query, "stakes"),
        )
    if normalized_path == "/api/v1/bets/bet365":
        return HTTPStatus.OK, read_bet365_bets(
            database,
            stat=_first(query, "stat"),
            match_key=_first(query, "match"),
            status=_first(query, "status"),
            safe=_first(query, "safe") == "1",
            limit=_positive_int(query, "limit", DEFAULT_PAGE_LIMIT, minimum=1),
            stakes=_first(query, "stakes"),
        )
    if normalized_path == "/api/v1/bets/tipster-copy":
        return HTTPStatus.OK, read_tipster_bets(
            database,
            stat=_first(query, "stat"),
            test=_first(query, "test"),
            status=_first(query, "status"),
            limit=_positive_int(query, "limit", DEFAULT_PAGE_LIMIT, minimum=1),
            stakes=_first(query, "stakes"),
        )
    paper = {"/api/v1/bets/lineups": read_lineup_bets, "/api/v1/bets/best-price": read_best_price_bets, "/api/v1/bets/conditions": read_conditions_bets, "/api/v1/bets/locks": read_lock_bets,
             "/api/v1/bets/agreement": read_agreement_bets, "/api/v1/bets/standing": read_standing_bets, "/api/v1/bets/style": read_style_bets, "/api/v1/bets/goals": read_goal_bets,
             "/api/v1/bets/asian-corners": read_asian_corners, "/api/v1/bets/corner-lines": read_corner_lines, "/api/v1/bets/adaptive": read_adaptive_corners, "/api/v1/bets/fresh-goals": read_fresh_goals, "/api/v1/bets/fresh-corners": read_fresh_corners, "/api/v1/bets/team-corners": read_team_corners, "/api/v1/bets/corner-halves": read_corner_halves, "/api/v1/bets/team-shots": read_team_shots, "/api/v1/bets/team-targets": read_team_targets, "/api/v1/bets/daily": read_daily}
    if read := paper.get(normalized_path):
        return HTTPStatus.OK, read(
            database,
            stat=_first(query, "stat"),
            status=_first(query, "status"),
            limit=_positive_int(query, "limit", DEFAULT_PAGE_LIMIT, minimum=1),
            stakes=_first(query, "stakes"),
        )
    if normalized_path == "/api/v1/plus":
        return HTTPStatus.OK, read_plus_lines(
            database,
            stat=_first(query, "stat"),
            stage=_first(query, "stage"),
            odds=_first(query, "odds"),
            status=_first(query, "status"),
            limit=_positive_int(query, "limit", DEFAULT_PAGE_LIMIT, minimum=1),
        )
    if normalized_path == "/api/v1/auto":
        return HTTPStatus.OK, read_auto(
            database,
            limit=_positive_int(query, "limit", DEFAULT_PAGE_LIMIT, minimum=1),
            offset=_positive_int(query, "offset", 0),
            status=_first(query, "status"),
            stat_key=_first(query, "stat"),
            period=_first(query, "period"),
            scope=_first(query, "scope"),
            direction=_first(query, "direction"),
            model_id=_first(query, "model"),
            policy_id=_first(query, "policy"),
            league_key=_first(query, "league"),
            checkpoint=_first(query, "checkpoint"),
            source_date=_first(query, "date"),
        )
    if normalized_path == "/api/v1/results":
        return HTTPStatus.OK, read_results(
            database,
            limit=_positive_int(query, "limit", DEFAULT_PAGE_LIMIT, minimum=1),
            offset=_positive_int(query, "offset", 0),
            status=_first(query, "status"),
            stat_key=_first(query, "stat"),
            period=_first(query, "period"),
            scope=_first(query, "scope"),
            direction=_first(query, "direction"),
            model_id=_first(query, "model"),
            policy_id=_first(query, "policy"),
            league_key=_first(query, "league"),
            checkpoint=_first(query, "checkpoint"),
        )
    if normalized_path == "/api/v1/model":
        return HTTPStatus.OK, read_model(database)
    if normalized_path == "/api/v1/formula-performance":
        return HTTPStatus.OK, read_formula_performance(
            database,
            limit=_positive_int(query, "limit", 100, minimum=1),
            offset=_positive_int(query, "offset", 0),
            formula_id=_first(query, "formula"),
            family=_first(query, "family"),
            stat_key=_first(query, "stat"),
            scope=_first(query, "scope"),
            period=_first(query, "period"),
            direction=_first(query, "direction"),
            league_key=_first(query, "league"),
            checkpoint=_first(query, "checkpoint"),
            status=_first(query, "status"),
            mode=_first(query, "mode") or "positive_ev",
        )
    if normalized_path == "/api/v1/system":
        return HTTPStatus.OK, read_system_status(database)
    # Vercel only routes paths with at most two segments after /api/v1.
    if normalized_path.startswith("/api/v1/prices/"):
        payload = read_prices(database, unquote(normalized_path.removeprefix("/api/v1/prices/")))
        return (HTTPStatus.OK, payload) if payload is not None else (HTTPStatus.NOT_FOUND, {"error": "match_not_found"})
    if normalized_path.startswith("/api/v1/forecasts/"):
        payload = read_forecasts(database, unquote(normalized_path.removeprefix("/api/v1/forecasts/")))
        return (HTTPStatus.OK, payload) if payload is not None else (HTTPStatus.NOT_FOUND, {"error": "match_not_found"})
    if normalized_path.startswith("/api/v1/matches/"):
        payload = read_match_detail(database, unquote(normalized_path.removeprefix("/api/v1/matches/")))
        return (HTTPStatus.OK, payload) if payload is not None else (HTTPStatus.NOT_FOUND, {"error": "match_not_found"})
    if normalized_path.startswith("/api/v1/teams/"):
        payload = read_team(database, unquote(normalized_path.removeprefix("/api/v1/teams/")))
        return (HTTPStatus.OK, payload) if payload is not None else (HTTPStatus.NOT_FOUND, {"error": "team_not_found"})
    if normalized_path.startswith("/api/v1/leagues/"):
        payload = read_league(database, unquote(normalized_path.removeprefix("/api/v1/leagues/")))
        return (HTTPStatus.OK, payload) if payload is not None else (HTTPStatus.NOT_FOUND, {"error": "league_not_found"})
    return HTTPStatus.NOT_FOUND, {"error": "not_found"}


def build_handler(database: Any) -> type[BaseHTTPRequestHandler]:
    response_cache = _ResponseCache()

    class ReadApiHandler(BaseHTTPRequestHandler):
        server_version = "UllebetsReadAPI/1.0"

        def _write_body(
            self,
            status: HTTPStatus,
            body: bytes,
            *,
            cache_control: str = "no-store",
            etag: str | None = None,
            cache_status: str | None = None,
        ) -> None:
            response_body = body
            content_encoding = None
            if (
                status != HTTPStatus.NOT_MODIFIED
                and len(body) >= 1024
                and "gzip" in self.headers.get("Accept-Encoding", "").lower()
            ):
                response_body = gzip_compress(body, compresslevel=5)
                content_encoding = "gzip"
            self.send_response(status.value)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(response_body)))
            self.send_header("Cache-Control", cache_control)
            self.send_header("Vary", "Accept-Encoding")
            if content_encoding:
                self.send_header("Content-Encoding", content_encoding)
            if etag:
                self.send_header("ETag", etag)
            if cache_status:
                self.send_header("X-Cache", cache_status)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(response_body)

        def _write_json(self, status: HTTPStatus, payload: Any) -> None:
            self._write_body(status, _json_bytes(payload))

        def _refresh_cached_path(self, cache_key: str, policy: _CachePolicy) -> None:
            try:
                status, payload = self._dispatch_get()
                if status == HTTPStatus.OK:
                    response_cache.put(cache_key, _json_bytes(payload), policy=policy)
            except Exception as exc:  # pragma: no cover - transport safety net
                self.log_error("Read API cache refresh failure: %s", exc)
            finally:
                response_cache.end_refresh(cache_key)

        def _dispatch_get(self) -> tuple[HTTPStatus, Any]:
            parsed = urlparse(self.path)
            return dispatch_get(database, parsed.path, parse_qs(parsed.query))

        def do_GET(self) -> None:  # noqa: N802
            policy = _cache_policy(self.path)
            if policy is not None:
                cached_result = response_cache.get(self.path)
                if cached_result is not None:
                    cached, cache_status = cached_result
                    if cache_status == "STALE" and response_cache.begin_refresh(self.path):
                        Thread(
                            target=self._refresh_cached_path,
                            args=(self.path, policy),
                            daemon=True,
                            name="read-api-cache-refresh",
                        ).start()
                    if self.headers.get("If-None-Match") == cached.etag:
                        self._write_body(
                            HTTPStatus.NOT_MODIFIED,
                            b"",
                            cache_control=cached.cache_control,
                            etag=cached.etag,
                            cache_status=cache_status,
                        )
                        return
                    self._write_body(
                        HTTPStatus.OK,
                        cached.body,
                        cache_control=cached.cache_control,
                        etag=cached.etag,
                        cache_status=cache_status,
                    )
                    return
            try:
                status, payload = self._dispatch_get()
            except Exception as exc:  # pragma: no cover - transport safety net
                self.log_error("Read API failure: %s", exc)
                self._write_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "read_api_failure"})
                return
            body = _json_bytes(payload)
            if policy is not None and status == HTTPStatus.OK:
                cached = response_cache.put(self.path, body, policy=policy)
                if self.headers.get("If-None-Match") == cached.etag:
                    self._write_body(
                        HTTPStatus.NOT_MODIFIED,
                        b"",
                        cache_control=cached.cache_control,
                        etag=cached.etag,
                        cache_status="REVALIDATED",
                    )
                    return
                self._write_body(
                    status,
                    body,
                    cache_control=cached.cache_control,
                    etag=cached.etag,
                    cache_status="MISS",
                )
                return
            self._write_body(status, body)

        def do_HEAD(self) -> None:  # noqa: N802
            self.do_GET()

        def _method_not_allowed(self) -> None:
            self._write_json(HTTPStatus.METHOD_NOT_ALLOWED, {"error": "read_only_api"})

        do_POST = _method_not_allowed  # type: ignore[assignment]
        do_PUT = _method_not_allowed  # type: ignore[assignment]
        do_PATCH = _method_not_allowed  # type: ignore[assignment]
        do_DELETE = _method_not_allowed  # type: ignore[assignment]

    return ReadApiHandler


def serve(database: Any, *, host: str = "127.0.0.1", port: int = 8787, server_factory: Callable[..., ThreadingHTTPServer] = ThreadingHTTPServer) -> None:
    server = server_factory((host, port), build_handler(database))
    try:
        server.serve_forever()
    finally:
        server.server_close()
