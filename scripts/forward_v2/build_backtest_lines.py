"""Puts together what the Backtest tab shows of every coming match. Makes no call to a bookmaker. Safe to repeat.

    python scripts/forward_v2/build_backtest_lines.py --dry-run    count, store nothing

Runs last in collect-other-books.yml, after the odds have been read. What is stored is described in odds/backtest_lines.py.
"""
from __future__ import annotations

import argparse
from datetime import UTC, datetime
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src")]

from ullebets_v2.config import V2Config
from ullebets_v2.jobs.job_runs import build_job_run_finished_update, build_job_run_started_doc
from ullebets_v2.odds import backtest_lines
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.collections import JOB_RUNS
from ullebets_v2.storage.mongo import get_database


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db, now, write = get_database(config), datetime.now(UTC), not args.dry_run
    run = build_job_run_started_doc(job_name="build_backtest_lines", source_workflow="collect-other-books.yml", target_window={}, now=now)
    report, _ = backtest_lines.build(db, now, write=write)
    if write:
        run.update(build_job_run_finished_update(status="failed" if report["problem"] else "succeeded", metrics=report)["$set"])
        db[JOB_RUNS].insert_one(run)
    print(json.dumps(report))
    if report["problem"]:
        raise SystemExit(f"failed: {report['problem']}")


if __name__ == "__main__":
    main()
