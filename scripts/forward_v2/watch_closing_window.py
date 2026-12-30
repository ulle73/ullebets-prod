from __future__ import annotations

import argparse
from concurrent.futures import Executor, Future, ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from functools import partial
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Any, Callable
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
for folder in (ROOT, SRC):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from ullebets_v2.closing.downstream import refresh_closing_dependents
from ullebets_v2.closing.service import run_closing_capture
from ullebets_v2.closing.session import (
    build_watch_session_plan,
    claim_watch_session,
    heartbeat_watch_session,
    release_watch_session,
)
from ullebets_v2.config import V2Config, load_dotenv_map
from ullebets_v2.enrichment.live import EnrichmentSourceConfig
from ullebets_v2.ev_model.lineup_model import FRESH as LINEUP_ODDS_FRESH
from ullebets_v2.lineups import BackgroundTick, LineupSource, capture_lineups
from ullebets_v2.odds import bet365_track, corner_leagues, goal_bets, standing_lines, style_leagues
from ullebets_v2.odds.other_books import BET365, open_accounts
from ullebets_v2.odds.service import load_fixture_targets_from_database
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.collections import (
    CLOSING_WATCH_SESSIONS,
    FIXTURES_CANONICAL,
    LINEUP_PRICES,
    MARKET_SNAPSHOTS,
    RAW_LINEUPS,
    RAW_MATCH_DETAILS,
)
from ullebets_v2.storage.indexes import bootstrap_indexes, build_core_index_plan
from ullebets_v2.storage.mongo import get_database
from ullebets_v2.support.added_leagues import ADDED_LEAGUES
from ullebets_v2.support.loaders import load_support_documents


Clock = Callable[[], datetime]
Sleeper = Callable[[float], None]
Capture = Callable[[datetime], dict[str, Any]]
PlanLoader = Callable[..., dict[str, Any]]
PostCapture = Callable[[dict[str, Any], datetime], dict[str, Any]]

DEFAULT_SESSION_KEY = "closing-watch:global"


def utc_now() -> datetime:
    return datetime.now(tz=UTC)


def load_database_watch_plan(
    *,
    database: Any,
    now: datetime,
    lookahead_hours: float,
) -> dict[str, Any]:
    window_start = now - timedelta(hours=1)
    window_end = now + timedelta(hours=lookahead_hours)
    fixture_docs = list(
        database[FIXTURES_CANONICAL].find(
            {"start_time": {"$gte": window_start, "$lte": window_end}},
            projection={"_id": 0},
        )
    )
    match_keys = [
        str(row["match_key"])
        for row in fixture_docs
        if row.get("match_key")
    ]
    snapshot_docs = (
        list(
            database[MARKET_SNAPSHOTS].find(
                {
                    "match_key": {"$in": match_keys},
                    "snapshot_label": {
                        "$in": ["T_MINUS_30M", "T_MINUS_10M"]
                    },
                },
                projection={"_id": 0},
            )
        )
        if match_keys
        else []
    )
    return build_watch_session_plan(
        fixture_docs=fixture_docs,
        snapshot_docs=snapshot_docs,
        now=now,
        lookahead_hours=lookahead_hours,
    )


def _captured_match_keys(capture_summary: dict[str, Any]) -> list[str]:
    if "captured_match_keys" in capture_summary:
        return list(capture_summary["captured_match_keys"])
    seen: set[str] = set()
    keys: list[str] = []
    for row in capture_summary.get("due_targets") or []:
        match_key = str(row.get("match_key") or "")
        if match_key and match_key not in seen:
            seen.add(match_key)
            keys.append(match_key)
    return keys


def score_captured_matches(
    *,
    repo_root: Path,
    capture_summary: dict[str, Any],
    skip: frozenset[str] = frozenset(),
) -> dict[str, Any]:
    if not capture_summary.get("market_snapshots"):
        return {"status": "skipped", "reason": "no_new_snapshots"}
    match_keys = _captured_match_keys(capture_summary)
    if not match_keys:
        raise RuntimeError(
            "Closing capture wrote snapshots but exposed no scoped match keys."
        )
    match_keys = [key for key in match_keys if key not in skip]
    if not match_keys:
        return {"status": "skipped", "reason": "leagues_the_old_formulas_do_not_know"}
    match_args = [
        argument
        for match_key in match_keys
        for argument in ("--match-key", match_key)
    ]
    commands = [
        [
            sys.executable,
            str(
                repo_root
                / "scripts"
                / "forward_v2"
                / "score_registered_shadow_models.py"
            ),
            "--repo-root",
            str(repo_root),
            "--registry",
            str(repo_root / "models" / "ev" / "shadow_formula_registry_v1.json"),
            *match_args,
        ],
        [
            sys.executable,
            str(
                repo_root
                / "scripts"
                / "forward_v2"
                / "materialize_formula_journal.py"
            ),
            "--repo-root",
            str(repo_root),
            "--registry",
            str(repo_root / "models" / "ev" / "shadow_formula_registry_v1.json"),
            *match_args,
        ],
    ]
    for command in commands:
        completed = subprocess.run(
            command,
            cwd=repo_root,
            check=False,
            capture_output=True,
            text=True,
            timeout=900,
        )
        if completed.returncode != 0:
            detail = (
                completed.stderr
                or completed.stdout
                or "unknown checkpoint scoring failure"
            ).strip()
            raise RuntimeError(detail)
        report = json.loads(completed.stdout)
        if report.get("oracle_error_count") or report.get("skipped_missing_fixture"):
            raise RuntimeError("Closing journal incomplete")
    return {
        "status": "scored",
        "match_keys": match_keys,
        "command_count": len(commands),
    }


def place_count_bets(*, repo_root: Path, capture_summary: dict[str, Any]) -> dict[str, Any]:
    keys = _captured_match_keys(capture_summary)
    if not capture_summary.get("market_snapshots") or not keys:
        return {"status": "skipped"}
    completed = subprocess.run(
        [sys.executable, str(repo_root / "scripts/forward_v2/place_count_bets.py"),
         *(argument for key in keys for argument in ("--match-key", key))],
        cwd=repo_root, check=False, capture_output=True, text=True, timeout=240,
    )
    if completed.returncode != 0:
        raise RuntimeError((completed.stderr or completed.stdout or "count bets failed").strip()[-2000:])
    return json.loads(completed.stdout)


class LineupBets:
    """Paper bets of the line-up model. Tried again on every tick until they are stored or the odds are too old. Never fails the tick."""

    def __init__(self, *, run: Callable[[], dict[str, Any]], fresh: timedelta = LINEUP_ODDS_FRESH) -> None:
        self.run, self.fresh = run, fresh
        self.until: datetime | None = None

    def __call__(self, new_prices: int, now: datetime) -> dict[str, int]:
        if new_prices:
            self.until = now + self.fresh
        if self.until is None or now > self.until:
            return {}
        try:
            decisions = self.run()["decisions"]
        except (RuntimeError, ValueError, KeyError, subprocess.SubprocessError, OSError):
            return {"lineup_bet_errors": 1}
        self.until = None
        return {"lineup_decisions": decisions}


class Bet365Track:
    """bet365 after every reading of Unibet close to kickoff, and the last odds in the leagues followed for corners. Rests when the source is at fault, so that a tick a minute does not use up the calls."""

    REST = timedelta(minutes=10)

    def __init__(self, *, run: Callable[[datetime], dict[str, Any]], now: Clock = utc_now) -> None:
        self.run, self.now = run, now
        self.rest_until: datetime | None = None

    def __call__(self, _: datetime) -> dict[str, int]:
        now = self.now()
        if self.rest_until is not None and now < self.rest_until:
            return {}
        self.rest_until = now + self.REST  # stands if the run raises
        found = self.run(now)
        if not found["problem"]:
            self.rest_until = None
        return {"calls": found["calls"], "read": found["read"], "problems": int(bool(found["problem"])), **{k: v for k, v in found.items() if k.startswith(("standing_", "goal_", "asian_", "lines_", "adaptive_"))}}


def follow_bet365(database: Any, keys: list[str], now: datetime) -> dict[str, Any]:
    """bet365 is read, and the bets on lines that stood still, on goals and on corners are placed on what came. Those can never stop the reading."""
    found = bet365_track.track(database, keys, now, bet365_track.NEAR_KICKOFF)
    if not found["read"]:
        return found
    for name, place in (("standing", standing_lines.place), ("goal", goal_bets.place), ("asian", partial(goal_bets.place, kind=goal_bets.CORNERS)),
                        ("lines", partial(goal_bets.place, kind=goal_bets.LINES)), ("adaptive", partial(goal_bets.place, kind=goal_bets.ADAPTIVE))):
        try:
            found[f"{name}_bets"] = sum(bool(r["bet"]) for r in place(database, utc_now(), write=True))
        except Exception:
            found[f"{name}_errors"] = 1
    return found


def read_last_corners(database: Any, keys: list[str], now: datetime) -> dict[str, Any]:
    # Loaded here, so that nothing in that job can keep the watch from starting.
    from scripts.forward_v2.collect_other_books import read_unibet

    return corner_leagues.read_last(database, now, lambda: open_accounts(database, BET365, keys, now), read_unibet)


def read_last_style(database: Any, now: datetime) -> dict[str, Any]:
    """The last odds of the bets in the two leagues of ev_model/style_model.py. Unibet only, so no calls are spent."""
    from scripts.forward_v2.collect_other_books import read_unibet

    return style_leagues.read_last(database, now, read_unibet)


def place_lineup_bets(repo_root: Path) -> dict[str, Any]:
    completed = subprocess.run(
        [sys.executable, str(repo_root / "scripts/forward_v2/place_lineup_bets.py")],
        cwd=repo_root, check=False, capture_output=True, text=True, timeout=180,
    )
    if completed.returncode != 0:
        raise RuntimeError("line-up bets failed")
    return json.loads(completed.stdout)


def _finalize_counts(
    summary: dict[str, Any],
    plan: dict[str, Any],
) -> None:
    matches = list(plan.get("matches") or [])
    summary["t30_captured_matches"] = sum(
        1
        for row in matches
        if "T_MINUS_30M" in set(row.get("captured_checkpoints") or [])
    )
    summary["t10_captured_matches"] = sum(
        1
        for row in matches
        if "T_MINUS_10M" in set(row.get("captured_checkpoints") or [])
    )
    summary["closing_missed_matches"] = sum(
        1 for row in matches if row.get("status") == "closing_missed"
    )
    summary["final_plan"] = plan


def run_watch_session(
    *,
    database: Any,
    owner_id: str,
    capture: Capture,
    now: Clock = utc_now,
    sleep: Sleeper = time.sleep,
    load_plan: PlanLoader = load_database_watch_plan,
    post_capture: PostCapture | None = None,
    executor: Executor | None = None,
    on_tick: Callable[[datetime], None] | None = None,
    lookahead_hours: float = 4.0,
    max_session_seconds: int = 19_200,
    poll_seconds: int = 60,
    lease_seconds: int = 180,
    session_key: str = DEFAULT_SESSION_KEY,
    dry_run: bool = False,
    claim_session: Callable[..., dict[str, Any] | None] = claim_watch_session,
    heartbeat_session: Callable[..., bool] = heartbeat_watch_session,
    release_session: Callable[..., bool] = release_watch_session,
) -> dict[str, Any]:
    if max_session_seconds <= 0:
        raise ValueError("max_session_seconds must be positive.")
    if poll_seconds <= 0 or (poll_seconds < 60 and not dry_run):
        raise ValueError("poll_seconds must be at least 60 outside dry-run.")
    started_at = now()
    deadline = started_at + timedelta(seconds=max_session_seconds)
    summary: dict[str, Any] = {
        "session_key": session_key,
        "owner_id": owner_id,
        "started_at": started_at,
        "deadline": deadline,
        "status": "starting",
        "capture_attempts": 0,
        "capture_errors": 0,
        "valid_empty_captures": 0,
        "market_snapshot_upserts": 0,
        "post_capture_runs": 0,
        "post_capture_errors": 0,
        "captured_match_keys": [],
    }
    initial_plan = load_plan(
        database=database,
        now=started_at,
        lookahead_hours=lookahead_hours,
    )
    if dry_run:
        summary["status"] = "dry_run"
        _finalize_counts(summary, initial_plan)
        return summary

    session_collection = (
        database.get(CLOSING_WATCH_SESSIONS)
        if isinstance(database, dict)
        else database[CLOSING_WATCH_SESSIONS]
    )
    claimed = claim_session(
        collection=session_collection,
        session_key=session_key,
        owner_id=owner_id,
        now=started_at,
        lease_seconds=lease_seconds,
    )
    if claimed is None:
        summary["status"] = "lease_unavailable"
        _finalize_counts(summary, initial_plan)
        return summary

    plan = initial_plan
    pending_post_captures: list[tuple[dict[str, Any], datetime]] = []
    running: dict[Future, tuple[dict[str, Any], datetime]] = {}
    captured_keys: set[str] = set()
    while True:
        current_time = now()
        if current_time >= deadline:
            summary["status"] = "bounded_runtime_reached"
            break

        plan = load_plan(
            database=database,
            now=current_time,
            lookahead_hours=lookahead_hours,
        )
        if not heartbeat_session(
            collection=session_collection,
            session_key=session_key,
            owner_id=owner_id,
            now=current_time,
            lease_seconds=lease_seconds,
            state=plan,
        ):
            summary["status"] = "lease_lost"
            _finalize_counts(summary, plan)
            return summary

        # Only the lease holder collects lineups, and never at the watch's expense.
        if on_tick is not None:
            try:
                on_tick(current_time)
            except Exception as exc:
                summary["tick_error"] = type(exc).__name__

        for future, task in list(running.items()):
            if not future.done():
                continue
            del running[future]
            try:
                future.result()
                summary["post_capture_runs"] += 1
            except Exception as exc:
                summary["post_capture_errors"] += 1
                summary["last_post_capture_error"] = str(exc)
                pending_post_captures.append(task)

        if post_capture is not None and pending_post_captures:
            remaining_posts: list[tuple[dict[str, Any], datetime]] = []
            for capture_summary, captured_at in pending_post_captures:
                try:
                    if executor is not None:
                        future = executor.submit(post_capture, capture_summary, captured_at)
                        running[future] = (capture_summary, captured_at)
                        continue
                    post_capture(capture_summary, captured_at)
                    summary["post_capture_runs"] += 1
                except Exception as exc:  # keep the watcher alive for retries
                    summary["post_capture_errors"] += 1
                    summary["last_post_capture_error"] = str(exc)
                    remaining_posts.append((capture_summary, captured_at))
            pending_post_captures = remaining_posts

        if not plan.get("should_watch"):
            if pending_post_captures or running:
                sleep(min(poll_seconds, (deadline - current_time).total_seconds()))
                continue
            summary["status"] = "completed"
            break

        next_wake_seconds = int(plan.get("next_wake_seconds") or 0)
        if next_wake_seconds > 0:
            sleep(
                min(
                    poll_seconds,
                    next_wake_seconds,
                    max(0.0, (deadline - current_time).total_seconds()),
                )
            )
            continue

        summary["capture_attempts"] += 1
        try:
            capture_summary = capture(current_time)
        except Exception as exc:  # transient source errors retry inside the window
            summary["capture_errors"] += 1
            summary["last_capture_error"] = str(exc)
        else:
            upserts = int(capture_summary.get("market_snapshot_upserts") or 0)
            summary["market_snapshot_upserts"] += upserts
            for match_key in _captured_match_keys(capture_summary):
                captured_keys.add(match_key)
            # Insert counts are a lower bound after a partially committed retry.
            if not capture_summary.get("market_snapshots", upserts):
                summary["valid_empty_captures"] += 1
            elif post_capture is not None:
                if executor is None:
                    pending_post_captures.append((capture_summary, current_time))
                else:
                    future = executor.submit(post_capture, capture_summary, current_time)
                    running[future] = (capture_summary, current_time)
        summary["captured_match_keys"] = sorted(captured_keys)
        sleep(
            min(
                poll_seconds,
                max(0.0, (deadline - current_time).total_seconds()),
            )
        )

    summary["unfinished_posts"] = len(pending_post_captures) + len(running)
    _finalize_counts(summary, plan)
    summary["lease_released"] = release_session(
        collection=session_collection,
        session_key=session_key,
        owner_id=owner_id,
        now=now(),
        status=summary["status"],
        summary=summary,
    )
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Watch upcoming fixtures and capture T-30/T-10 on runner time."
    )
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--source-workflow", default="run-unibet-closing.yml")
    parser.add_argument("--lookahead-hours", type=float, default=4.0)
    parser.add_argument("--max-session-minutes", type=int, default=320)
    parser.add_argument("--poll-seconds", type=int, default=60)
    parser.add_argument("--lease-seconds", type=int, default=180)
    parser.add_argument("--owner-id")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def _default_owner_id() -> str:
    run_id = os.getenv("GITHUB_RUN_ID")
    attempt = os.getenv("GITHUB_RUN_ATTEMPT")
    if run_id:
        return f"github:{run_id}:{attempt or '1'}"
    return f"local:{uuid4()}"


def main() -> int:
    args = parse_args()
    config = V2Config.from_env(args.repo_root)
    ensure_v2_database(config)
    config.ensure_directories()
    database = get_database(config)
    if not args.dry_run:
        session_plan = [
            row
            for row in build_core_index_plan()
            if row["collection"] in (
                CLOSING_WATCH_SESSIONS, RAW_LINEUPS, RAW_MATCH_DETAILS, LINEUP_PRICES)
        ]
        bootstrap_indexes(database, plan=session_plan)
    support_docs = load_support_documents(
        leagues_path=config.default_leagues_path(),
        league_urls_path=config.default_league_urls_path(),
    )

    def capture(captured_at: datetime) -> dict[str, Any]:
        targets = load_fixture_targets_from_database(
            database=database,
            max_days_ahead=1,
            reference_time=captured_at,
            forward_only=True,
        )
        capture_summary = run_closing_capture(
            targets=targets,
            support_docs=support_docs,
            source_workflow=args.source_workflow,
            database=database,
            dry_run=False,
            now=captured_at,
        )
        return capture_summary

    def post_capture(capture_summary: dict[str, Any], captured_at: datetime) -> dict[str, Any]:
        # Neither the scoring process nor derived writes may stall the lease
        # heartbeat and prevent a later T-10 capture.
        # Paper bets go first since they must be stored before kickoff. Their
        # failure is raised only after the other work, and then retried.
        failure = None
        try:
            bets = place_count_bets(repo_root=config.repo_root, capture_summary=capture_summary)
        except (RuntimeError, ValueError, subprocess.SubprocessError) as exc:
            failure = exc
        try:
            added = frozenset(row["match_key"] for row in database[FIXTURES_CANONICAL].find(
                {"match_key": {"$in": _captured_match_keys(capture_summary)}, "league_key": {"$in": list(ADDED_LEAGUES)}},
                {"_id": 0, "match_key": 1}))
            score = score_captured_matches(repo_root=config.repo_root, capture_summary=capture_summary, skip=added)
        finally:
            derived = refresh_closing_dependents(
                database=database, closing_summary=capture_summary, dry_run=False,
            )
        if failure is not None:
            raise RuntimeError(f"Count bets failed: {failure}") from failure
        score["count_bets"] = bets
        score["derived_refresh"] = derived
        return score

    # GitHub passes unset variables as empty strings, which must not hide defaults.
    sources = EnrichmentSourceConfig.from_env({
        **load_dotenv_map(config.env_file),
        **{key: value for key, value in os.environ.items() if value},
    })
    source = LineupSource(sources)
    attempts: dict[tuple[str, str], datetime] = {}

    lineup_bets = LineupBets(run=lambda: place_lineup_bets(config.repo_root))

    def collect_lineups(_: datetime) -> dict[str, int]:
        found = capture_lineups(
            database, source=source, support_docs=support_docs,
            source_workflow=args.source_workflow, attempts=attempts,
        )
        return {**found, **lineup_bets(found["after_prices"], utc_now())}

    follow = Bet365Track(run=lambda at: follow_bet365(database, sources.rapidapi_keys, at))
    last_corners = Bet365Track(run=lambda at: read_last_corners(database, sources.rapidapi_keys, at))
    last_style = Bet365Track(run=lambda at: read_last_style(database, at))

    with ThreadPoolExecutor(max_workers=2) as executor, ThreadPoolExecutor(max_workers=1) as side, ThreadPoolExecutor(max_workers=1) as other:
        # Both spend the calls at bet365, so they share a thread and never run at once.
        lineups, bet365, corners = BackgroundTick(side, collect_lineups), BackgroundTick(other, follow), BackgroundTick(other, last_corners)
        style = BackgroundTick(other, last_style)

        def on_tick(at: datetime) -> None:
            lineups(at)
            bet365(at)
            corners(at)
            style(at)

        summary = run_watch_session(
            database=database,
            owner_id=args.owner_id or _default_owner_id(),
            capture=capture,
            post_capture=None if args.dry_run else post_capture,
            executor=executor,
            on_tick=on_tick,
            lookahead_hours=args.lookahead_hours,
            max_session_seconds=args.max_session_minutes * 60,
            poll_seconds=args.poll_seconds,
            lease_seconds=args.lease_seconds,
            dry_run=args.dry_run,
        )
        summary["lineups"], summary["bet365"], summary["corner_leagues"] = lineups.finish(), bet365.finish(), corners.finish()
        summary["style_leagues"] = style.finish()
    print(json.dumps(summary, indent=2, ensure_ascii=False, default=str))
    return 2 if summary["status"] == "lease_lost" or summary.get("unfinished_posts") else 0


if __name__ == "__main__":
    raise SystemExit(main())
