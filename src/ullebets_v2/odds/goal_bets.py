"""Finds, stores and grades the bets of ev_model/goals_model.py on the stored answers of bet365 and Pinnacle. Makes no calls of its own."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
import json
import zlib

from pymongo.errors import BulkWriteError

from ullebets_v2.ev_model import goals_model as gm
from ullebets_v2.ev_model.count_bet_rules import window
from ullebets_v2.odds import corner_leagues, other_books
from ullebets_v2.odds.book_comparison import utc
from ullebets_v2.odds.other_books import BET365, LATE, LEAGUES, NOT_PLAYED, PINNACLE
from ullebets_v2.settlement.common import result_is_finished
from ullebets_v2.storage.collections import CORNER_MATCHES, FIXTURES_CANONICAL, GOAL_RESULTS, GOAL_TIPS, MATCH_RESULTS_CANONICAL, OTHER_BOOK_LINKS, RAW_OTHER_BOOKS
from ullebets_v2.storage.indexes import bootstrap_indexes, build_core_index_plan
from ullebets_v2.support.corner_leagues import CORNER_LEAGUES

GRADED = timedelta(hours=3), timedelta(days=45)  # after kickoff
JUDGED_LAST = timedelta(hours=3), timedelta(hours=1)  # Pinnacle's last odds: at most this long before kickoff, and at least this long after the bet
MATCH = ("league_key", "league_name", "home_team_key", "away_team_key", "home_team_name", "away_team_name")


def _payload(row: dict):
    return json.loads(zlib.decompress(row["payload"]))


def _calls(db, low: datetime, high: datetime) -> list[tuple[datetime, dict]]:
    """Pinnacle's stored answers in between, as event id -> event."""
    rows = db[RAW_OTHER_BOOKS].find({"source": PINNACLE, "kind": "goals", "fetched_at": {"$gte": low, "$lte": high}}, {"payload": 1, "fetched_at": 1})
    return [(utc(r["fetched_at"]), {e["event_id"]: e for e in _payload(r).get("events") or [] if e.get("parent_id") is None and e.get("starts")}) for r in rows]


def _events(call: dict, matches: dict, numbers: dict) -> dict:
    """match_key -> Pinnacle's event id in one answer. numbers: ids we already have, which are safer than names."""
    out, there = {}, {}
    for number, e in call.items():
        there.setdefault(e["league_id"], {})[number] = dict(home=e["home"], away=e["away"], start=datetime.fromisoformat(e["starts"].replace("Z", "")).replace(tzinfo=UTC))
    for league in {m["league_key"] for m in matches.values()}:
        mine = [m for m in matches.values() if m["league_key"] == league]
        if league in LEAGUES:
            events = there.get(LEAGUES[league][1], {})
            out |= other_books.pair(events, mine, matches) | {m["match_key"]: numbers[m["match_key"]] for m in mine if numbers.get(m["match_key"]) in events}
        elif league in CORNER_LEAGUES:
            out |= corner_leagues.pair(there.get(CORNER_LEAGUES[league].pinnacle[0], {}), mine)
    return out


def _numbered(db, where: dict) -> tuple[dict, dict]:
    """bet365's number -> match_key, and match_key -> Pinnacle's id. The leagues followed for corners keep their numbers with the match."""
    links = list(db[OTHER_BOOK_LINKS].find(where, {"match_key": 1, "bet365_id": 1, "pinnacle_id": 1})) + list(db[CORNER_MATCHES].find(where, {"match_key": 1, "bet365_id": 1}))
    return {r["bet365_id"]: r["match_key"] for r in links if r.get("bet365_id")}, {r["match_key"]: r["pinnacle_id"] for r in links if r.get("pinnacle_id")}


def place(db, now: datetime, *, write: bool, clock=lambda: datetime.now(UTC)) -> list[dict]:
    """The first bet on each coming match, and once that a match was compared without one."""
    recent = [r for r in db[RAW_OTHER_BOOKS].find({"source": BET365, "fetched_at": {"$gte": now - gm.FRESH}}, {"raw_key": 1, "query": 1, "fetched_at": 1}) if (r.get("query") or {}).get("FI")]
    if not recent:
        return []
    links, numbers = _numbered(db, {"bet365_id": {"$in": sorted({r["query"]["FI"] for r in recent})}})
    where = {"match_key": {"$in": sorted(set(links.values()))}}
    matches = {f["match_key"]: {**f, "start_time": utc(f["start_time"])} for name in (CORNER_MATCHES, FIXTURES_CANONICAL) for f in db[name].find(where)
               if f.get("status_type") not in NOT_PLAYED and utc(f["start_time"]) - now > gm.EDGE} if links else {}
    done = {r["_id"] for r in db[GOAL_TIPS].find(where, {"_id": 1})} if matches else set()
    matches = {k: m for k, m in matches.items() if f"{gm.VERSION}:{k}" not in done}
    wanted = [r for r in recent if links.get(r["query"]["FI"]) in matches]
    if not wanted:
        return []
    calls = [(at, call, _events(call, matches, numbers)) for at, call in _calls(db, now - gm.FRESH - gm.APART, now)]
    if not calls:
        return []
    payloads = {r["raw_key"]: r["payload"] for r in db[RAW_OTHER_BOOKS].find({"raw_key": {"$in": [r["raw_key"] for r in wanted]}}, {"raw_key": 1, "payload": 1})}
    placed, rows = clock(), {}
    for r in sorted(wanted, key=lambda r: utc(r["fetched_at"])):
        key, fetched = links[r["query"]["FI"]], utc(r["fetched_at"])
        m, name = matches[key], f"{gm.VERSION}:{key}"
        if name in rows or m["start_time"] - fetched <= gm.EDGE or m["start_time"] <= placed:
            continue
        sharp = [(at, gm.pinnacle_prices(call[ids[key]])) for at, call, ids in calls if key in ids]
        found = gm.compared(gm.bet365_prices(_payload(dict(payload=payloads[r["raw_key"]]))), fetched, sharp, placed)
        if not found:
            continue
        bets = gm.options(found)
        name, version = (name, gm.VERSION) if bets else (f"{name}:seen", f"{gm.VERSION}_seen")
        if name in done or name in rows:
            continue
        rows[name] = dict(_id=name, version=version, match_key=key, stat_key=gm.STAT, stage=window((m["start_time"] - fetched).total_seconds() / 60), observed_at=fetched, created_at=placed,
                          match_start_time=m["start_time"], bet365_id=r["query"]["FI"], pinnacle_id=next(ids[key] for _, _, ids in reversed(calls) if key in ids),
                          **{field: m.get(field) for field in MATCH}, compared=len(found), options=bets, bet=bets[0] if bets else None)
    if write and rows:
        try:
            db[GOAL_TIPS].insert_many(list(rows.values()), ordered=False)
        except BulkWriteError as error:  # another run may have stored the same bet first. That one stands.
            if any(e["code"] != 11000 for e in error.details["writeErrors"]):
                raise
    return list(rows.values())


def _score(db, keys: list[str]) -> dict:
    where = {"match_key": {"$in": keys}}
    return {r["match_key"]: (int(r["home_score"]), int(r["away_score"])) for name in (CORNER_MATCHES, MATCH_RESULTS_CANONICAL) for r in db[name].find(where)
            if result_is_finished(r) and None not in (r.get("home_score"), r.get("away_score"))}


def _last_at_bet365(db, tip: dict) -> dict:
    """The newest answer after the bet decides alone, as in settle_count_bets.py. No odds when the line is gone from it."""
    start = utc(tip["match_start_time"])
    rows = [r for r in db[RAW_OTHER_BOOKS].find({"source": BET365, "fetched_at": {"$gt": max(utc(tip["observed_at"]), start - LATE[1]), "$lte": start - gm.EDGE}}, {"raw_key": 1, "query": 1, "fetched_at": 1})
            if (r.get("query") or {}).get("FI") == tip["bet365_id"]]
    for r in sorted(rows, key=lambda r: utc(r["fetched_at"]), reverse=True):
        (raw,) = db[RAW_OTHER_BOOKS].find({"raw_key": r["raw_key"]}, {"payload": 1})
        if prices := gm.bet365_prices(_payload(raw)):
            odds, chance = gm.last(tip["bet"], gm.by_line(prices))
            return dict(closing_odds=odds, closing_chance=chance)
    return dict(closing_odds=None, closing_chance=None)


def settle(db, now: datetime, *, dry_run: bool) -> dict:
    tips = [t for t in db[GOAL_TIPS].find({"match_start_time": {"$gte": now - GRADED[1], "$lte": now - GRADED[0]}}, {"options": 0}) if t.get("bet")]
    done = {r["_id"] for r in db[GOAL_RESULTS].find({"_id": {"$in": [t["_id"] for t in tips]}}, {"_id": 1})} if tips else set()
    waiting = [t for t in tips if t["_id"] not in done]
    scores, rows, calls = _score(db, [t["match_key"] for t in waiting]) if waiting else {}, [], {}
    for tip in waiting:
        if tip["match_key"] not in scores:
            continue
        (home, away), start, bet = scores[tip["match_key"]], utc(tip["match_start_time"]), tip["bet"]
        if start not in calls:
            calls[start] = sorted(_calls(db, start - JUDGED_LAST[0], start), key=lambda c: c[0])
        judge = next(((at, chance) for at, call in reversed(calls[start]) if at >= utc(tip["observed_at"]) + JUDGED_LAST[1] and tip["pinnacle_id"] in call
                      and (chance := gm.last(bet, gm.pinnacle_prices(call[tip["pinnacle_id"]]))[1])), None)
        gain = round(gm.profit(bet, home, away), 4)
        rows.append(dict(_id=tip["_id"], version=tip["version"], match_key=tip["match_key"], stat_key=gm.STAT, stage=tip["stage"], score=dict(home=home, away=away), settled_at=now,
                         actual={"all": home + away, "home": home, "away": away}.get(bet["scope"]), won=None if gain == 0 else gain > 0, profit=gain,
                         **_last_at_bet365(db, tip), judge_says=dict(at=judge[0], chance=judge[1]) if judge else None))
    if not dry_run:
        for row in rows:
            db[GOAL_RESULTS].update_one({"_id": row["_id"]}, {"$setOnInsert": {k: v for k, v in row.items() if k != "_id"}}, upsert=True)
    return dict(waiting=len(waiting), graded=len(rows), dry_run=dry_run)


def bootstrap(db) -> None:
    bootstrap_indexes(db, plan=[row for row in build_core_index_plan() if row["collection"] in (GOAL_TIPS, GOAL_RESULTS)])
