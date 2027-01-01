"""136. Grade stored decisions once a match has a result and full statistics."""
from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from ullebets_v2.config import V2Config
from ullebets_v2.ev_model.bet365_model import on_our_line
from ullebets_v2.ev_model.count_bet_rules import AVERAGE, LAST, closing_odds, final_decisions, grade
from ullebets_v2.ev_model.standing_line_model import unibet_says
from ullebets_v2.ev_model.lock_model import find_lock, profit as profit_of, worth
from ullebets_v2.odds import daily_bets, goal_bets
from ullebets_v2.odds.book_comparison import STATS as COMPARED, utc
from ullebets_v2.odds.lock_readings import load_readings
from ullebets_v2.odds.market_evidence import excluded_market
from ullebets_v2.odds.other_books import LATE
from ullebets_v2.read_api.book_comparison import load_pairs
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.settlement.common import (
    build_result_lookup, build_stat_scope_lookup, build_stats_lookup, resolve_actual_context,
)
from ullebets_v2.storage.collections import (
    BEST_PRICE_RESULTS, BEST_PRICE_TIPS, BET365_RESULTS, BET365_TIPS, BOOK_COMPARISONS, CONDITIONS_RESULTS, CONDITIONS_TIPS, COUNT_MODELS, COUNT_RESULTS, COUNT_TIPS, DISAGREEMENT_RESULTS, DISAGREEMENT_TIPS, LINEUP_RESULTS, LINEUP_TIPS, LOCK_FINDS, LOCK_RESULTS, LOCK_TIPS, MARKET_SNAPSHOTS, MATCH_RESULTS_CANONICAL, MATCH_STATS_CANONICAL,
    OTHER_BOOK_LINKS, OTHER_BOOK_PRICES, PINNACLE_RESULTS, PINNACLE_TIPS, STANDING_RESULTS, STANDING_TIPS, STYLE_RESULTS, STYLE_TIPS,
    TIPSTER_RESULTS, TIPSTER_TIPS,
)
from ullebets_v2.storage.mongo import get_database
from ullebets_v2.support import style_leagues
from ullebets_v2.support.corner_leagues import Aside


def results(tips, match_results, stats, now, snapshots=()):
    """One result per final decision, with the actual count for every stored scope."""
    lookup = dict(result_lookup=build_result_lookup(match_results), stats_lookup=build_stats_lookup(stats),
                  stat_scope_lookup=build_stat_scope_lookup(stats))
    graded = []
    for tip in final_decisions(tips):
        context = resolve_actual_context(row=dict(match_key=tip["match_key"], stat_key=tip["stat_key"], period="ALL", scope="all"), **lookup)
        home, away, total = (context[k] for k in ("home_value", "away_value", "actual_value"))
        if context["actual_resolution_status"] != "resolved" or home is None or away is None or home + away != total:
            continue
        counts = dict(home=home, away=away, all=total)
        bet, closing_tip = tip.get("bet"), tip.get("closing_tip")
        graded.append(dict(_id=tip["_id"], version=tip["version"], match_key=tip["match_key"], stat_key=tip["stat_key"], stage=tip["stage"],
                           counts=counts, settled_at=now, closing_odds=closing_odds(tip, snapshots, excluded_market),
                           closing_tip=dict(closing_odds=closing_odds(tip, snapshots, excluded_market, "closing_tip"),
                                            profit=grade(closing_tip, counts[closing_tip["scope"]])["profit"]) if closing_tip else None,
                           **(grade(bet, counts[bet["scope"]]) if bet else dict(actual=None, won=None, profit=None))))
    return graded


def settle(db, now, *, dry_run):
    window = {"match_start_time": {"$gte": now - timedelta(days=45), "$lte": now - timedelta(hours=3)}}
    tips = list(db[COUNT_TIPS].find(window, {"quotes": 0}))
    done = set()
    for i in range(0, len(tips), 200):
        done |= {r["_id"] for r in db[COUNT_RESULTS].find({"_id": {"$in": [t["_id"] for t in tips[i:i + 200]]}}, {"_id": 1})}
    waiting = [t for t in final_decisions(tips) if t["_id"] not in done]
    keys = sorted({t["match_key"] for t in waiting})
    matches, stats, snapshots = [], [], []
    early = {t["match_key"]: t["match_start_time"] for t in waiting if t["stage"] != "last" and (t.get("bet") or t.get("closing_tip"))}
    for key, start in early.items():
        snapshots += db[MARKET_SNAPSHOTS].find({"match_key": key, "period": "ALL", "snapshot_time": {
            "$gte": start - timedelta(minutes=LAST[1]), "$lte": start - timedelta(minutes=LAST[0])}}, {"_id": 0})
    for i in range(0, len(keys), 50):
        where = {"match_key": {"$in": keys[i:i + 50]}}
        matches += db[MATCH_RESULTS_CANONICAL].find(where, {"_id": 0})
        stats += db[MATCH_STATS_CANONICAL].find({**where, "period": "ALL", "stat_key": {"$in": sorted({t["stat_key"] for t in waiting})}}, {"_id": 0})
    graded = results(waiting, matches, stats, now, snapshots)
    if graded and not dry_run:
        for row in graded:
            db[COUNT_RESULTS].update_one({"_id": row["_id"]}, {"$setOnInsert": {k: v for k, v in row.items() if k != "_id"}}, upsert=True)
    return dict(waiting=len(waiting), graded=len(graded), bets=sum(r["won"] is not None for r in graded), dry_run=dry_run)


def last_reading(tip, readings):
    """bet365's last odds on the statistic of a bet, read after the bet was placed and at most 150 minutes before kickoff.

    Whatever the reading was taken for: "late" is read once, "track" beside every reading of Unibet, down to ten minutes before. Written on
    29 December 2026, when no bet at bet365 had been graded. The last reading with the statistic decides alone.
    When its line has moved the older price is no longer what bet365 thinks. Then there is no last price, and what the new line says about
    ours is stored beside it, see on_our_line in ev_model/bet365_model.py."""
    stat, start = tip["stat_key"], utc(tip["match_start_time"])
    known = [r for r in readings if r["match_key"] == tip["match_key"] and (r.get("ladders") or {}).get(stat)
             and utc(tip["observed_at"]) < utc(r["fetched_at"]) and timedelta(0) < start - utc(r["fetched_at"]) <= LATE[1]]
    return max(known, key=lambda r: utc(r["fetched_at"]))["ladders"][stat] if known else []


def closing_at_bet365(tip, readings, learned):
    """The last price of the bet, or what the line it was moved to says. learned: 218's stored statistics, for the spread."""
    bet, rows = tip["bet"], last_reading(tip, readings)
    same = next((r for r in rows if (r["scope"], r["line"]) == (bet["scope"], bet["line"])), None)
    if same:
        return dict(closing_odds=same.get(bet["side"]))
    moved = on_our_line(bet, rows, learned[tip["stat_key"]]) if tip["stat_key"] in learned else None
    return dict(closing_odds=None, **({"closing_moved": moved} if moved else {}))


BEFORE_KICKOFF = ("late", "track")  # what bet365's readings close to kickoff are stored as
LAST_ASIDE = (5, 150)  # minutes before kickoff. The leagues followed for corners are read less often, as bet365 always is


def settle_bet365(db, now, *, dry_run, source=BET365_TIPS, target=BET365_RESULTS, last_minutes=LAST):
    """The paper bets at bet365, in a collection of their own so that they never enter the figures of 218 at Unibet.

    source, target: the bets where the bookmakers disagree are graded the same way. Those say at which bookmaker they were made."""
    tips = list(db[source].find({"match_start_time": {"$gte": now - timedelta(days=45), "$lte": now - timedelta(hours=3)}}, {"quotes": 0}))
    done, graded = set(), []
    for i in range(0, len(tips), 200):
        done |= {r["_id"] for r in db[target].find({"_id": {"$in": [t["_id"] for t in tips[i:i + 200]]}}, {"_id": 1})}
    waiting = [t for t in tips if t["_id"] not in done]
    keys = sorted({t["match_key"] for t in waiting})
    model = db[COUNT_MODELS].find_one({"_id": {"$gte": f"{AVERAGE}:", "$lt": f"{AVERAGE};"}}, {"stats": 1}, sort=[("_id", -1)]) if waiting else None
    learned = model["stats"] if model else {}
    for i in range(0, len(keys), 50):
        where, part = {"match_key": {"$in": keys[i:i + 50]}}, [t for t in waiting if t["match_key"] in keys[i:i + 50]]
        late = list(db[OTHER_BOOK_PRICES].find({**where, "book": "bet365", "moment": {"$in": list(BEFORE_KICKOFF)}}, {"_id": 0}))
        found = results(part, list(db[MATCH_RESULTS_CANONICAL].find(where, {"_id": 0})),
                        list(db[MATCH_STATS_CANONICAL].find({**where, "period": "ALL", "stat_key": {"$in": sorted({t["stat_key"] for t in part})}}, {"_id": 0})), now)
        by_id = {t["_id"]: t for t in part}
        for r in found:
            tip = by_id[r["_id"]]
            bet, start = tip.get("bet"), tip["match_start_time"]
            at_unibet = lambda asked: closing_odds(asked, list(db[MARKET_SNAPSHOTS].find({"match_key": r["match_key"], "period": "ALL", "snapshot_time": {
                "$gte": start - timedelta(minutes=last_minutes[1]), "$lte": start - timedelta(minutes=last_minutes[0])}}, {"_id": 0})), excluded_market, within=last_minutes)  # noqa: E731
            if source == STANDING_TIPS and bet:
                # Its own last odds are the line that stood still, so Unibet's are asked. Even for a bet in the last half hour.
                last = dict(closing_odds=None, unibet_says=unibet_says(tip["stat_key"], bet, at_unibet(dict(tip, stage="first", bet=dict(bet, side="over")))))
            elif bet and bet.get("book") == "unibet":
                last = dict(closing_odds=at_unibet(tip))
            else:
                last = closing_at_bet365(tip, late, learned) if bet else dict(closing_odds=None)
            graded.append({**r, **last})
    if not dry_run:
        for row in graded:
            db[target].update_one({"_id": row["_id"]}, {"$setOnInsert": {k: v for k, v in row.items() if k != "_id"}}, upsert=True)
    return dict(waiting=len(waiting), graded=len(graded), bets=sum(r["won"] is not None for r in graded), dry_run=dry_run)


def settle_locks(db, now, *, dry_run):
    """Every first bet of the lock model, with its lock if one was found before kickoff. A lock already stored stands."""
    tips = {t["_id"]: t for t in db[LOCK_TIPS].find({"match_start_time": {"$gte": now - timedelta(days=45), "$lte": now - timedelta(hours=3)}})}
    names, done, graded = sorted(tips), set(), []
    for i in range(0, len(names), 200):
        done |= {r["_id"] for r in db[LOCK_RESULTS].find({"_id": {"$in": names[i:i + 200]}}, {"_id": 1})}
    waiting = [tips[name] for name in names if name not in done]
    keys = sorted({t["match_key"] for t in waiting})
    for i in range(0, len(keys), 25):
        where, part = {"match_key": {"$in": keys[i:i + 25]}}, [t for t in waiting if t["match_key"] in keys[i:i + 25]]
        found = results(part, list(db[MATCH_RESULTS_CANONICAL].find(where, {"_id": 0})),
                        list(db[MATCH_STATS_CANONICAL].find({**where, "period": "ALL", "stat_key": {"$in": sorted({t["stat_key"] for t in part})}}, {"_id": 0})), now)
        if not found:
            continue
        stored = {r["_id"]: r["lock"] for r in db[LOCK_FINDS].find(where)}
        readings = load_readings(db, sorted({r["match_key"] for r in found}), min(utc(t["observed_at"]) for t in part))
        for r in found:
            tip, seen = tips[r["_id"]], readings.get((r["match_key"], r["stat_key"]), [])
            bet, start = tip["bet"], utc(tip["match_start_time"])
            lock = stored.get(r["_id"]) or find_lock(bet, utc(tip["observed_at"]), start, seen)
            graded.append({**{k: r[k] for k in ("_id", "version", "match_key", "stat_key", "stage", "counts", "settled_at", "actual", "won")},
                           "lock": lock, "alone": r["profit"], "profit": round(profit_of(bet, lock, r["actual"]), 4), "worth": worth(bet, start, seen)})
    if not dry_run:
        for row in graded:
            db[LOCK_RESULTS].update_one({"_id": row["_id"]}, {"$setOnInsert": {k: v for k, v in row.items() if k != "_id"}}, upsert=True)
    return dict(waiting=len(waiting), graded=len(graded), locked=sum(r["lock"] is not None for r in graded), dry_run=dry_run)


def settle_comparison(db, now, *, dry_run):
    """Unibet's and bet365's odds on the same lines, with the count the match ended with. One document per match, never changed afterwards."""
    window = {"start_time": {"$gte": now - timedelta(days=45), "$lte": now - timedelta(hours=3)}}
    keys, ready = sorted({r["match_key"] for r in db[OTHER_BOOK_LINKS].find(window, {"match_key": 1})}), []
    for i in range(0, len(keys), 50):
        part = keys[i:i + 50]
        done = {r["match_key"] for r in db[BOOK_COMPARISONS].find({"match_key": {"$in": part}}, {"match_key": 1})}
        found = load_pairs(db, [k for k in part if k not in done])
        if not found:
            continue
        where = {"match_key": {"$in": sorted({r["match_key"] for r in found})}}
        lookup = dict(result_lookup=build_result_lookup(list(db[MATCH_RESULTS_CANONICAL].find(where, {"_id": 0}))))
        stats = list(db[MATCH_STATS_CANONICAL].find({**where, "period": "ALL", "stat_key": {"$in": list(COMPARED)}}, {"_id": 0}))
        lookup.update(stats_lookup=build_stats_lookup(stats), stat_scope_lookup=build_stat_scope_lookup(stats))
        per_match = {}
        for row in found:
            context = resolve_actual_context(row=dict(match_key=row["match_key"], stat_key=row["stat_key"], period="ALL", scope="all"), **lookup)
            home, away, total = (context[k] for k in ("home_value", "away_value", "actual_value"))
            known = context["actual_resolution_status"] == "resolved" and home is not None and away is not None and home + away == total
            per_match.setdefault(row["match_key"], []).append({**row, "actual": dict(home=home, away=away, all=total) if known else None})
        # Only once every count of the match is known.
        ready += [dict(_id=key, match_key=key, settled_at=now, rows=rows) for key, rows in per_match.items() if all(r["actual"] for r in rows)]
    if not dry_run:
        for row in ready:
            db[BOOK_COMPARISONS].update_one({"_id": row["_id"]}, {"$setOnInsert": {k: v for k, v in row.items() if k != "_id"}}, upsert=True)
    return dict(matches=len(ready), rows=sum(len(m["rows"]) for m in ready), dry_run=dry_run)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    now = datetime.now(UTC)
    print(json.dumps({**settle(db, now, dry_run=args.dry_run), "bet365": settle_bet365(db, now, dry_run=args.dry_run),
                      "disagreement": settle_bet365(db, now, dry_run=args.dry_run, source=DISAGREEMENT_TIPS, target=DISAGREEMENT_RESULTS),
                      "pinnacle": settle_bet365(db, now, dry_run=args.dry_run, source=PINNACLE_TIPS, target=PINNACLE_RESULTS),
                      "best_price": settle_bet365(db, now, dry_run=args.dry_run, source=BEST_PRICE_TIPS, target=BEST_PRICE_RESULTS),
                      "conditions": settle_bet365(db, now, dry_run=args.dry_run, source=CONDITIONS_TIPS, target=CONDITIONS_RESULTS),
                      "standing": settle_bet365(db, now, dry_run=args.dry_run, source=STANDING_TIPS, target=STANDING_RESULTS),
                      "tipster": settle_bet365(db, now, dry_run=args.dry_run, source=TIPSTER_TIPS, target=TIPSTER_RESULTS),
                      "locks": settle_locks(db, now, dry_run=args.dry_run),
                      "lineups": settle_bet365(db, now, dry_run=args.dry_run, source=LINEUP_TIPS, target=LINEUP_RESULTS),
                      "corner_leagues": {name: settle_bet365(Aside(db), now, dry_run=args.dry_run, source=source, target=target, last_minutes=LAST_ASIDE) for name, source, target in (
                          ("disagreement", DISAGREEMENT_TIPS, DISAGREEMENT_RESULTS), ("pinnacle", PINNACLE_TIPS, PINNACLE_RESULTS))},
                      "style_leagues": settle_bet365(style_leagues.Aside(db), now, dry_run=args.dry_run, source=STYLE_TIPS, target=STYLE_RESULTS, last_minutes=LAST_ASIDE),
                      **{name: goal_bets.settle(db, now, dry_run=args.dry_run, kind=kind) for name, kind in goal_bets.KINDS.items()},
                      "daily": daily_bets.settle(db, now, dry_run=args.dry_run),
                      "comparison": settle_comparison(db, now, dry_run=args.dry_run)}))


if __name__ == "__main__":
    main()
