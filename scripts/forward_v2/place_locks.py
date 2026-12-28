"""Place the first bets of the lock model, and lock the profit in those whose price has moved. Safe to repeat.

    python scripts/forward_v2/place_locks.py --dry-run    store nothing

Runs after collect_other_books.py and makes no calls. It uses decisions and odds that are already stored. The rule is in lock_model.py.
A lock found here is stored at once, so that the page can show it. The grading looks through the last odds before kickoff as well, by the same rule.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import UTC, datetime
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from scripts.forward_v2.collect_other_books import _insert_new
from ullebets_v2.config import V2Config
from ullebets_v2.ev_model import bet365_model, lock_model as lm
from ullebets_v2.ev_model.count_bet_rules import AVERAGE, window
from ullebets_v2.jobs.job_runs import build_job_run_finished_update, build_job_run_started_doc
from ullebets_v2.odds.book_comparison import utc
from ullebets_v2.odds.lock_readings import load_readings
from ullebets_v2.odds.other_books import BET365_LEAGUES, NOT_PLAYED
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.collections import BET365_TIPS, COUNT_TIPS, FIXTURES_CANONICAL, JOB_RUNS, LOCK_FINDS, LOCK_TIPS
from ullebets_v2.storage.indexes import bootstrap_indexes, build_core_index_plan
from ullebets_v2.storage.mongo import get_database

WORKFLOW = "collect-other-books.yml"
NAMES = ("league_key", "league_name", "home_team_key", "away_team_key", "home_team_name", "away_team_name")


def place(db, now: datetime, *, write: bool) -> list[dict]:
    """One first bet per match and statistic, on the earliest stored decision that has one."""
    where = {"match_start_time": {"$gt": now}, "stat_key": {"$in": list(lm.STATS)}}
    said = [*((t, "unibet") for t in db[COUNT_TIPS].find({**where, "version": AVERAGE})), *((t, bet365_model.BOOK) for t in db[BET365_TIPS].find(where))]
    keys = sorted({t["match_key"] for t, _ in said})
    if not keys:
        return []
    fixtures = {f["match_key"]: f for f in db[FIXTURES_CANONICAL].find({"match_key": {"$in": keys}, "league_key": {"$in": list(BET365_LEAGUES)}})
                if f.get("status_type") not in NOT_PLAYED and utc(f["start_time"]) > now}
    done = {r["_id"] for r in db[LOCK_TIPS].find({"match_key": {"$in": keys}}, {"_id": 1})}
    rows: dict = {}
    for t, book in sorted(said, key=lambda x: (utc(x[0]["observed_at"]), x[1], x[0]["_id"])):
        key, stat, f = t["match_key"], t["stat_key"], fixtures.get(t["match_key"])
        name = f"{lm.VERSION}:{key}:{stat}"
        bet = None if f is None or name in done or name in rows else lm.first_bet(t["quotes"], book)
        if bet:
            at, start = utc(t["observed_at"]), utc(f["start_time"])
            rows[name] = dict(_id=name, version=lm.VERSION, tip_key=t["_id"], model_key=t["model_key"], match_key=key, stat_key=stat, stage=window((start - at).total_seconds() / 60),
                              observed_at=at, created_at=now, placed_late=now - at > lm.FRESH, match_start_time=start, bet=bet, **{n: f.get(n) for n in NAMES})
    if write and rows:
        _insert_new(db[LOCK_TIPS], list(rows.values()))
    return list(rows.values())


def lock(db, now: datetime, *, write: bool, extra: list[dict] = ()) -> list[dict]:
    """The locks that have become possible on matches still to come. extra: first bets a dry run has not stored."""
    tips = {t["_id"]: t for t in [*db[LOCK_TIPS].find({"match_start_time": {"$gt": now}}), *extra]}
    done = {r["_id"] for r in db[LOCK_FINDS].find({"_id": {"$in": sorted(tips)}}, {"_id": 1})} if tips else set()
    waiting = [t for name, t in sorted(tips.items()) if name not in done]
    if not waiting:
        return []
    readings = load_readings(db, sorted({t["match_key"] for t in waiting}), min(utc(t["observed_at"]) for t in waiting))
    rows = []
    for t in waiting:
        found = lm.find_lock(t["bet"], utc(t["observed_at"]), utc(t["match_start_time"]), readings.get((t["match_key"], t["stat_key"]), []))
        if found:
            rows.append(dict(_id=t["_id"], version=lm.VERSION, match_key=t["match_key"], stat_key=t["stat_key"], created_at=now, lock=found))
    if write and rows:
        _insert_new(db[LOCK_FINDS], rows)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db, now, write = get_database(config), datetime.now(UTC), not args.dry_run
    run = build_job_run_started_doc(job_name="place_locks", source_workflow=WORKFLOW, target_window={}, now=now)
    if write:
        bootstrap_indexes(db, plan=[row for row in build_core_index_plan() if row["collection"] in (LOCK_TIPS, LOCK_FINDS)])
    tips = place(db, now, write=write)
    locks = lock(db, now, write=write, extra=() if write else tips)
    report = dict(bets=len(tips), late=sum(t["placed_late"] for t in tips), kinds=dict(Counter(f"{t['stat_key']} {t['bet']['book']} {t['bet']['side']}" for t in tips)), locks=len(locks))
    if write:
        run.update(build_job_run_finished_update(status="succeeded", metrics=report)["$set"])
        db[JOB_RUNS].insert_one(run)
    print(json.dumps(report))
    if args.dry_run:
        found = {r["_id"]: r["lock"] for r in locks}
        for t in tips:
            b, r = t["bet"], found.get(t["_id"])
            print(f"  {t['home_team_name']} - {t['away_team_name']}, {t['stat_key']} {b['scope']} {b['side']} {b['line']} {b['book']} {b['odds']:.2f} ({100 * b['ev']:+.1f} %), {t['observed_at']:%d %b %H:%M} | "
                  + (f"låst {r['at']:%d %b %H:%M}: {r['side']} {r['line']} {r['book']} {r['odds']:.2f}, {100 * r['share']:+.1f} %" if r else f"behöver {lm.needed_odds(b['odds']):.2f}"))


if __name__ == "__main__":
    main()
