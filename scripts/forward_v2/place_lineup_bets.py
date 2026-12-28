"""Store what 218 says once the line-ups are known, on the odds read right after. The rule is in lineup_model.py. Safe to repeat."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import UTC, datetime
import json
from pathlib import Path
import sys

import numpy as np
from pymongo.errors import BulkWriteError

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from scripts.forward_v2.place_count_bets import goals_reader, latest_model
from ullebets_v2.config import V2Config
from ullebets_v2.ev_model import average_model, lineup_model as lm
from ullebets_v2.ev_model.count_bet_rules import AVERAGE, window
from ullebets_v2.ev_model.count_bets import MODEL_AGE, quotes
from ullebets_v2.jobs.job_runs import build_job_run_finished_update, build_job_run_started_doc
from ullebets_v2.lineups import AFTER
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.collections import FIXTURES_CANONICAL, JOB_RUNS, LINEUP_PRICES, LINEUP_TIPS, RAW_LINEUPS
from ullebets_v2.storage.indexes import bootstrap_indexes, build_core_index_plan
from ullebets_v2.storage.mongo import get_database

NOT_PLAYED = ("postponed", "cancelled", "canceled", "abandoned")


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def decisions(prices, fixtures: list[dict], lineups: dict, average: dict, model: dict, goals, now: datetime) -> list[dict]:
    """lineups: match -> payload and seen_at of the confirmed line-up."""
    if not average_model.current(average, now):
        raise RuntimeError("The average model is missing or too old")
    if model is None or model["version"] != lm.VERSION or not 0 <= now.timestamp() - model["cutoff"] <= MODEL_AGE:
        raise RuntimeError("The line-up model is missing or too old")
    if prices.empty:
        return []
    info, rows, clock = {f["match_key"]: f for f in fixtures}, [], now.timestamp()
    usable = prices[(prices.period == "ALL") & prices.ladder_ok & prices.stat.isin(lm.BET_STATS) & prices["observed"].le(clock) & prices["observed"].le(prices.start - 300)
                    & prices["observed"].ge(clock - lm.FRESH.total_seconds()) & prices.start.gt(clock)]
    for (match, stat), group in usable.groupby(["match_key", "stat"]):
        f, known, saved = info.get(match), lineups.get(match), average["matches"].get(match)
        observed = group["observed"].min()
        if f is None or known is None or saved is None or known["seen_at"].timestamp() > observed + 1:
            continue
        capture = group[group["observed"] == observed]
        lines = [{k: None if isinstance(v, float) and np.isnan(v) else v for k, v in r.items()} for r in capture[["scope", "line", "over", "under"]].to_dict("records")]
        elevens = lm.starters(known["payload"])
        teams = {side: model["teams"].get(str(f[f"{side}_team_key"]).partition(":")[2]) for side in ("home", "away")}
        away_from_usual = {side: lm.deviations(teams[side], elevens[side]) for side in teams}
        by = None if None in away_from_usual.values() else lm.shift(model["stats"][stat]["players"], **away_from_usual)
        minutes = float(capture.minutes_before.iloc[0])
        stage = window(minutes)
        said = lm.decide(stat, lines, saved, average["stats"][stat], goals(match, observed), minutes / 60, stage, by)
        rows.append(dict(_id=f"{lm.VERSION}:{match}:{stat}", version=lm.VERSION, model_key=model["_id"], average_key=average["_id"], match_key=match, stat_key=stat, stage=stage,
                         observed_at=datetime.fromtimestamp(observed, UTC), lineup_seen_at=known["seen_at"], created_at=now, match_start_time=f["start_time"],
                         league_key=f.get("league_key"), league_name=f.get("league_name"), home_team_key=f["home_team_key"], away_team_key=f["away_team_key"],
                         home_team_name=f.get("home_team_name"), away_team_name=f.get("away_team_name"),
                         absent={side: lm.absent(teams[side], elevens[side], model["names"]) for side in teams} if by else None, **said))
    return rows


def place(db, now: datetime, *, dry_run: bool, model=None, average=None, goals=None, clock=lambda: datetime.now(UTC)) -> tuple[dict, list[dict]]:
    found = list(db[LINEUP_PRICES].find({"snapshot_label": AFTER, "snapshot_time": {"$gte": now - lm.FRESH}, "period": "ALL", "stat_key": {"$in": list(lm.BET_STATS)}}, {"_id": 0}))
    keys = sorted({r["match_key"] for r in found})
    done = {r["_id"] for r in db[LINEUP_TIPS].find({"match_key": {"$in": keys}}, {"_id": 1})} if keys else set()
    found = [r for r in found if f"{lm.VERSION}:{r['match_key']}:{r['stat_key']}" not in done]
    keys, rows = sorted({r["match_key"] for r in found}), []
    if keys:
        where, lineups = {"match_key": {"$in": keys}}, {}
        fixtures = [{**f, "start_time": _utc(f["start_time"])} for f in db[FIXTURES_CANONICAL].find(where, {"_id": 0}) if f.get("status_type") not in NOT_PLAYED]
        for r in sorted(db[RAW_LINEUPS].find({**where, "state": "confirmed"}, {"_id": 0}), key=lambda r: _utc(r["first_seen_at"])):
            lineups.setdefault(r["match_key"], dict(payload=r["payload"], seen_at=_utc(r["first_seen_at"])))
        at = clock()
        rows = decisions(quotes(found, {f["match_key"]: f["start_time"] for f in fixtures}), fixtures, lineups, average or latest_model(db, AVERAGE),
                         model or latest_model(db, lm.VERSION), goals or goals_reader(db), at)
        rows = [r for r in rows if r["match_start_time"] > clock()]  # never a decision for a match that has started
    if rows and not dry_run:
        try:
            db[LINEUP_TIPS].insert_many(rows, ordered=False)
        except BulkWriteError as error:  # another run may have stored the same decision first. That one stands.
            if any(e["code"] != 11000 for e in error.details["writeErrors"]):
                raise
    return dict(matches=len(keys), decisions=len(rows), bets=sum(r["bet"] is not None for r in rows), without_lineups=sum(r["base"]["bet"] is not None for r in rows),
                reasons=dict(Counter(r["reason"] for r in rows if r["reason"])), dry_run=dry_run), rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db, now = get_database(config), datetime.now(UTC)
    run = build_job_run_started_doc(job_name="place_lineup_bets", source_workflow="run-unibet-closing.yml", target_window={}, now=now)
    if not args.dry_run:
        bootstrap_indexes(db, plan=[row for row in build_core_index_plan() if row["collection"] == LINEUP_TIPS])
    report, _ = place(db, now, dry_run=args.dry_run)
    if not args.dry_run:
        run.update(build_job_run_finished_update(status="succeeded", metrics=report)["$set"])
        db[JOB_RUNS].insert_one(run)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
