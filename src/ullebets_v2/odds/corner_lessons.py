"""What ev_model/adaptive_corners_model.py learns from every match played: how Pinnacle's corner odds moved. Reads stored answers only and makes no calls. A lesson is never changed."""
from __future__ import annotations

from datetime import datetime, timedelta

from pymongo.errors import BulkWriteError

from ullebets_v2.ev_model import adaptive_corners_model as model, goals_model as gm
from ullebets_v2.odds import goal_bets
from ullebets_v2.odds.book_comparison import utc
from ullebets_v2.odds.other_books import BET365, NOT_PLAYED
from ullebets_v2.storage.collections import ADAPTIVE_CORNER_LESSONS, CORNER_MATCHES, FIXTURES_CANONICAL, RAW_OTHER_BOOKS

BACK, AHEAD = timedelta(days=4), timedelta(hours=37)  # how old a match may be, and how long before kickoff the first odds are looked for


def moves(answers: list[tuple[datetime, dict]], sharp: list[tuple[datetime, dict]], start: datetime) -> list[tuple[float, float]]:
    """For every line: Pinnacle against bet365 the first time both had it, more than an hour before kickoff, and Pinnacle's own way to its last price."""
    first: dict = {}
    for at, payload in sorted(answers, key=lambda a: a[0]):
        if start - at <= model.LAST:
            break
        prices = model.bet365_prices(payload)
        ours = gm.by_line(prices)
        for o in gm.compared(prices, at, sharp, at):
            fair = gm.chances(o["scope"], ours[o["scope"], o["line"]])
            if o["side"] == "over" and fair:
                first.setdefault((o["scope"], o["line"]), (o["probability"], fair["over"]))
    last: dict = {}
    for at, prices in sorted(sharp, key=lambda s: s[0]):
        if timedelta(0) <= start - at <= model.LAST:
            last |= {name: chance["over"] for name, odds in prices.items() if (chance := gm.chances(name[0], odds))}
    return [(judge - fair, last[name] - judge) for name, (judge, fair) in first.items() if name in last]


def learn(db, now: datetime, *, write: bool) -> dict:
    where = {"start_time": {"$gte": max(model.SINCE, now - BACK), "$lte": now - model.RELEASE}}
    matches = {f["match_key"]: {**f, "start_time": utc(f["start_time"])} for name in (CORNER_MATCHES, FIXTURES_CANONICAL) for f in db[name].find(where) if f.get("status_type") not in NOT_PLAYED}
    done = {r["_id"] for r in db[ADAPTIVE_CORNER_LESSONS].find({}, {"_id": 1})}
    matches = {k: m for k, m in matches.items() if f"{model.VERSION}:{k}" not in done}
    links, numbers = goal_bets.numbered(db, {"match_key": {"$in": sorted(matches)}}) if matches else ({}, {})
    if not links:
        return dict(matches=0, lessons=0)
    starts = [matches[k]["start_time"] for k in links.values()]
    low, high = min(starts) - AHEAD, max(starts)
    rows = [r for r in db[RAW_OTHER_BOOKS].find({"source": BET365, "fetched_at": {"$gte": low, "$lte": high}}, {"raw_key": 1, "query": 1, "fetched_at": 1}) if (r.get("query") or {}).get("FI") in links]
    calls = [(at, odds, goal_bets.events(call, matches, numbers)) for at, call, odds in goal_bets.calls(db, low, high, goal_bets.ADAPTIVE)] if rows else []
    out = []
    for number, key in links.items():
        start = matches[key]["start_time"]
        mine = [r for r in rows if r["query"]["FI"] == number and utc(r["fetched_at"]) < start - model.LAST]
        sharp = [(at, model.pinnacle_prices(odds[ids[key]])) for at, odds, ids in calls if ids.get(key) in odds]
        payloads = {r["raw_key"]: r["payload"] for r in db[RAW_OTHER_BOOKS].find({"raw_key": {"$in": [r["raw_key"] for r in mine]}}, {"raw_key": 1, "payload": 1})} if mine and sharp else {}
        found = moves([(utc(r["fetched_at"]), goal_bets.payload(dict(payload=payloads[r["raw_key"]]))) for r in mine if r["raw_key"] in payloads], sharp, start)
        out.append(dict(_id=f"{model.VERSION}:{key}", match_key=key, match_start_time=start, known_from=model.known_from(start), created_at=now, lines=len(found), **model.lesson(found)))
    if write and out:
        try:
            db[ADAPTIVE_CORNER_LESSONS].insert_many(out, ordered=False)
        except BulkWriteError as error:  # another run stored the same match first. That one stands.
            if any(e["code"] != 11000 for e in error.details["writeErrors"]):
                raise
    return dict(matches=len(out), lessons=sum(r["lines"] > 0 for r in out))
