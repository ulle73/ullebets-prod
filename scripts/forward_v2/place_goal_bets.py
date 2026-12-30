"""Paper bets on goals, Asian corners and every corner line at bet365 with Pinnacle as the judge. Makes no calls. Safe to repeat.

    python scripts/forward_v2/place_goal_bets.py --dry-run    show, store nothing

Runs after collect_other_books.py, and in the watch before kickoff after each answer from bet365. The rules are in goals_model.py,
asian_corners_model.py, corner_lines_model.py and adaptive_corners_model.py. The last one learns from the matches played first. One that fails does not stop the others, but the step fails.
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
from ullebets_v2.odds import corner_lessons, goal_bets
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
    run = build_job_run_started_doc(job_name="place_goal_bets", source_workflow="collect-other-books.yml", target_window={}, now=now)
    if write:
        goal_bets.bootstrap(db)
    report, bets, failed = {}, [], []
    try:
        report["lessons"] = corner_lessons.learn(db, now, write=write)
    except Exception as error:
        report["lessons"] = dict(failed=type(error).__name__)
        failed.append("lessons")
    for name, kind in goal_bets.PLACED.items():
        try:
            rows = goal_bets.place(db, now, write=write, kind=kind)
        except Exception as error:
            report[name] = dict(failed=type(error).__name__)
            failed.append(name)
            continue
        found = [r for r in rows if r["bet"]]
        report[name] = dict(decisions=len(rows), bets=len(found), by_market=dict(Counter(r["bet"]["scope"] for r in found)))
        bets += found
    if write:
        run.update(build_job_run_finished_update(status="failed" if failed else "succeeded", metrics=report)["$set"])
        db[JOB_RUNS].insert_one(run)
    print(json.dumps(report))
    if args.dry_run:
        for r in bets:
            b = r["bet"]
            print(f"  {r['home_team_name']} - {r['away_team_name']}, {r['stat_key']} {b['scope']} {b['side']} {b['line']} @ {b['odds']}, {b['ev']:+.1%}, stake {b.get('stake', 1.):.2f}, Pinnacle {b['other_odds']}")
    if failed:
        raise SystemExit(f"failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
