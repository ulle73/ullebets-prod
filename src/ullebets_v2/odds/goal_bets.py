"""Finds, stores and grades the bets of ev_model/goals_model.py, asian_corners_model.py, corner_lines_model.py and adaptive_corners_model.py on the stored answers of bet365 and Pinnacle. Makes no calls of its own."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import json
from types import ModuleType
import zlib

from pymongo.errors import BulkWriteError

from ullebets_v2.ev_model import adaptive_corners_model, asian_corners_model, corner_halves_model, corner_lines_model, fresh_corners_model, fresh_goals_model, goals_model as gm, team_corners_model, team_shots_model, team_target_model
from ullebets_v2.ev_model.count_bet_rules import window
from ullebets_v2.odds import bet365_builder, corner_leagues, other_books
from ullebets_v2.odds.book_comparison import utc
from ullebets_v2.odds.other_books import BET365, LATE, LEAGUES, NOT_PLAYED, PINNACLE
from ullebets_v2.settlement.common import result_is_finished
from ullebets_v2.storage.collections import (
    ADAPTIVE_CORNER_LESSONS, ADAPTIVE_CORNER_RESULTS, ADAPTIVE_CORNER_TIPS, ASIAN_CORNER_RESULTS, ASIAN_CORNER_TIPS, CORNER_COUNTS, CORNER_HALF_RESULTS, CORNER_HALF_TIPS, CORNER_LINE_RESULTS, CORNER_LINE_TIPS, CORNER_MATCHES, FIXTURES_CANONICAL, FRESH_CORNER_RESULTS, FRESH_CORNER_TIPS, FRESH_GOAL_RESULTS, FRESH_GOAL_TIPS, GOAL_RESULTS, GOAL_TIPS, MATCH_RESULTS_CANONICAL, MATCH_STATS_CANONICAL, OTHER_BOOK_LINKS,
    RAW_OTHER_BOOKS, TEAM_CORNER_RESULTS, TEAM_CORNER_TIPS, TEAM_SHOT_RESULTS, TEAM_SHOT_TIPS, TEAM_TARGET_RESULTS, TEAM_TARGET_TIPS,
)
from ullebets_v2.storage.indexes import bootstrap_indexes, build_core_index_plan
from ullebets_v2.support.corner_leagues import CORNER_LEAGUES, LINES_ONLY

GRADED = timedelta(hours=3), timedelta(days=45)  # after kickoff
JUDGED_LAST = timedelta(hours=3), timedelta(hours=1)  # Pinnacle's last odds: at most this long before kickoff, and at least this long after the bet
PERIODS = {"first": "1ST", "second": "2ND"}
MATCH = ("league_key", "league_name", "home_team_key", "away_team_key", "home_team_name", "away_team_name")



@dataclass(frozen=True)
class Kind:
    """What is bet on. rules: the module with its version, its statistic and how both bookmakers' answers are read."""
    rules: ModuleType
    tips: str
    results: str
    last: bool = True  # bet365's last odds are looked for in BetsAPI's answers


GOALS = Kind(gm, GOAL_TIPS, GOAL_RESULTS)
CORNERS = Kind(asian_corners_model, ASIAN_CORNER_TIPS, ASIAN_CORNER_RESULTS)
LINES = Kind(corner_lines_model, CORNER_LINE_TIPS, CORNER_LINE_RESULTS)
ADAPTIVE = Kind(adaptive_corners_model, ADAPTIVE_CORNER_TIPS, ADAPTIVE_CORNER_RESULTS)
FRESH = Kind(fresh_goals_model, FRESH_GOAL_TIPS, FRESH_GOAL_RESULTS, last=False)  # those answers are too old for goals, see fresh_goals_model.py
FRESH_CORNERS = Kind(fresh_corners_model, FRESH_CORNER_TIPS, FRESH_CORNER_RESULTS)
TEAM_CORNERS = Kind(team_corners_model, TEAM_CORNER_TIPS, TEAM_CORNER_RESULTS)
CORNER_HALVES = Kind(corner_halves_model, CORNER_HALF_TIPS, CORNER_HALF_RESULTS, last=False)  # nobody we read near kickoff has those lines
TEAM_SHOTS = Kind(team_shots_model, TEAM_SHOT_TIPS, TEAM_SHOT_RESULTS)
TEAM_TARGETS = Kind(team_target_model, TEAM_TARGET_TIPS, TEAM_TARGET_RESULTS)
BY_COUNT = (TEAM_SHOTS, TEAM_TARGETS)  # Pinnacle sells neither, so the last chance comes from whatever line bet365 has at the end
PLACED = {"goals": GOALS, "asian_corners": CORNERS, "corner_lines": LINES, "adaptive_corners": ADAPTIVE}  # by place, on the stored answers
KINDS = {**PLACED, "fresh_goals": FRESH, "fresh_corners": FRESH_CORNERS, "team_corners": TEAM_CORNERS, "corner_halves": CORNER_HALVES, "team_shots": TEAM_SHOTS, "team_targets": TEAM_TARGETS}  # graded here. fresh_goals.py places the five before the last, and target_bets.py the last


def payload(row: dict):
    return json.loads(zlib.decompress(row["payload"]))


def calls(db, low: datetime, high: datetime, kind: Kind) -> list[tuple[datetime, dict, dict]]:
    """Pinnacle's stored answers in between: event id -> event, and event id -> the event that holds the odds. Corners are an event of their own under the match."""
    rows = db[RAW_OTHER_BOOKS].find({"source": PINNACLE, "kind": "goals", "fetched_at": {"$gte": low, "$lte": high}}, {"payload": 1, "fetched_at": 1})
    out = []
    for r in rows:
        events = [e for e in payload(r).get("events") or [] if e.get("starts")]
        matches = {e["event_id"]: e for e in events if e.get("parent_id") is None}
        out.append((utc(r["fetched_at"]), matches, matches if kind.rules.STAT == gm.STAT else {e["parent_id"]: e for e in events if e.get("parent_id") in matches and "Corners" in (e.get("league_name") or "")}))
    return out


def events(call: dict, matches: dict, numbers: dict) -> dict:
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


def numbered(db, where: dict) -> tuple[dict, dict]:
    """bet365's number -> match_key, and match_key -> Pinnacle's id. The leagues followed for corners keep their numbers with the match."""
    links = list(db[OTHER_BOOK_LINKS].find(where, {"match_key": 1, "bet365_id": 1, "pinnacle_id": 1})) + list(db[CORNER_MATCHES].find(where, {"match_key": 1, "bet365_id": 1}))
    return {r["bet365_id"]: r["match_key"] for r in links if r.get("bet365_id")}, {r["match_key"]: r["pinnacle_id"] for r in links if r.get("pinnacle_id")}


def lessons(db, now: datetime) -> list[dict]:
    """What adaptive_corners_model.py knows: the matches that were over by the last midnight. Stored by corner_lessons.py."""
    return [r for r in db[ADAPTIVE_CORNER_LESSONS].find({}) if utc(r["known_from"]) <= now]


def place(db, now: datetime, *, write: bool, kind: Kind = GOALS, clock=lambda: datetime.now(UTC)) -> list[dict]:
    """The first bet on each coming match, and once that a match was compared without one."""
    rules = kind.rules
    recent = [r for r in db[RAW_OTHER_BOOKS].find({"source": BET365, "fetched_at": {"$gte": now - gm.FRESH}}, {"raw_key": 1, "query": 1, "fetched_at": 1}) if (r.get("query") or {}).get("FI")]
    if not recent:
        return []
    links, numbers = numbered(db, {"bet365_id": {"$in": sorted({r["query"]["FI"] for r in recent})}})
    where = {"match_key": {"$in": sorted(set(links.values()))}}
    matches = {f["match_key"]: {**f, "start_time": utc(f["start_time"])} for name in (CORNER_MATCHES, FIXTURES_CANONICAL) for f in db[name].find(where)
               if f.get("status_type") not in NOT_PLAYED and utc(f["start_time"]) - now > gm.EDGE and (kind in (LINES, ADAPTIVE) or f.get("league_key") not in LINES_ONLY)} if links else {}
    done = {r["_id"] for r in db[kind.tips].find(where, {"_id": 1})} if matches else set()
    matches = {k: m for k, m in matches.items() if f"{rules.VERSION}:{k}" not in done}
    wanted = [r for r in recent if links.get(r["query"]["FI"]) in matches]
    if not wanted:
        return []
    read = [(at, odds, events(call, matches, numbers)) for at, call, odds in calls(db, now - gm.FRESH - gm.APART, now, kind)]
    if not read:
        return []
    payloads = {r["raw_key"]: r["payload"] for r in db[RAW_OTHER_BOOKS].find({"raw_key": {"$in": [r["raw_key"] for r in wanted]}}, {"raw_key": 1, "payload": 1})}
    placed, rows = clock(), {}
    said = rules.learned(lessons(db, now)) if kind is ADAPTIVE else None
    for r in sorted(wanted, key=lambda r: utc(r["fetched_at"])):
        key, fetched = links[r["query"]["FI"]], utc(r["fetched_at"])
        m, name = matches[key], f"{rules.VERSION}:{key}"
        if name in rows or m["start_time"] - fetched <= gm.EDGE or m["start_time"] <= placed:
            continue
        sharp = [(at, rules.pinnacle_prices(odds[ids[key]])) for at, odds, ids in read if ids.get(key) in odds]
        prices = rules.bet365_prices(payload(dict(payload=payloads[r["raw_key"]])))
        found = gm.compared(prices, fetched, sharp, placed)
        if said:
            found = rules.adjust(found, prices, said)
        if not found:
            continue
        bets = gm.options(found)
        name, version = (name, rules.VERSION) if bets else (f"{name}:seen", f"{rules.VERSION}_seen")
        if name in done or name in rows:
            continue
        rows[name] = dict(_id=name, version=version, match_key=key, stat_key=rules.STAT, stage=window((m["start_time"] - fetched).total_seconds() / 60), observed_at=fetched, created_at=placed,
                          match_start_time=m["start_time"], bet365_id=r["query"]["FI"], pinnacle_id=next(ids[key] for _, _, ids in reversed(read) if key in ids),
                          **{field: m.get(field) for field in MATCH}, compared=len(found), options=bets, bet=bets[0] if bets else None, **(dict(learned=said) if said else {}))
    if write and rows:
        try:
            db[kind.tips].insert_many(list(rows.values()), ordered=False)
        except BulkWriteError as error:  # another run may have stored the same bet first. That one stands.
            if any(e["code"] != 11000 for e in error.details["writeErrors"]):
                raise
    return list(rows.values())


def _score(db, tips: list[dict], kind: Kind) -> dict:
    """match_key and period -> what the home team and the away team got. Missing until it is known. The second half (2ND) is there only when both halves are known and add up."""
    where = {"match_key": {"$in": [t["match_key"] for t in tips]}}
    if kind.rules.STAT != gm.STAT:
        counts: dict = {}
        for name in (CORNER_COUNTS, MATCH_STATS_CANONICAL):
            for r in db[name].find({**where, "stat_key": kind.rules.STAT, "period": {"$in": ["ALL", "1ST", "2ND"]}}):
                counts.setdefault((r["match_key"], r["period"]), {})[r["scope"]] = r["actual_value"]
        known = {key: (int(c["home"]), int(c["away"])) for key, c in counts.items() if None not in (c.get("home"), c.get("away")) and c["home"] + c["away"] == c.get("all")}
        for match in {match for match, _ in known}:
            whole, first, second = known.get((match, "ALL")), known.get((match, "1ST")), known.pop((match, "2ND"), None)
            if whole and first and min(left := (whole[0] - first[0], whole[1] - first[1])) >= 0 and second in (None, left):
                known[match, "2ND"] = left
        return known
    return {(r["match_key"], "ALL"): (int(r["home_score"]), int(r["away_score"])) for name in (CORNER_MATCHES, MATCH_RESULTS_CANONICAL) for r in db[name].find(where)
            if result_is_finished(r) and None not in (r.get("home_score"), r.get("away_score"))}


def _last_at_bet365(db, tip: dict, kind: Kind) -> dict:
    """The newest answer after the bet decides alone, as in settle_count_bets.py. No odds when the line is gone from it."""
    if not kind.last:
        return dict(closing_odds=None, closing_chance=None)
    start = utc(tip["match_start_time"])
    low, high = max(utc(tip["observed_at"]), start - LATE[1]), start - gm.EDGE
    if kind in BY_COUNT and (ladder := bet365_builder.last(db, tip["match_key"], low, high, kind.rules.STAT)):  # every line, where the answers below have one for each part
        said = kind.rules.closing(tip["bet"], gm.by_line(ladder))
        if said["closing_chance"]:
            return said
    rows = [r for r in db[RAW_OTHER_BOOKS].find({"source": BET365, "fetched_at": {"$gt": low, "$lte": high}}, {"raw_key": 1, "query": 1, "fetched_at": 1})
            if (r.get("query") or {}).get("FI") == tip["bet365_id"]]
    for r in sorted(rows, key=lambda r: utc(r["fetched_at"]), reverse=True):
        (raw,) = db[RAW_OTHER_BOOKS].find({"raw_key": r["raw_key"]}, {"payload": 1})
        if prices := kind.rules.bet365_prices(payload(raw)):
            if kind in BY_COUNT:
                return kind.rules.closing(tip["bet"], gm.by_line(prices))
            odds, chance = gm.last(tip["bet"], gm.by_line(prices))
            return dict(closing_odds=odds, closing_chance=chance)
    return dict(closing_odds=None, closing_chance=None)


def waiting_for(db, now: datetime, tips: str, results: str) -> list[dict]:
    """The bets that have been played and not graded."""
    found = [t for t in db[tips].find({"match_start_time": {"$gte": now - GRADED[1], "$lte": now - GRADED[0]}}, {"options": 0}) if t.get("bet")]
    done = {r["_id"] for r in db[results].find({"_id": {"$in": [t["_id"] for t in found]}}, {"_id": 1})} if found else set()
    return [t for t in found if t["_id"] not in done]


def graded(db, waiting: list[dict], now: datetime, kind: Kind, last=None) -> list[dict]:
    """The results of the bets whose match is counted. last: finds the last odds before kickoff, at bet365 when it is not given."""
    scores, rows, read = _score(db, waiting, kind) if waiting else {}, [], {}
    for tip in waiting:
        bet, start = tip["bet"], utc(tip["match_start_time"])
        half = "1ST" if bet["scope"] == "half" else PERIODS.get(bet.get("half"), "ALL")
        part = tip["match_key"], half
        if part not in scores or bet.get("half") and (tip["match_key"], "2ND") not in scores:
            continue
        home, away = scores[part]
        if start not in read:
            read[start] = sorted(calls(db, start - JUDGED_LAST[0], start, kind), key=lambda c: c[0])
        judge = next(((at, chance) for at, _, odds in reversed(read[start]) if at >= utc(tip["observed_at"]) + JUDGED_LAST[1] and tip["pinnacle_id"] in odds
                      and (chance := gm.last(bet, kind.rules.pinnacle_prices(odds[tip["pinnacle_id"]]))[1])), None)
        gain = round(gm.profit(bet, home, away), 4)
        rows.append(dict(_id=tip["_id"], version=tip["version"], match_key=tip["match_key"], stat_key=kind.rules.STAT, stage=tip["stage"], score=dict(home=home, away=away), settled_at=now,
                         actual={"all": home + away, "half": home + away, "home": home, "away": away}.get(bet["scope"]), won=None if gain == 0 else gain > 0, profit=gain,
                         **(last or _last_at_bet365)(db, tip, kind), judge_says=dict(at=judge[0], chance=judge[1]) if judge else None))
    return rows


def store(db, results: str, rows: list[dict]) -> None:
    for row in rows:
        db[results].update_one({"_id": row["_id"]}, {"$setOnInsert": {k: v for k, v in row.items() if k != "_id"}}, upsert=True)


def settle(db, now: datetime, *, dry_run: bool, kind: Kind = GOALS) -> dict:
    waiting = waiting_for(db, now, kind.tips, kind.results)
    rows = graded(db, waiting, now, kind)
    if not dry_run:
        store(db, kind.results, rows)
    return dict(waiting=len(waiting), graded=len(rows), dry_run=dry_run)


def bootstrap(db) -> None:
    bootstrap_indexes(db, plan=[row for row in build_core_index_plan() if row["collection"] in {name for kind in KINDS.values() for name in (kind.tips, kind.results)} | {ADAPTIVE_CORNER_LESSONS}])
