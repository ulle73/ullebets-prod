"""Places the bets of ev_model/team_target_model.py from what odds/backtest_lines.py has just put together. Makes no call to a bookmaker.

OddsPapi has no shots on target, so these bets cannot come from the answers of odds/fresh_goals.py as those on shots do. A price counts only when it was read within the last hour.
"""
from __future__ import annotations

from datetime import datetime

from pymongo.errors import BulkWriteError

from ullebets_v2.ev_model import average_model, goals_model as gm, team_target_model as rules
from ullebets_v2.ev_model.backtest_models import in_order
from ullebets_v2.ev_model.count_bet_rules import AVERAGE, window
from ullebets_v2.odds import team_corners
from ullebets_v2.odds.book_comparison import utc
from ullebets_v2.odds.goal_bets import MATCH, TEAM_TARGETS
from ullebets_v2.storage.collections import COUNT_MODELS, FIXTURES_CANONICAL, OTHER_BOOK_LINKS


def _average(db, keys: list[str], now: datetime) -> dict:
    """match_key -> what 218 has stored about shots on target in the match."""
    model = db[COUNT_MODELS].find_one({"version": AVERAGE, "cutoff": {"$lte": now.timestamp()}}, {"version": 1, "cutoff": 1, **{f"matches.{key}.{rules.STAT}": 1 for key in keys}}, sort=[("_id", -1)])
    if not average_model.current(model, now):
        raise RuntimeError("The average model is missing or too old")
    return {key: saved for key in keys if (saved := (model.get("matches") or {}).get(key)) and saved.get(rules.STAT)}


def _wanted(row: dict, now: datetime) -> dict:
    """(scope, line) -> over and under, of the parts read within the last hour whose lines stand in the right order."""
    parts = [p for p in row["bet365"] if (p["stat"], p["period"]) == (rules.STAT, "ALL") and now - utc(p["at"]) <= gm.FRESH and in_order([dict(line=line, over=o, under=u) for line, o, u in p["rows"]])]
    return {(p["scope"], line): dict(over=over, under=under) for p in parts for line, over, under in p["rows"] if over and under}


def place(db, rows: list[dict], now: datetime, *, write: bool) -> list[dict]:
    """The first bet on each part of each match, and once that a match was compared without one. rows: the documents of the coming matches."""
    ready = {r["match_key"]: (r, lines) for r in rows if r["goals"] and rules.FIRST <= r["start_time"] < rules.LAST and rules.LATEST <= r["start_time"] - now <= rules.EARLIEST and (lines := _wanted(r, now))}
    if not ready:
        return []
    keys = sorted(ready)
    where = {"match_key": {"$in": keys}}
    average, done = _average(db, keys, now), {}
    for r in db[TEAM_TARGETS.tips].find(where, {"_id": 1, "match_key": 1}):
        done.setdefault(r["match_key"], set()).add(r["_id"])
    matches = {m["match_key"]: m for m in db[FIXTURES_CANONICAL].find(where)}
    links = {r["match_key"]: r for r in db[OTHER_BOOK_LINKS].find(where, {"match_key": 1, "bet365_id": 1, "pinnacle_id": 1})}
    out = []
    for key in keys:
        (row, lines), name = ready[key], f"{rules.VERSION}:{key}"
        if key not in average or key not in matches or not links.get(key, {}).get("bet365_id"):
            continue
        if not row["ours"] and matches[key]["league_key"] in team_corners.FILES:  # the form could not be read this time, and 218 alone is for the leagues that have none
            continue
        hours = (row["start_time"] - now).total_seconds() / 3600
        number = rules.ours(average_model.expected_counts(average[key][rules.STAT], row["goals"], hours), row["ours"].get(rules.STAT))
        at = max(utc(p["at"]) for p in row["bet365"] if p["stat"] == rules.STAT and p["period"] == "ALL")
        options = rules.compared(lines, rules.expected(lines, number) or {}, at)
        if not options:
            continue
        found = gm.options(options)
        bets = {f"{name}:{scope}": mine for scope in rules.PARTS if (mine := [o for o in found if o["scope"] == scope])}
        if not bets and key not in done:
            bets = {f"{name}:seen": []}
        out += [dict(_id=_id, version=rules.VERSION if mine else f"{rules.VERSION}_seen", match_key=key, stat_key=rules.STAT, stage=window(hours * 60), observed_at=at, created_at=now,
                     match_start_time=row["start_time"], bet365_id=str(links[key]["bet365_id"]), pinnacle_id=links[key].get("pinnacle_id"), **{field: matches[key].get(field) for field in MATCH},
                     goals=list(row["goals"]), form=row["ours"].get(rules.STAT), compared=len(options), options=mine, bet=mine[0] if mine else None)
                for _id, mine in bets.items() if _id not in done.get(key, ())]
    if write and out:
        try:
            db[TEAM_TARGETS.tips].insert_many(out, ordered=False)
        except BulkWriteError as error:  # another run may have stored the same bet first. That one stands.
            if any(e["code"] != 11000 for e in error.details["writeErrors"]):
                raise
    return out
