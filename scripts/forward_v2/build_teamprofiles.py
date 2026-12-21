from __future__ import annotations

import argparse
from datetime import date, timedelta
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from ullebets_v2.config import V2Config
from ullebets_v2.enrichment.replay import build_match_enrichment_documents, build_teamstats_source_rows
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database
from ullebets_v2.support.loaders import load_support_documents
from ullebets_v2.teamprofiles.service import run_teamprofile_build


def _log_summary(summary: dict) -> dict:
    return {key: value for key, value in summary.items() if key != "profile_docs"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build V2 teamprofiles from canonical enrichment rows.")
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    dates = parser.add_mutually_exclusive_group()
    dates.add_argument("--profile-date", help="Exclusive date cutoff for the profile.")
    dates.add_argument("--through-date", type=date.fromisoformat, help="Last enriched day to include.")
    parser.add_argument("--source-workflow", default="update-teamstats-and-teamprofiles.yml")
    parser.add_argument("--teamstats-dir", type=Path)
    parser.add_argument("--leagues-path", type=Path)
    parser.add_argument("--league-urls-path", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.through_date is not None:
        args.profile_date = (args.through_date + timedelta(days=1)).isoformat()
    return args


def main() -> int:
    args = parse_args()
    config = V2Config.from_env(args.repo_root)
    ensure_v2_database(config)
    config.ensure_directories()
    support_docs = load_support_documents(
        leagues_path=args.leagues_path or config.default_leagues_path(),
        league_urls_path=args.league_urls_path or config.default_league_urls_path(),
    )
    database = None if args.dry_run else get_database(config)
    match_stats_canonical = None
    match_results_canonical = None
    raw_incidents = None
    raw_shotmaps = None
    if args.teamstats_dir:
        docs = build_match_enrichment_documents(
            source_rows=build_teamstats_source_rows(args.teamstats_dir),
            support_docs=support_docs,
        )
        match_stats_canonical = docs["match_stats_canonical"]
        match_results_canonical = docs["match_results"]
        raw_incidents = docs["raw_incidents"]
        raw_shotmaps = docs["raw_shotmaps"]
    summary = run_teamprofile_build(
        source_workflow=args.source_workflow,
        support_docs=support_docs,
        match_stats_canonical=match_stats_canonical,
        match_results_canonical=match_results_canonical,
        raw_incidents=raw_incidents,
        raw_shotmaps=raw_shotmaps,
        profile_date=args.profile_date,
        database=database,
        dry_run=args.dry_run,
    )
    print(json.dumps(_log_summary(summary), indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
