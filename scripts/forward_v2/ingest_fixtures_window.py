from __future__ import annotations

import argparse
from datetime import UTC, date, datetime, timedelta
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from ullebets_v2.config import V2Config, load_dotenv_map
from ullebets_v2.fixtures.dates import PRODUCT_TZ
from ullebets_v2.fixtures.live import (
    FixtureSourceConfig,
)
from ullebets_v2.fixtures.oracle import resolve_fixture_oracle_context
from ullebets_v2.fixtures.replay import iter_target_dates
from ullebets_v2.fixtures.service import run_fixture_ingest_window
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database, get_legacy_app_database
from ullebets_v2.support.loaders import load_support_documents


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Replay original fixture JSON files into Ullebets V2 fixture collections.")
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--date")
    parser.add_argument("--start-date")
    parser.add_argument("--end-date")
    parser.add_argument("--mode", choices=("replay", "live"), default="replay")
    parser.add_argument(
        "--legacy-oracle-dir",
        type=Path,
        help="Optional legacy match-for-date directory used only for replay or explicit parity comparisons.",
    )
    parser.add_argument("--source-workflow", default="import-fixtures-rolling.yml")
    parser.add_argument("--reuse-recent", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def resolve_dates(args: argparse.Namespace) -> list[str]:
    if args.date:
        return [args.date]
    if args.start_date and args.end_date:
        return iter_target_dates(args.start_date, args.end_date)
    raise SystemExit("Provide either --date or both --start-date and --end-date.")



def due_dates(dates, jobs, now):
    """Reuse only successfully completed live imports, including valid empty days."""
    latest = {}
    for job in jobs:
        window = job["target_window"]
        if job["status"] != "succeeded" or window.get("mode") != "live":
            continue
        if job["metrics"].get("missing_dates") != 0:
            continue
        for day in window["dates"]:
            latest[day] = max(latest.get(day, job["started_at"]), job["started_at"])
    today = now.astimezone(PRODUCT_TZ).date()
    selected = []
    for day in dates:
        days = (date.fromisoformat(day) - today).days
        # The provider sometimes assigns tomorrow's source date to today's kickoff.
        interval = timedelta(hours=4 if days <= 1 else 24 if days <= 3 else 72)
        if day not in latest or now - latest[day] >= interval:
            selected.append(day)
    return selected


def main() -> int:
    args = parse_args()
    config = V2Config.from_env(args.repo_root)
    ensure_v2_database(config)
    config.ensure_directories()

    support_docs = load_support_documents(
        leagues_path=config.default_leagues_path(),
        league_urls_path=config.default_league_urls_path(),
    )
    dates = resolve_dates(args)
    if args.reuse_recent and args.mode == "live":
        now = datetime.now(UTC)
        jobs = get_database(config)["job_runs"].find(
            {"job_name": "ingest_fixtures_window", "status": "succeeded",
             "started_at": {"$gte": now - timedelta(hours=72)}},
            projection={"status": 1, "target_window": 1, "metrics": 1, "started_at": 1},
        )
        requested = dates
        dates = due_dates(requested, jobs, now)
        print(f"Recent live days reused: {sorted(set(requested) - set(dates))}", file=sys.stderr)
        if not dates:
            print(json.dumps({"job": "ingest_fixtures_window", "processed_dates": 0, "reused": requested}))
            return 0
    legacy_match_database = get_legacy_app_database(config) if args.mode == "replay" else None
    source_dir, old_payloads_by_date, source_paths_by_date = resolve_fixture_oracle_context(
        mode=args.mode,
        dates=dates,
        old_repo_root=config.old_repo_root,
        legacy_oracle_dir=args.legacy_oracle_dir,
        legacy_match_database=legacy_match_database,
    )
    dotenv_values = load_dotenv_map(config.env_file)
    merged_env = dict(dotenv_values)
    merged_env.update({key: value for key, value in os.environ.items() if value})
    source_config = FixtureSourceConfig.from_env(merged_env) if args.mode == "live" else None
    database = None if args.dry_run else get_database(config)
    summary = run_fixture_ingest_window(
        mode=args.mode,
        dates=dates,
        support_docs=support_docs,
        source_workflow=args.source_workflow,
        old_payloads_by_date=old_payloads_by_date,
        source_dir=source_dir,
        replay_source_paths_by_date=source_paths_by_date,
        database=database,
        dry_run=args.dry_run,
        source_config=source_config,
    )

    print(json.dumps(summary, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
