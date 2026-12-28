"""How far every team has been from 218 in its latest matches, once a night. conditions_model.py uses it for teams with a new coach.

Runs after train_average_model.py and reads the forecasts of 218 it left on disk.

    python scripts/forward_v2/train_conditions_model.py --dry-run
"""
from __future__ import annotations

import os

os.environ.setdefault("RESEARCH_DATA", "data/v2/average_model")  # before the bench is imported, as in train_average_model.py

import argparse
from datetime import UTC, datetime
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "scripts/research")]

from scripts.forward_v2.train_lineup_model import forecasts
from ullebets_v2.config import V2Config
from ullebets_v2.ev_model.conditions_model import COACH_BEFORE, COACH_MATCHES, COACH_STAT, VERSION
from ullebets_v2.ev_model.research import bench, core
from ullebets_v2.jobs.job_runs import build_job_run_finished_update, build_job_run_started_doc
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.collections import COUNT_MODELS, JOB_RUNS
from ullebets_v2.storage.mongo import get_database

KEPT = COACH_MATCHES + COACH_BEFORE


def team_histories(f: pd.DataFrame, matches: pd.DataFrame, stat: str) -> dict[str, list[list[float]]]:
    """team -> its latest matches, oldest first: kickoff, shots, forecast, shots against, forecast against. Only matches with a result."""
    counts = [f"h_{stat}_ALL", f"a_{stat}_ALL"]
    rows = f[f.stat == stat].merge(matches.loc[matches.source != "coming", ["match_key", "start", "home", "away", *counts]], on="match_key").dropna(subset=counts)
    teams: dict[str, list] = {}
    for r in rows.sort_values(["start", "match_key"]).itertuples():
        h, a = float(getattr(r, counts[0])), float(getattr(r, counts[1]))
        teams.setdefault(str(r.home), []).append([float(r.start), h, float(r.h), a, float(r.a)])
        teams.setdefault(str(r.away), []).append([float(r.start), a, float(r.a), h, float(r.h)])
    if not np.isfinite([x for t in teams.values() for row in t for x in row]).all():
        raise ValueError("A forecast is missing")
    return {team: t[-KEPT:] for team, t in sorted(teams.items())}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    now = datetime.now(UTC)
    today = int(now.timestamp() // core.DAY * core.DAY)
    run = build_job_run_started_doc(job_name="train_conditions_model", source_workflow="train-average-model.yml", target_window={}, now=now)
    teams = team_histories(forecasts(today), bench.load("matches"), COACH_STAT)
    if not teams:
        raise ValueError("No played match has a forecast")
    model = dict(_id=f"{VERSION}:{now:%Y-%m-%d}", version=VERSION, cutoff=float(today), teams=teams, fitted_at=datetime.now(UTC))
    if args.output:
        args.output.write_text(json.dumps(model, default=str), encoding="utf-8")
    report = dict(teams=len(teams), newest=str(datetime.fromtimestamp(max(t[-1][0] for t in teams.values()), UTC)))
    inserted = 0
    if not args.dry_run:
        config = V2Config.from_env(ROOT)
        ensure_v2_database(config)
        db = get_database(config)
        inserted = int(db[COUNT_MODELS].update_one({"_id": model["_id"]}, {"$setOnInsert": {k: v for k, v in model.items() if k != "_id"}}, upsert=True).upserted_id is not None)
        run.update(build_job_run_finished_update(status="succeeded", metrics={"inserted": inserted, **report})["$set"])
        db[JOB_RUNS].insert_one(run)
    print(json.dumps(dict(model=model["_id"], inserted=inserted, dry_run=args.dry_run, **report), indent=2))


if __name__ == "__main__":
    main()
