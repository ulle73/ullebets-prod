"""Reads bet365 and Pinnacle from OddsPapi and places paper bets on goals and corners. Safe to repeat: it reads only when enough matches wait and calls are left.

    python scripts/forward_v2/read_fresh_goals.py --dry-run    make the calls, store nothing

Runs after place_goal_bets.py. When it reads is decided in odds/fresh_goals.py and the bets in ev_model/fresh_goals_model.py,
fresh_corners_model.py, team_corners_model.py, corner_halves_model.py and team_shots_model.py. settle_count_bets.py grades them.
Needs ODDSPAPI_KEY, which is never shown.
"""
from __future__ import annotations

import argparse
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src")]

from ullebets_v2.config import V2Config, load_dotenv_map
from ullebets_v2.jobs.job_runs import build_job_run_finished_update, build_job_run_started_doc
from ullebets_v2.odds import fresh_goals, goal_bets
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
    key = os.getenv("ODDSPAPI_KEY") or load_dotenv_map(config.env_file).get("ODDSPAPI_KEY")
    run = build_job_run_started_doc(job_name="read_fresh_goals", source_workflow="collect-other-books.yml", target_window={}, now=now)
    if write:
        goal_bets.bootstrap(db)
    report, rows = fresh_goals.run(db, key, now, write=write)
    if write:
        run.update(build_job_run_finished_update(status="failed" if report["problem"] else "succeeded", metrics=report)["$set"])
        db[JOB_RUNS].insert_one(run)
    print(json.dumps(report))
    if args.dry_run:
        for r in rows:
            if b := r["bet"]:
                print(f"  {r['home_team_name']} - {r['away_team_name']}, {r['stat_key']} {b.get('half', '')} {b['scope']} {b['side']} {b['line']} @ {b['odds']}, {b['ev']:+.1%}, Pinnacle {b['other_odds']}{', our model' if b.get('corners') or b.get('shots') else ''}")
    if report["problem"]:
        raise SystemExit(f"failed: {report['problem']}")


if __name__ == "__main__":
    main()
