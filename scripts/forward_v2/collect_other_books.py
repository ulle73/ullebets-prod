"""Collect other bookmakers' odds and store what 218 would have said with them. Safe to repeat.

    python scripts/forward_v2/collect_other_books.py --dry-run    make the calls, store nothing

The test of the variant, written on 26 December 2026 before the first decision:
  counts  log loss of home and away counts of shots and shots on goal together against 218 on the same capture, one value per match,
          only decisions where another book moved the market count. Read at 300, 600 and 1,000 matches.
          Passed when the variant is better by at least 2.3 times the error of the difference. Not there at 1,000 matches: rejected.
  matches which ones are read is decided in other_books.py by sha256(match_key), the odds sources' lists and their free calls, never by odds,
          bets or results. Changed on 26 December 2026 from "earliest kickoff first, only through OddsPapi", with no decision stored yet.
  money   shown from the start, decides nothing before 300 bets.
218 decides the bets on the page whatever this says. A pass gives the variant a start date of its own.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import UTC, datetime, timedelta
import json
import os
from pathlib import Path
import sys
import zlib

import numpy as np
from pymongo.errors import BulkWriteError

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from scripts.forward_v2.place_count_bets import latest_model
from ullebets_v2.checkpoints.service import build_market_snapshot_docs
from ullebets_v2.config import V2Config, load_dotenv_map
from ullebets_v2.enrichment.live import EnrichmentSourceConfig
from ullebets_v2.ev_model import average_model, other_books_model as other
from ullebets_v2.ev_model.count_bet_rules import AVERAGE, window
from ullebets_v2.ev_model.count_bets import quotes
from ullebets_v2.jobs.job_runs import build_job_run_finished_update, build_job_run_started_doc
from ullebets_v2.odds.other_books import GOALS_ONLY, collect
from ullebets_v2.odds.service import load_fixture_targets_from_database, run_unibet_odds_ingest
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.bulk import upsert_rows
from ullebets_v2.storage.collections import (
    JOB_RUNS, OTHER_BOOK_LINKS, OTHER_BOOK_PRICES, OTHER_BOOK_TIPS, RAW_OTHER_BOOKS,
)
from ullebets_v2.storage.indexes import bootstrap_indexes, build_core_index_plan
from ullebets_v2.storage.mongo import get_database
from ullebets_v2.support.loaders import load_support_documents

WORKFLOW = "collect-other-books.yml"
STATS = ("cornerKicks", "shotsOnGoal", "totalShots")


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def fresh_books(rows: list[dict], observed: float) -> dict:
    """The newest reading of every book made before the decision and not older than FRESH. """
    books = {}
    for row in sorted(rows, key=lambda r: r["fetched_at"]):
        if row["moment"] == "now" and observed - other.FRESH <= row["fetched_at"].timestamp() <= observed + 60:
            book = books.setdefault(row["book"], dict(three={}, totals=[], ladders={}))
            if row["three"] and row["totals"]:
                book.update(three=row["three"], totals=[tuple(t) for t in row["totals"]])
            for stat, ladder in row["ladders"].items():  # bet365 comes from two sources: the longest ladder says most
                if len(ladder) >= len(book["ladders"].get(stat, [])):
                    book["ladders"][stat] = ladder
    return books


def decisions(prices, fixtures: list[dict], model: dict, readings: list[dict], earlier: list[dict], existing: set, now: datetime, goals) -> list[dict]:
    """One decision per match, statistic and time window, on the first Unibet capture that follows a reading of a shot or corner ladder."""
    if not average_model.current(model, now):
        raise RuntimeError("The average model is missing or too old")
    info, level, per_match, rows = {f["match_key"]: f for f in fixtures}, other.usual(earlier), {}, []
    for r in readings:
        per_match.setdefault(r["match_key"], []).append(r)
    if prices.empty:
        return []
    usable = prices[(prices.period == "ALL") & prices.ladder_ok & prices["observed"].le(now.timestamp()) & prices["observed"].le(prices.start - 300) & prices.start.gt(now.timestamp())]
    for (match, stat, observed), capture in usable.groupby(["match_key", "stat", "observed"]):  # sorted, so the earliest capture of a window wins
        saved, hours = model["matches"].get(match), float(capture.minutes_before.iloc[0]) / 60
        name = f"{other.VERSION}:{match}:{stat}:{window(hours * 60)}"
        books = {k: b for k, b in fresh_books(per_match.get(match, []), observed).items() if k != "unibet"}
        if saved is None or name in existing or not any(b["ladders"].get(stat) for b in books.values()):
            continue
        lines = [{k: None if isinstance(v, float) and np.isnan(v) else v for k, v in r.items()} for r in capture[["scope", "line", "over", "under"]].to_dict("records")]
        own, learned, stage = goals(match, observed), model["stats"][stat], "last" if window(hours * 60) == "last" else "first"
        f = info[match]
        base = average_model.decide(stat, lines, saved, learned, own, hours, stage)
        rows.append(dict(_id=name, version=other.VERSION, model_key=model["_id"], match_key=match, stat_key=stat, stage=window(hours * 60),
                         observed_at=datetime.fromtimestamp(observed, UTC), created_at=now, match_start_time=f["start_time"], league_key=f.get("league_key"),
                         home_team_name=f.get("home_team_name"), away_team_name=f.get("away_team_name"),
                         **other.decide(stat, lines, saved, learned, own, hours, stage, books, level),
                         base=dict(quotes=base["quotes"], bet=base["bet"], goals=base["goals"]), compared=other.compare(stat, lines, books, learned)))
        existing = existing | {name}
    return rows


def read_unibet(targets: list[dict], support: dict, now: datetime, transport=None) -> tuple[list[dict], dict, list[dict]]:
    """Swedish Unibet at the same moment as the others: price rows, expected goals per match, and the raw answers."""
    due = [{**row, "checkpoint_key": "OTHER_BOOKS", "checkpoint_snapshot_type": "other_books"} for row in targets]
    found = run_unibet_odds_ingest(targets=due, support_docs=support, source_workflow=WORKFLOW, dry_run=True, transport=transport, fetched_at=now,
                                   return_documents=True)["documents"]
    rows = build_market_snapshot_docs(due_targets=due, market_offer_docs=found["market_offer_docs"], snapshot_time=now, source_workflow=WORKFLOW)
    raw = [r for r in found["raw_docs"] if r["payload_kind"] == "event_odds"]
    goals = {r["match_key"]: average_model.goals_from_payload((r["payload"] or {}).get("betOffers")) for r in raw}
    return rows, goals, [dict(raw_key=f"unibet_se|{r['raw_key']}", source="unibet_se", kind="before", match_key=r["match_key"], fetched_at=r["fetched_at"],
                              payload=zlib.compress(json.dumps(r["payload"], ensure_ascii=False).encode(), 9), sha256=r["payload_hash"], quota={}) for r in raw]


def place(db, now: datetime, support: dict, *, write: bool, extra: list[dict] = (), model=None, read=read_unibet, clock=lambda: datetime.now(UTC)) -> list[dict]:
    """Read Unibet for every match with a fresh reading of the others and no decision yet, and store what 218 and the variant say."""
    targets = {t["match_key"]: t for t in load_fixture_targets_from_database(database=db, max_days_ahead=2, reference_time=now, forward_only=True)}
    recent = {"match_key": {"$in": list(targets)}, "moment": "now", "source": {"$nin": list(GOALS_ONLY)}, "fetched_at": {"$gte": now - timedelta(seconds=other.FRESH)}}
    readings = [*(db[OTHER_BOOK_PRICES].find(recent, {"_id": 0}) if targets else []), *extra]
    waiting = {r["match_key"] for r in readings if r["moment"] == "now" and r["source"] not in GOALS_ONLY} & set(targets)
    waiting -= {r["match_key"] for r in db[OTHER_BOOK_TIPS].find({"match_key": {"$in": sorted(waiting)}}, {"match_key": 1})} if waiting else set()
    if not waiting:
        return []
    where = {"match_key": {"$in": sorted(waiting)}}
    readings += db[OTHER_BOOK_PRICES].find({**where, "source": {"$in": list(GOALS_ONLY)}, "moment": "now", "fetched_at": {"$gte": now - timedelta(seconds=other.FRESH)}}, {"_id": 0})
    snapshots, goals, raw = read([targets[k] for k in sorted(waiting)], support, now)
    fixtures = [{**targets[k], "start_time": _utc(targets[k]["start_time"])} for k in sorted(waiting)]
    prices = quotes([r for r in snapshots if r["stat_key"] in STATS], {f["match_key"]: f["start_time"] for f in fixtures})
    earlier = list(db[OTHER_BOOK_TIPS].find({"match_start_time": {"$gte": now - timedelta(days=60)}}, {"match_key": 1, "stat_key": 1, "markets": 1}))
    rows = decisions(prices, fixtures, model or latest_model(db, AVERAGE), readings, earlier, set(), clock(), lambda match, _: goals.get(match))
    rows = [r for r in rows if r["match_start_time"] > clock()]  # never a decision for a match that has started
    if write:
        if raw:
            upsert_rows(db[RAW_OTHER_BOOKS], raw, key_fields=("raw_key",), insert_only=True)
        if rows:
            try:
                db[OTHER_BOOK_TIPS].insert_many(rows, ordered=False)
            except BulkWriteError as error:  # another run may have stored the same decision first. That one stands.
                if any(e["code"] != 11000 for e in error.details["writeErrors"]):
                    raise
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    keys = EnrichmentSourceConfig.from_env({**load_dotenv_map(config.env_file), **{k: v for k, v in os.environ.items() if v}}).rapidapi_keys
    # The account with the odds subscriptions. Only its place in the list is given, never the key.
    first = int(os.environ.get("OTHER_BOOKS_KEY") or 1)
    keys = list(keys[first:first + 1]) + [k for i, k in enumerate(keys) if i != first]
    db, now, write = get_database(config), datetime.now(UTC), not args.dry_run
    run = build_job_run_started_doc(job_name="collect_other_books", source_workflow=WORKFLOW, target_window={}, now=now)
    if write:
        mine = (RAW_OTHER_BOOKS, OTHER_BOOK_LINKS, OTHER_BOOK_PRICES, OTHER_BOOK_TIPS)
        bootstrap_indexes(db, plan=[row for row in build_core_index_plan() if row["collection"] in mine])
    report, prices = collect(db, keys, now, write=write)
    support = load_support_documents(leagues_path=config.default_leagues_path(), league_urls_path=config.default_league_urls_path())
    tips = place(db, datetime.now(UTC), support, write=write, extra=prices)
    report["decisions"] = dict(total=len(tips), by_stat=dict(Counter(t["stat_key"] for t in tips)), bets=sum(t["bet"] is not None for t in tips),
                               bets_218=sum(t["base"]["bet"] is not None for t in tips), market_moved=sum(t["market_moved"] for t in tips))
    if write:
        run.update(build_job_run_finished_update(status="succeeded", metrics=report)["$set"])
        db[JOB_RUNS].insert_one(run)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
