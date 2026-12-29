"""Paper bets on bet365's lines that have stood still while its goal odds moved. Makes no calls. Safe to repeat.

    python scripts/forward_v2/place_standing_lines.py --dry-run    show, store nothing

Runs after collect_other_books.py, and in the watch before kickoff after each answer from bet365. The rule is in standing_line_model.py.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import UTC, datetime
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src")]

from ullebets_v2.config import V2Config
from ullebets_v2.jobs.job_runs import build_job_run_finished_update, build_job_run_started_doc
from ullebets_v2.odds import standing_lines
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
    run = build_job_run_started_doc(job_name="place_standing_lines", source_workflow="collect-other-books.yml", target_window={}, now=now)
    if write:
        standing_lines.bootstrap(db)
    rows = standing_lines.place(db, now, write=write)
    report = dict(bets=len(rows), by_kind=dict(Counter(f"{r['stat_key']} {r['bet']['side']}" for r in rows)))
    if write:
        run.update(build_job_run_finished_update(status="succeeded", metrics=report)["$set"])
        db[JOB_RUNS].insert_one(run)
    print(json.dumps(report))
    if args.dry_run:
        for r in rows:
            b = r["bet"]
            print(f"  {r['home_team_name']} - {r['away_team_name']}, {r['stat_key']}: {b['scope']} {b['side']} {b['line']} @ {b['odds']}, {b['ev']:+.1%}, {b['market_expected']:.1f} -> {b['expected']:.1f}")


if __name__ == "__main__":
    main()
