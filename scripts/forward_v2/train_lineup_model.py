"""What each player changes in the shots, once a night. Runs after train_average_model.py and reads the forecasts of 218 it left on disk.

    python scripts/forward_v2/train_lineup_model.py --dry-run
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
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts/research")]

import e218_average as e218
from ullebets_v2.config import V2Config
from ullebets_v2.ev_model import lineup_training as lt
from ullebets_v2.ev_model.lineup_model import BET_STATS, VERSION
from ullebets_v2.ev_model.research import bench, core
from ullebets_v2.jobs.job_runs import build_job_run_finished_update, build_job_run_started_doc
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.collections import COUNT_MODELS, JOB_RUNS, RAW_PLAYER_STATS
from ullebets_v2.storage.mongo import get_database


def read_lineups(db) -> tuple[list[dict], dict[str, str]]:
    """The eleven who started for each team in every played match with statistics per player, and the names."""
    fields = {"_id": 0, "match_key": 1, "start_time": 1, "home_team_key": 1, "away_team_key": 1,
              **{f"{side}.{name}": 1 for side in ("home", "away") for name in ("player_id", "name", "substitute")}}
    rows, names = [], {}
    for r in db[RAW_PLAYER_STATS].find({}, fields, batch_size=200):
        start = r["start_time"] if r["start_time"].tzinfo else r["start_time"].replace(tzinfo=UTC)
        for side in ("home", "away"):
            eleven = [str(p["player_id"]) for p in r[side] if not p.get("substitute")]
            names.update({str(p["player_id"]): p["name"] for p in r[side] if p.get("name")})
            rows.append(dict(match_key=r["match_key"], start=start.timestamp(), team=str(r[f"{side}_team_key"]).partition(":")[2], eleven=eleven))
    return rows, names


def forecasts(today: float) -> pd.DataFrame:
    """218 on the day of every played match."""
    parts = [np.log(pd.read_parquet(bench.DATA / f"forecasts/{e218.F[n]}.parquet").set_index(bench.KEYS)[["h", "a"]]) for n in e218.CHOSEN]
    f = np.exp(sum(parts) / len(parts)).dropna().reset_index()
    jobs = bench.load("jobs")
    return f.merge(jobs.loc[jobs.kickoff & (jobs.start + core.RELEASE < today), ["match_key", "day"]], on=["match_key", "day"])


def team_rows(f: pd.DataFrame, matches: pd.DataFrame, stat: str) -> list[dict]:
    """Only matches with a result. The tables hold zeros for one that is still to come."""
    table, out = matches[matches.source != "coming"].set_index("match_key"), []
    for r in f[(f.stat == stat) & f.match_key.isin(table.index)].itertuples():
        m = table.loc[r.match_key]
        counts = m[f"h_{stat}_ALL"], m[f"a_{stat}_ALL"]
        if np.isfinite(np.array(counts, float)).all():
            out += [dict(match_key=r.match_key, team=m.home, rival=m.away, home=1, y=float(counts[0]), mean=r.h),
                    dict(match_key=r.match_key, team=m.away, rival=m.home, home=0, y=float(counts[1]), mean=r.a)]
    return out


def fit(lineups: list[dict], names: dict, f: pd.DataFrame, matches: pd.DataFrame, today: float) -> dict:
    teams = lt.by_team(lineups)
    found, stats = lt.trained_deviations(teams), {}
    for stat in BET_STATS:
        players, trained = lt.learn(team_rows(f, matches, stat), found, bench.spread(stat))
        stats[stat] = dict(players=players, matches=trained)
    now = lt.usual_now(teams, today + core.DAY)
    kept = {p for t in now.values() for p in t["usual"]}
    return dict(version=VERSION, cutoff=float(today), teams=now, stats=stats, names={p: n for p, n in names.items() if p in kept})


def summary(model: dict) -> dict:
    return dict(teams=len(model["teams"]), stats={s: dict(matches=v["matches"], players=len(v["players"]), largest=max((abs(x) for e in v["players"].values() for x in e), default=0.)) for s, v in model["stats"].items()})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    now, db = datetime.now(UTC), get_database(config)
    today = int(now.timestamp() // core.DAY * core.DAY)
    run = build_job_run_started_doc(job_name="train_lineup_model", source_workflow="train-average-model.yml", target_window={}, now=now)
    lineups, names = read_lineups(db)
    model = fit(lineups, names, forecasts(today), bench.load("matches"), today)
    if not all(v["matches"] for v in model["stats"].values()):
        raise ValueError("No match has both line-ups and a forecast")
    model |= dict(_id=f"{VERSION}:{now:%Y-%m-%d}", fitted_at=datetime.now(UTC))
    if args.output:
        args.output.write_text(json.dumps(model, default=str), encoding="utf-8")
    inserted = 0
    if not args.dry_run:
        inserted = int(db[COUNT_MODELS].update_one({"_id": model["_id"]}, {"$setOnInsert": {k: v for k, v in model.items() if k != "_id"}}, upsert=True).upserted_id is not None)
        run.update(build_job_run_finished_update(status="succeeded", metrics={"inserted": inserted, **summary(model)})["$set"])
        db[JOB_RUNS].insert_one(run)
    print(json.dumps(dict(model=model["_id"], inserted=inserted, dry_run=args.dry_run, **summary(model)), indent=2))


if __name__ == "__main__":
    main()
