"""Does model 218 know something Unibet's price does not? The two proofs from 290 and 293 on new matches only, once a day after the training.

    python scripts/forward_v2/measure_proof.py --dry-run

Runs scripts/research/forward_proof.py unchanged on the tables train_average_model.py has just built, and stores its numbers for the page.
One document a day, always computed again from the raw data. It may be read every day: 20 is a proof whenever it is reached.
"""
from __future__ import annotations

import os

os.environ.setdefault("RESEARCH_DATA", "data/v2/average_model")  # before the bench is imported

import argparse
from datetime import UTC, datetime
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts/research")]

import e290_daily_proof as e290
import e318_stop_alarm as e318
import forward_proof
from ullebets_v2.config import V2Config
from ullebets_v2.ev_model.count_bet_rules import AVERAGE as VERSION
from ullebets_v2.ev_model.research import bench
from ullebets_v2.jobs.job_runs import build_job_run_finished_update, build_job_run_started_doc
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.collections import COUNT_PROOFS, JOB_RUNS
from ullebets_v2.storage.mongo import get_database

START = dict(amount=1., highest=1.)  # one crown, before the first match


def proof(out: dict, now: datetime) -> dict:
    """The numbers of forward_proof.py under names the page uses."""
    move = out.get("rörelse", dict(matches=0, alarm=0., towards=None))
    return dict(_id=f"{VERSION}:{now:%Y-%m-%d}", version=VERSION, measured_at=now, begin=datetime.fromtimestamp(out["begin"], UTC), limit=e290.LIMIT,
                results=dict(matches=out["matches"], **out.get("priset", START)),
                move={**START, **move, "alarm_limit": e318.LIMIT})


def measure() -> dict:
    forward_proof.main("218")
    return json.loads((bench.DATA / "proof.jsonl").read_text(encoding="utf-8").splitlines()[-1])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    now = datetime.now(UTC)
    run = build_job_run_started_doc(job_name="measure_proof", source_workflow="train-average-model.yml", target_window={}, now=now)
    row = proof(measure(), now)
    if not args.dry_run:
        db = get_database(config)
        db[COUNT_PROOFS].replace_one({"_id": row["_id"]}, row, upsert=True)
        run.update(build_job_run_finished_update(status="succeeded", metrics={k: row[k] for k in ("results", "move")})["$set"])
        db[JOB_RUNS].insert_one(run)
    print(json.dumps({**row, "dry_run": args.dry_run}, default=str, indent=2))


if __name__ == "__main__":
    main()
