"""Paper bets by the copy of a tipster, on odds from bet365 and Unibet that are already stored. Makes no calls. Safe to repeat.

    python scripts/forward_v2/place_tipster_copy.py --dry-run    show, store nothing
    python scripts/forward_v2/place_tipster_copy.py --days 30    also matches that began up to 30 days ago, after a long stop

Runs after collect_other_books.py. The rule and the four tests are in tipster_copy_model.py. settle_count_bets.py grades them.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src")]

from ullebets_v2.config import V2Config
from ullebets_v2.jobs.job_runs import build_job_run_finished_update, build_job_run_started_doc
from ullebets_v2.odds import tipster_copy
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.collections import JOB_RUNS
from ullebets_v2.storage.mongo import get_database


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--days", type=int, default=tipster_copy.BACK.days)
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db, now, write = get_database(config), datetime.now(UTC), not args.dry_run
    run = build_job_run_started_doc(job_name="place_tipster_copy", source_workflow="collect-other-books.yml", target_window={}, now=now)
    if write:
        tipster_copy.bootstrap(db)
    rows = tipster_copy.place(db, now, write=write, back=timedelta(days=args.days))
    report = dict(markets=len(rows), bets=sum(bool(r["bet"]) for r in rows), late=sum(r["placed_late"] for r in rows), tests=dict(sorted(Counter(t for r in rows for t in r["tests"]).items())))
    if write:
        run.update(build_job_run_finished_update(status="succeeded", metrics=report)["$set"])
        db[JOB_RUNS].insert_one(run)
    print(json.dumps(report))
    if args.dry_run:
        for r in rows:
            b = r["look"]
            print(f"  {r['home_team_name']} - {r['away_team_name']}, {b['book']} {r['stat_key']}: {b['scope']} {b['side']} {b['line']} @ {b['odds']}, {b['ev']:+.1%}, {b['expected']:.1f} mot {b['market_expected']:.1f} {''.join(r['tests'])}")


if __name__ == "__main__":
    main()
