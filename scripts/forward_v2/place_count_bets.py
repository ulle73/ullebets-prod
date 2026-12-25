"""136. Store paper bets for every new price capture. Safe to repeat."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import UTC, datetime, timedelta
from functools import cache
import json
from pathlib import Path
import sys

from pymongo.errors import BulkWriteError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from ullebets_v2.config import V2Config
from ullebets_v2.ev_model.count_bet_rules import AVERAGE, VERSION
from ullebets_v2.ev_model.average_model import MARKETS, goals_from_payload
from ullebets_v2.ev_model.count_bets import average_decisions, decisions, quotes
from ullebets_v2.ev_model.team_strength import STATS
from ullebets_v2.jobs.job_runs import build_job_run_finished_update, build_job_run_started_doc
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.collections import COUNT_MODELS, COUNT_TIPS, FIXTURES_CANONICAL, JOB_RUNS, MARKET_SNAPSHOTS, RAW_ODDS_KAMBI
from ullebets_v2.storage.indexes import bootstrap_indexes, build_core_index_plan
from ullebets_v2.storage.mongo import get_database

FIELDS = {k: 1 for k in ("match_key", "event_id", "snapshot_key", "stat_key", "period", "scope", "line", "over_odds", "under_odds",
                         "snapshot_time", "invalid_for_model")}


def latest_model(db, version=VERSION):
    return db[COUNT_MODELS].find_one({"_id": {"$gte": f"{version}:", "$lt": f"{version};"}}, sort=[("_id", -1)])


def goals_reader(db):
    """Expected goals in the latest goal odds at or before a capture. Only the two goal markets leave the database."""
    keep = {"$filter": {"input": "$payload.betOffers", "as": "o", "cond": {"$in": ["$$o.criterion.englishLabel", list(MARKETS)]}}}

    @cache
    def read(match, observed):
        rows = db[RAW_ODDS_KAMBI].aggregate([
            {"$match": {"match_key": match, "payload_kind": "event_odds", "fetched_at": {"$lte": datetime.fromtimestamp(observed + 1, UTC)}}},
            {"$sort": {"fetched_at": -1}}, {"$limit": 5}, {"$project": {"_id": 0, "offers": keep}}])
        return next((g for row in rows if (g := goals_from_payload(row.get("offers")))), None)

    return read


def load(db, now, match_keys=None):
    query = {"start_time": {"$gt": now, "$lte": now + timedelta(days=8)}}
    if match_keys:
        query["match_key"] = {"$in": match_keys}
    fixtures = [f for f in db[FIXTURES_CANONICAL].find(query, {"_id": 0}) if f.get("status_type") not in ("postponed", "cancelled", "canceled")]
    keys = [f["match_key"] for f in fixtures]
    where = {"match_key": {"$in": keys}}
    snapshots = list(db[MARKET_SNAPSHOTS].find({**where, "stat_key": {"$in": list(STATS)}, "period": "ALL"}, FIELDS, batch_size=5000)) if keys else []
    existing = {r["_id"] for r in db[COUNT_TIPS].find(where, {"_id": 1})} if keys else set()
    return fixtures, snapshots, existing


def place(db, now, *, dry_run, match_keys=None, model=None, average=None, goals=None):
    model = model or latest_model(db)
    if model is None:
        raise RuntimeError("No count model has been trained")
    fixtures, snapshots, existing = load(db, now, match_keys)
    prices = quotes(snapshots, {f["match_key"]: f["start_time"] for f in fixtures})
    rows, problem = decisions(prices, fixtures, model, existing, now), None
    # The second model plays beside the first and must never stop it.
    average = average or latest_model(db, AVERAGE)
    try:
        rows += average_decisions(prices, fixtures, average, existing, now, goals or goals_reader(db))
    except Exception as error:  # noqa: BLE001
        problem = f"{type(error).__name__}: {error}"[:300]
    # A slow run must never store a decision for a match that has started.
    clock = datetime.now(UTC)
    rows = [{**r, "created_at": clock.replace(microsecond=clock.microsecond // 1000 * 1000)} for r in rows if r["match_start_time"] > clock]
    if rows and not dry_run:
        try:
            db[COUNT_TIPS].insert_many(rows, ordered=False)
        except BulkWriteError as error:
            # Another run may have stored the same decision first. That one stands.
            if any(e["code"] != 11000 for e in error.details["writeErrors"]):
                raise
    return dict(model=model["_id"], matches=len(fixtures), decisions=len(rows), bets=sum(r["bet"] is not None for r in rows),
                by_stage=dict(Counter(r["stage"] for r in rows)), by_model=dict(Counter(r["version"] for r in rows)),
                average=dict(model=average and average["_id"], error=problem), dry_run=dry_run), rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--match-key", action="append")
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    now = datetime.now(UTC)
    run = build_job_run_started_doc(job_name="place_count_bets", source_workflow="place-count-bets", target_window={}, now=now)
    if not args.dry_run:
        bootstrap_indexes(db, plan=[row for row in build_core_index_plan() if row["collection"] == COUNT_TIPS])
    report, _ = place(db, now, dry_run=args.dry_run, match_keys=args.match_key)
    if not args.dry_run:
        run.update(build_job_run_finished_update(status="succeeded", metrics=report)["$set"])
        db[JOB_RUNS].insert_one(run)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
