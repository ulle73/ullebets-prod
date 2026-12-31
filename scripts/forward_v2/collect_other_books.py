"""Collect other bookmakers' odds and store what 218 would have said with them. Safe to repeat.

    python scripts/forward_v2/collect_other_books.py --dry-run    make the calls, store nothing

The test of the variant, written on 26 December 2026 before the first decision:
  counts  log loss of home and away counts of shots and shots on goal together against 218 on the same capture, one value per match,
          only decisions where another book moved the market count. Read at 300, 600 and 1,000 matches.
          Passed when the variant is better by at least 2.3 times the error of the difference. Not there at 1,000 matches: rejected.
  matches which ones are read is decided in other_books.py by sha256(match_key), the odds sources' lists and their free calls, never by odds,
          bets or results. Changed on 26 December 2026 from "earliest kickoff first, only through OddsPapi", with no decision stored yet.
          Changed on 28 December 2026: a match bet365 had no shots for 18 hours before kickoff may be read until 150 minutes before. No result
          of a decision had been looked at.
  money   shown from the start, decides nothing before 300 bets.
218 decides the bets on the page whatever this says. A pass gives the variant a start date of its own.

Beside it, paper bets at bet365's own odds, over and under: the rule is in bet365_model.py and the test in report_other_books.py.
And paper bets where the two bookmakers disagree, without a forecast of ours: rule and test are in disagreement_model.py.
The same on corners with Pinnacle as the judge: pinnacle_model.py.
And goals at bet365 with Pinnacle as the judge, on the answers stored here: goals_model.py, placed by place_goal_bets.py.
And 218 at the bookmaker that pays most: best_price_model.py.
Two leagues 218 does not know, Scottish Premiership and Primeira Liga, have a model of their own for shots on target at Unibet: style_model.py.
bet365 is read once more when Unibet has been read some hours before kickoff: odds/bet365_track.py. No model reads those prices.
bet365 is also read when Unibet's goal odds have moved since its last answer: odds/goal_watch.py. No price row is stored.
For that, every match gets a first answer from bet365 up to three days ahead, in the same file. The models that read every raw answer see both.
bet365's bet builder, with every line on shots in each half, comes from a source of its own: odds/bet365_builder.py. Only team_shots_model.py reads it.
Last, a few matches are followed from up to eight days ahead, to see when bet365 puts up its lines: odds/bet365_opening.py. No price of it is stored.
Last, the leagues followed for corners only: support/corner_leagues.py. The models that compare bookmakers bet on three of
them, and corner_lines_model.py on all.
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
from ullebets_v2.ev_model import average_model, best_price_model, bet365_model, disagreement_model, other_books_model as other, pinnacle_model, style_model
from ullebets_v2.ev_model.count_bet_rules import AVERAGE, window
from ullebets_v2.ev_model.count_bets import quotes
from ullebets_v2.jobs.job_runs import build_job_run_finished_update, build_job_run_started_doc
from ullebets_v2.fixtures.live import FixtureSourceConfig
from ullebets_v2.odds import bet365_builder, bet365_opening, bet365_track, corner_leagues, goal_watch, style_leagues
from ullebets_v2.odds.book_comparison import unibet_readings
from ullebets_v2.odds.market_evidence import excluded_market
from ullebets_v2.odds.other_books import BET365, GOALS_ONLY, NOT_PLAYED, collect, open_accounts
from ullebets_v2.odds.service import load_fixture_targets_from_database, run_unibet_odds_ingest
from ullebets_v2.read_api.book_comparison import load_pairs
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.bulk import upsert_rows
from ullebets_v2.storage.collections import (
    BEST_PRICE_TIPS, BET365_TIPS, DISAGREEMENT_TIPS, FIXTURES_CANONICAL, GOAL_WATCH, JOB_RUNS, MARKET_SNAPSHOTS, OTHER_BOOK_LINKS, OTHER_BOOK_PRICES, OTHER_BOOK_TIPS,
    CORNER_COUNTS, CORNER_MATCHES, CORNER_PRICES, CORNER_SNAPSHOTS, PINNACLE_TIPS, RAW_OTHER_BOOKS, STYLE_COUNTS, STYLE_MATCHES, STYLE_SNAPSHOTS, STYLE_TIPS,
)
from ullebets_v2.storage.indexes import bootstrap_indexes, build_core_index_plan
from ullebets_v2.storage.mongo import get_database
from ullebets_v2.support.corner_leagues import Aside
from ullebets_v2.support.loaders import load_support_documents
from ullebets_v2.support.style_leagues import STYLE_LEAGUES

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


def bet365_decisions(fixtures: list[dict], model: dict, readings: list[dict], now: datetime) -> list[dict]:
    """One decision per match and statistic, on the first bet365 reading that has goal odds of the others beside it. Unibet is not needed."""
    if not average_model.current(model, now):
        raise RuntimeError("The average model is missing or too old")
    per_match, rows = {}, []
    for r in readings:
        per_match.setdefault(r["match_key"], []).append(r)
    for f in fixtures:
        mine, saved = per_match.get(f["match_key"], []), model["matches"].get(f["match_key"])
        at = [r["fetched_at"] for r in mine if r["book"] == bet365_model.BOOK and r["moment"] == "now" and now.timestamp() - other.FRESH <= r["fetched_at"].timestamp()]
        if not at or saved is None or f["start_time"] <= now:
            continue
        books, hours = fresh_books(mine, max(at).timestamp()), (f["start_time"] - max(at)).total_seconds() / 3600
        goals, source = other.goals({k: b for k, b in books.items() if k in GOALS_ONLY})
        if goals is None:
            continue
        stage = window(hours * 60)
        for stat in STATS:
            ladder = books[bet365_model.BOOK]["ladders"].get(stat)
            if not ladder or stat not in saved:
                continue
            said = bet365_model.decide(stat, ladder, saved, model["stats"][stat], goals, hours, stage)
            if said["quotes"]:
                rows.append(dict(_id=f"{bet365_model.VERSION}:{f['match_key']}:{stat}", version=bet365_model.VERSION, model_key=model["_id"], match_key=f["match_key"],
                                 stat_key=stat, stage=stage, observed_at=max(at), created_at=now, match_start_time=f["start_time"], league_key=f.get("league_key"),
                                 home_team_name=f.get("home_team_name"), away_team_name=f.get("away_team_name"), **said,
                                 goals=dict(home=goals[0], away=goals[1]), goals_from=source))
    return rows


def place_bet365(db, now: datetime, *, write: bool, extra: list[dict] = (), model=None, clock=lambda: datetime.now(UTC)) -> list[dict]:
    """Store what 218 says at bet365's odds, once per match."""
    where = {"moment": "now", "fetched_at": {"$gte": now - timedelta(seconds=other.FRESH)}}
    readings = [*db[OTHER_BOOK_PRICES].find({**where, "book": bet365_model.BOOK}, {"_id": 0}), *extra]
    waiting = {r["match_key"] for r in readings if r["book"] == bet365_model.BOOK and r["moment"] == "now"}
    waiting -= {r["match_key"] for r in db[BET365_TIPS].find({"match_key": {"$in": sorted(waiting)}}, {"match_key": 1})} if waiting else set()
    if not waiting:
        return []
    keys = {"match_key": {"$in": sorted(waiting)}}
    readings += db[OTHER_BOOK_PRICES].find({**where, **keys, "book": {"$ne": bet365_model.BOOK}}, {"_id": 0})
    readings = [{**r, "fetched_at": _utc(r["fetched_at"])} for r in readings]
    fixtures = [{**f, "start_time": _utc(f["start_time"])} for f in db[FIXTURES_CANONICAL].find(keys) if f.get("status_type") not in NOT_PLAYED]
    rows = bet365_decisions(sorted(fixtures, key=lambda f: f["match_key"]), model or latest_model(db, AVERAGE), readings, clock())
    if write and rows:
        _insert_new(db[BET365_TIPS], rows)
    return rows


def _insert_new(table, rows: list[dict]) -> None:
    try:
        table.insert_many(rows, ordered=False)
    except BulkWriteError as error:  # another run may have stored the same decision first. That one stands.
        if any(e["code"] != 11000 for e in error.details["writeErrors"]):
            raise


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
            _insert_new(db[OTHER_BOOK_TIPS], rows)
    return rows


def place_disagreement(db, now: datetime, *, write: bool, extra: list[dict] = (), tips: list[dict] = (), clock=lambda: datetime.now(UTC)) -> list[dict]:
    """Store where Unibet and bet365 disagree, once per match and statistic. extra, tips: what a dry run has read but not stored."""
    fresh = {"moment": "now", "fetched_at": {"$gte": now - disagreement_model.APART}}
    keys = {r["match_key"] for r in db[OTHER_BOOK_PRICES].find({**fresh, "book": bet365_model.BOOK}, {"match_key": 1})}
    keys = sorted(keys | {r["match_key"] for r in extra if r["book"] == bet365_model.BOOK and r["moment"] == "now"})
    if not keys:
        return []
    where, now, newest = {"match_key": {"$in": keys}}, clock(), {}
    done = {(r["match_key"], r["stat_key"]) for r in db[DISAGREEMENT_TIPS].find(where, {"match_key": 1, "stat_key": 1})}
    for pair in sorted(load_pairs(db, keys, extra, tips), key=lambda p: p["at"]):
        times = pair["at"], pair["unibet_at"]
        if pair["moment"] == "now" and (pair["match_key"], pair["stat_key"]) not in done and max(times) - min(times) <= disagreement_model.APART and now - min(times) <= disagreement_model.APART:
            newest[pair["match_key"], pair["stat_key"]] = pair
    if not newest:
        return []
    fixtures = {f["match_key"]: f for f in db[FIXTURES_CANONICAL].find(where) if f.get("status_type") not in NOT_PLAYED and _utc(f["start_time"]) > now}
    own = {(t["match_key"], t["stat_key"]): t for t in sorted([*db[OTHER_BOOK_TIPS].find(where), *tips], key=lambda t: _utc(t["observed_at"]))}
    sharp = {}
    for r in sorted([*db[OTHER_BOOK_PRICES].find({**where, "book": "pinnacle", "moment": "now", "fetched_at": {"$gte": now - timedelta(seconds=other.FRESH)}}),
                     *(r for r in extra if r["book"] == "pinnacle" and r["moment"] == "now")], key=lambda r: _utc(r["fetched_at"])):
        sharp.update({(r["match_key"], stat): ladder for stat, ladder in r["ladders"].items()})
    rows = []
    for (key, stat), pair in sorted(newest.items()):
        f = fixtures.get(key)
        if f is None:
            continue
        found, at, start = disagreement_model.options(pair["lines"]), max(pair["at"], pair["unibet_at"]), _utc(f["start_time"])
        bet = found[0] if found else None
        if bet:
            bet = dict(bet, agrees_218=disagreement_model.vote_218(bet, own.get((key, stat))), agrees_pinnacle=disagreement_model.vote_pinnacle(bet, sharp.get((key, stat), [])))
        rows.append(dict(_id=f"{disagreement_model.VERSION}:{key}:{stat}", version=disagreement_model.VERSION, match_key=key, stat_key=stat,
                         stage=window((start - at).total_seconds() / 60), observed_at=at, read_at=dict(bet365=pair["at"], unibet=pair["unibet_at"]), created_at=now,
                         match_start_time=start, league_key=f.get("league_key"), home_team_name=f.get("home_team_name"), away_team_name=f.get("away_team_name"),
                         lines=pair["lines"], options=found, bet=bet))
    if write and rows:
        _insert_new(db[DISAGREEMENT_TIPS], rows)
    return rows


def place_best_price(db, now: datetime, *, write: bool, extra: list[dict] = (), tips: list[dict] = (), model=None, clock=lambda: datetime.now(UTC)) -> list[dict]:
    """Store what 218 takes when it may choose between Unibet and bet365, once per match and statistic. extra, tips: what a dry run has read but not stored."""
    bp, book = best_price_model, bet365_model.BOOK
    fresh = {"moment": "now", "fetched_at": {"$gte": now - bp.APART}}
    mine = [{**r, "fetched_at": _utc(r["fetched_at"])} for r in [*db[OTHER_BOOK_PRICES].find({**fresh, "book": book}, {"_id": 0}), *(r for r in extra if r["book"] == book and r["moment"] == "now")]]
    if not mine:
        return []
    where, now = {"match_key": {"$in": sorted({r["match_key"] for r in mine})}}, clock()
    done = {(r["match_key"], r["stat_key"]) for r in db[BEST_PRICE_TIPS].find(where, {"match_key": 1, "stat_key": 1})}
    fixtures = {f["match_key"]: f for f in db[FIXTURES_CANONICAL].find(where) if f.get("status_type") not in NOT_PLAYED and _utc(f["start_time"]) > now}
    decided = [t for t in [*db[OTHER_BOOK_TIPS].find(where), *tips] if t["match_key"] in fixtures]
    snapshots = list(db[MARKET_SNAPSHOTS].find({**where, "period": "ALL", "snapshot_time": {"$gte": now - bp.APART}}, {"_id": 0, "raw_payload_hash": 0}))
    unibet, found = unibet_readings(decided, snapshots, excluded_market), {}
    for r in mine:
        for stat in average_model.BET_STATS:
            ladder = r["ladders"].get(stat)
            if not ladder or r["match_key"] not in fixtures or (r["match_key"], stat) in done:
                continue
            for u in unibet.get((r["match_key"], stat), []):
                times = r["fetched_at"], u["at"]
                if max(times) - min(times) <= bp.APART and now - min(times) <= bp.APART:
                    # bet365 comes from two sources: the longest ladder says most. Then the newest odds
                    rank = len(ladder), min(times)
                    if rank > found.get((r["match_key"], stat), ((0, now),))[0]:
                        found[r["match_key"], stat] = rank, times, ladder, u["rows"]
    if not found:
        return []
    model = model or latest_model(db, AVERAGE)
    if not average_model.current(model, now):
        raise RuntimeError("The average model is missing or too old")
    others = {}
    for r in [*db[OTHER_BOOK_PRICES].find({**where, "book": {"$in": list(GOALS_ONLY)}, "moment": "now", "fetched_at": {"$gte": now - timedelta(seconds=other.FRESH)}}, {"_id": 0}),
              *(r for r in extra if r["book"] in GOALS_ONLY)]:
        others.setdefault(r["match_key"], []).append({**r, "fetched_at": _utc(r["fetched_at"])})
    own = {t["match_key"]: t["base"]["goals"] for t in sorted(decided, key=lambda t: _utc(t["observed_at"])) if t["base"].get("goals")}
    rows = []
    for (key, stat), (_, times, ladder, prices) in sorted(found.items()):
        f, at, saved = fixtures[key], max(times), model["matches"].get(key)
        goals, source = other.goals(fresh_books(others.get(key, []), at.timestamp()))
        if goals is None and key in own:
            goals, source = (own[key]["home"], own[key]["away"]), "unibet"
        if goals is None or saved is None or stat not in saved:
            continue
        start = _utc(f["start_time"])
        hours = (start - at).total_seconds() / 3600
        rung = [dict(scope=scope, line=line, **price) for (scope, line), price in sorted(prices.items())]
        said = bp.decide(stat, {"unibet": rung, book: ladder}, saved, model["stats"][stat], goals, hours, window(hours * 60))
        if said["quotes"]:
            rows.append(dict(_id=f"{bp.VERSION}:{key}:{stat}", version=bp.VERSION, model_key=model["_id"], match_key=key, stat_key=stat, stage=window(hours * 60),
                             observed_at=at, read_at={book: times[0], "unibet": times[1]}, created_at=now, match_start_time=start, league_key=f.get("league_key"), league_name=f.get("league_name"),
                             home_team_key=f.get("home_team_key"), away_team_key=f.get("away_team_key"), home_team_name=f.get("home_team_name"), away_team_name=f.get("away_team_name"),
                             **said, goals=dict(home=goals[0], away=goals[1]), goals_from=source))
    if write and rows:
        _insert_new(db[BEST_PRICE_TIPS], rows)
    return rows


def place_pinnacle(db, now: datetime, *, write: bool, extra: list[dict] = (), tips: list[dict] = (), read=None, support: dict | None = None,
                   clock=lambda: datetime.now(UTC)) -> list[dict]:
    """Store the first bet Pinnacle finds at Unibet and at bet365 in a match, and once that they were compared without one.

    read: read_unibet, for the matches Unibet has not been compared on. Without it only stored odds are used."""
    pm, apart = pinnacle_model, pinnacle_model.APART
    fresh = {"$gte": now - apart}
    readings = [{**r, "fetched_at": _utc(r["fetched_at"])} for r in [*db[OTHER_BOOK_PRICES].find({"book": {"$in": [pm.JUDGE, bet365_model.BOOK]}, "moment": {"$in": ["now", "late"]}, "fetched_at": fresh}), *extra]
                if r["ladders"].get(pm.STAT) and r["moment"] in ("now", "late")]
    judge = {r["match_key"]: r for r in sorted(readings, key=lambda r: r["fetched_at"]) if r["book"] == pm.JUDGE}
    if not judge:
        return []
    now, where = clock(), {"match_key": {"$in": sorted(judge)}}
    coming = {f["match_key"]: f for f in db[FIXTURES_CANONICAL].find(where) if f.get("status_type") not in NOT_PLAYED and pm.AHEAD[0] <= _utc(f["start_time"]) - now <= pm.AHEAD[1]}
    if not coming:
        return []
    where = {"match_key": {"$in": sorted(coming)}}
    done = {r["_id"] for r in db[PINNACLE_TIPS].find(where, {"_id": 1})}
    decided = sorted([*db[OTHER_BOOK_TIPS].find({**where, "stat_key": pm.STAT}), *(t for t in tips if t["stat_key"] == pm.STAT and t["match_key"] in coming)], key=lambda t: _utc(t["observed_at"]))
    snapshots = list(db[MARKET_SNAPSHOTS].find({**where, "period": "ALL", "stat_key": pm.STAT, "snapshot_time": fresh}, {"_id": 0, "raw_payload_hash": 0}))
    if read:
        have = {r["match_key"] for r in [*snapshots, *(t for t in decided if now - _utc(t["observed_at"]) <= apart)]}
        due = [t for t in load_fixture_targets_from_database(database=db, max_days_ahead=2, reference_time=now, forward_only=True)
               if (f := coming.get(t["match_key"])) and _utc(f["start_time"]) - now > pm.DAY_BEFORE and t["match_key"] not in have
               and not {f"{pm.VERSION}:{t['match_key']}:unibet", f"{pm.VERSION}:{t['match_key']}:unibet:seen"} & done]
        if due:
            found, _, raw = read(due, support, now)
            snapshots, now = snapshots + [r for r in found if r["stat_key"] == pm.STAT], clock()
            if write and raw:
                upsert_rows(db[RAW_OTHER_BOOKS], raw, key_fields=("raw_key",), insert_only=True)
    unibet = unibet_readings(decided, snapshots, excluded_market)
    seen = [(key, "unibet", u["at"], u["rows"]) for (key, _), found in unibet.items() for u in found]
    seen += [(r["match_key"], bet365_model.BOOK, r["fetched_at"], {(q["scope"], float(q["line"])): q for q in r["ladders"][pm.STAT]}) for r in readings if r["book"] == bet365_model.BOOK and r["match_key"] in coming]
    own, newest = {t["match_key"]: t for t in decided}, {}
    for key, book, at, prices in sorted(seen, key=lambda s: s[2]):
        sharp = judge[key]
        times = at, sharp["fetched_at"]
        if f"{pm.VERSION}:{key}:{book}" not in done and max(times) <= now and now - min(times) <= apart and (found := pm.lines(book, prices, sharp["ladders"][pm.STAT])):
            newest[key, book] = at, found
    rows = []
    for (key, book), (at, found) in sorted(newest.items()):
        f, options, observed = coming[key], pm.options(book, found), max(at, judge[key]["fetched_at"])
        start, name = _utc(f["start_time"]), book if options else f"{book}:seen"
        if f"{pm.VERSION}:{key}:{name}" in done:
            continue
        # The version names the bookmaker, so that the grading never takes two decisions on a match for one.
        rows.append(dict(_id=f"{pm.VERSION}:{key}:{name}", version=f"{pm.VERSION}_{name}", match_key=key, stat_key=pm.STAT, book=book, stage=window((start - observed).total_seconds() / 60),
                         observed_at=observed, read_at={book: at, pm.JUDGE: judge[key]["fetched_at"]}, created_at=now, match_start_time=start, league_key=f.get("league_key"),
                         home_team_name=f.get("home_team_name"), away_team_name=f.get("away_team_name"), lines=found, options=options,
                         bet=dict(options[0], agrees_218=disagreement_model.vote_218(options[0], own.get(key))) if options else None))
    if write and rows:
        _insert_new(db[PINNACLE_TIPS], rows)
    return rows


def corners_aside(db, now: datetime, env: dict, keys: list[str], *, read=read_unibet, clock=lambda: datetime.now(UTC)) -> dict:
    """The leagues followed for corners only, through the same rules as the others. Everything read is stored first, so it has no dry run."""
    fixtures = FixtureSourceConfig.from_env(env)
    report = dict(matches=corner_leagues.read_matches(db, now, fixtures),
                  pinnacle=corner_leagues.read_pinnacle(db, now), bet365=corner_leagues.read_bet365(db, now, open_accounts(db, BET365, keys, now, clock=clock)))
    report["lines"] = corner_leagues.read_lines(db, clock(), open_accounts(db, BET365, keys, clock(), clock=clock))
    report["unibet"] = corner_leagues.read_unibet(db, clock(), read)
    for name, place_there in (("disagreement", place_disagreement), ("pinnacle_judge", place_pinnacle)):
        tips = place_there(Aside(db), clock(), write=True, clock=clock)
        report[name] = dict(decisions=len(tips), bets=dict(Counter(f"{t['league_key']} {t['bet']['book']} {t['bet']['side']}" for t in tips if t["bet"])))
    report["counts"] = corner_leagues.read_counts(db, clock(), EnrichmentSourceConfig.from_env(env), fixtures)  # last, since it is slow and can wait
    return report


def style_decisions(matches: list[dict], found: dict, results: dict, now: datetime) -> tuple[list[dict], dict]:
    """The decisions on one reading of Unibet, and how many matches had to wait or could not be judged. results: league -> the season's file, as read."""
    sm, rows, skipped = style_model, [], Counter()
    prices = quotes(found["rows"], {m["match_key"]: m["start_time"] for m in matches})
    for m in matches:
        mine = prices[(prices.match_key == m["match_key"]) & (prices.period == "ALL") & prices.ladder_ok] if len(prices) else prices
        observed = datetime.fromtimestamp(float(mine["observed"].max()), UTC) if len(mine) else now
        left, played = m["start_time"] - observed, results[m["league_key"]]
        if not sm.ready(set(mine.scope) if len(mine) else set(), left):
            skipped["waiting_for_lines"] += 1
            continue
        home, away = (STYLE_LEAGUES[m["league_key"]].team(m[f"{side}_team_name"]) for side in ("home", "away"))
        goals, why = found["goals"].get(m["match_key"]), sm.missing(home, away, played["matches"], m["start_time"])
        if why is None and goals is None:
            why = "no_goal_odds"
        if why:  # may be there next time, so nothing is decided
            skipped[why] += 1
            continue
        day = m["start_time"].date()
        expected = sm.forecast(sm.follow(m["league_key"], played["matches"], day), home, away, goals)
        said = sm.decide(mine[["scope", "line", "over"]].to_dict("records"), expected)
        if not said["quotes"]:
            skipped[said["reason"]] += 1
            continue
        rows.append(dict(_id=f"{sm.VERSION}:{m['match_key']}:{sm.STAT}", version=sm.VERSION, match_key=m["match_key"], stat_key=sm.STAT, stage=window(left.total_seconds() / 60),
                         observed_at=observed, created_at=now, match_start_time=m["start_time"], league_key=m["league_key"], league_name=m["league_name"],
                         home_team_name=m["home_team_name"], away_team_name=m["away_team_name"], **said, expected=expected, goals=dict(home=goals[0], away=goals[1]),
                         results=dict(sha256=played["sha256"], until=max(x["day"] for x in played["matches"] if x["day"] < day).isoformat())))
    return rows, dict(skipped)


def place_style(db, now: datetime, *, write: bool, extra: list[dict] = (), read=read_unibet, get=style_leagues.download, transport=None, clock=lambda: datetime.now(UTC)) -> tuple[list[dict], dict]:
    """Store what the model for the two leagues says, once per match. extra: matches a dry run has read but not stored."""
    matches = [m for m in style_leagues.waiting(db, style_leagues.coming(db, now, extra=extra)) if m["start_time"] - now >= style_model.AHEAD[1]]
    if not matches:
        return [], dict(matches=0)
    found = style_leagues.read_unibet(db, now, matches, read, store=write, transport=transport)
    with_lines = {r["match_key"] for r in found["rows"]}
    judged = [m for m in matches if m["match_key"] in with_lines]
    results = {league: style_leagues.read_results(db, league, now, store=write, get=get) for league in sorted({m["league_key"] for m in judged})}
    rows, skipped = style_decisions(judged, found, results, clock())
    rows = [r for r in rows if r["match_start_time"] > clock()]
    if write and rows:
        _insert_new(db[STYLE_TIPS], rows)
    return rows, dict(matches=len(matches), paired=found["paired"], with_lines=len(judged), skipped=skipped)


def style_aside(db, now: datetime, env: dict, *, write: bool, read=read_unibet, clock=lambda: datetime.now(UTC)) -> dict:
    """The two leagues of style_model.py, from matches to counts."""
    fixtures = FixtureSourceConfig.from_env(env)
    new, report = style_leagues.read_matches(db, now, fixtures, store=write)
    rows, seen = place_style(db, clock(), write=write, extra=() if write else new, read=read, clock=clock)
    report = dict(read=report, **seen, decisions=len(rows), bets=dict(Counter(f"{t['league_key']} {t['bet']['scope']}" for t in rows if t["bet"])))
    if write:
        report["closing"] = style_leagues.read_closing(db, clock(), read)
        report["counts"] = style_leagues.read_counts(db, clock(), EnrichmentSourceConfig.from_env(env), fixtures)  # last, since it is slow and can wait
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    env = {**load_dotenv_map(config.env_file), **{k: v for k, v in os.environ.items() if v}}
    keys = EnrichmentSourceConfig.from_env(env).rapidapi_keys
    # The account with the odds subscriptions. Only its place in the list is given, never the key.
    first = int(os.environ.get("OTHER_BOOKS_KEY") or 1)
    keys = list(keys[first:first + 1]) + [k for i, k in enumerate(keys) if i != first]
    db, now, write = get_database(config), datetime.now(UTC), not args.dry_run
    run = build_job_run_started_doc(job_name="collect_other_books", source_workflow=WORKFLOW, target_window={}, now=now)
    if write:
        mine = (RAW_OTHER_BOOKS, OTHER_BOOK_LINKS, OTHER_BOOK_PRICES, OTHER_BOOK_TIPS, BET365_TIPS, DISAGREEMENT_TIPS, PINNACLE_TIPS, BEST_PRICE_TIPS,
                CORNER_MATCHES, CORNER_PRICES, CORNER_SNAPSHOTS, CORNER_COUNTS, STYLE_MATCHES, STYLE_SNAPSHOTS, STYLE_COUNTS, STYLE_TIPS, GOAL_WATCH)
        bootstrap_indexes(db, plan=[row for row in build_core_index_plan() if row["collection"] in mine])
    report, prices = collect(db, keys, now, write=write, also=corner_leagues.pinnacle_leagues(db, now))
    at_bet365 = place_bet365(db, datetime.now(UTC), write=write, extra=prices)
    report["bet365"] = dict(decisions=len(at_bet365), bets=dict(Counter(f"{t['stat_key']} {t['bet']['side']}" for t in at_bet365 if t["bet"])))
    support = load_support_documents(leagues_path=config.default_leagues_path(), league_urls_path=config.default_league_urls_path())
    tips = place(db, datetime.now(UTC), support, write=write, extra=prices)
    report["decisions"] = dict(total=len(tips), by_stat=dict(Counter(t["stat_key"] for t in tips)), bets=sum(t["bet"] is not None for t in tips),
                               bets_218=sum(t["base"]["bet"] is not None for t in tips), market_moved=sum(t["market_moved"] for t in tips))
    apart = place_disagreement(db, datetime.now(UTC), write=write, extra=() if write else prices, tips=() if write else tips)
    report["disagreement"] = dict(decisions=len(apart), bets=dict(Counter(f"{t['stat_key']} {t['bet']['book']} {t['bet']['side']}" for t in apart if t["bet"])))
    judged = place_pinnacle(db, datetime.now(UTC), write=write, extra=() if write else prices, tips=() if write else tips, read=read_unibet, support=support)
    report["pinnacle"] = dict(decisions=len(judged), bets=dict(Counter(f"{t['bet']['book']} {t['bet']['side']}" for t in judged if t["bet"])))
    highest = place_best_price(db, datetime.now(UTC), write=write, extra=() if write else prices, tips=() if write else tips)
    report["best_price"] = dict(decisions=len(highest), bets=dict(Counter(f"{t['stat_key']} {t['bet']['book']} {t['bet']['side']}" for t in highest if t["bet"])))
    problem = None
    if write:
        try:
            report["bet365_builder"] = bet365_builder.follow(db, keys, datetime.now(UTC))
        except Exception as error:  # a source of its own that no bet waits for. The run still ends in red below
            problem, report["bet365_builder"] = error, dict(failed=type(error).__name__)
        try:
            report["bet365_track"] = bet365_track.track(db, keys, datetime.now(UTC), bet365_track.FURTHER)
        except Exception as error:  # nothing else depends on it. The run still ends in red below
            problem, report["bet365_track"] = error, dict(failed=type(error).__name__)
        try:
            report["corner_leagues"] = corners_aside(db, datetime.now(UTC), env, keys)
        except Exception as error:  # the ordinary leagues are done and stored. The run still ends in red below
            problem, report["corner_leagues"] = error, dict(failed=type(error).__name__)
        try:
            report["style_leagues"] = style_aside(db, datetime.now(UTC), env, write=True)
        except Exception as error:  # as above
            problem, report["style_leagues"] = error, dict(failed=type(error).__name__)
        try:
            report["goal_watch"] = goal_watch.follow(db, keys, datetime.now(UTC), {x["league_key"]: x["unibet_base_url"] for x in support["leagues"] if x.get("unibet_base_url")})
        except Exception as error:  # as above. Before the search for opening odds, which takes what calls are left
            problem, report["goal_watch"] = error, dict(failed=type(error).__name__)
        try:
            report["bet365_opening"] = bet365_opening.follow(db, keys, datetime.now(UTC))
        except Exception as error:  # a measurement only, read last so that nothing waits for it
            problem, report["bet365_opening"] = error, dict(failed=type(error).__name__)
        run.update(build_job_run_finished_update(status="succeeded", metrics=report)["$set"])
        db[JOB_RUNS].insert_one(run)
    else:
        report["style_leagues"] = style_aside(db, datetime.now(UTC), env, write=False)
    print(json.dumps(report))
    if problem:
        raise problem


if __name__ == "__main__":
    main()
