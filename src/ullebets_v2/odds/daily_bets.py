"""Places and grades the bets of Dagens spel (ev_model/daily_list.py) from what the Backtest tab shows. Makes no call to a bookmaker, and no number of its own: every chance is the one in the tab."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta

from pymongo.errors import BulkWriteError

from ullebets_v2.ev_model import corner_halves_model, daily_list as rules, team_corners_model
from ullebets_v2.ev_model.backtest_models import WHOLE, in_order
from ullebets_v2.ev_model.count_bet_rules import LAST, closing_odds, window
from ullebets_v2.ev_model.leaderboard_rules import FEE
from ullebets_v2.odds import goal_bets, team_corners
from ullebets_v2.odds.book_comparison import utc
from ullebets_v2.odds.market_evidence import excluded_market
from ullebets_v2.read_api.backtest import current_offers, read_backtest
from ullebets_v2.storage.collections import CORNER_MATCHES, CORNER_SNAPSHOTS, DAILY_RESULTS, DAILY_TIPS, FIXTURES_CANONICAL, MARKET_OFFERS, MARKET_SNAPSHOTS, OTHER_BOOK_LINKS
from ullebets_v2.storage.indexes import bootstrap_indexes, build_core_index_plan
from ullebets_v2.support.corner_leagues import CORNER_LEAGUES, Aside

HALF = {"1ST": "first", "2ND": "second"}
SHARP = (team_corners_model.VERSION, corner_halves_model.VERSION)  # their number comes from Pinnacle's lines, the others' from bet365's
KINDS = {"totalShots": goal_bets.TEAM_SHOTS, "shotsOnGoal": goal_bets.TEAM_TARGETS, "cornerKicks": goal_bets.TEAM_CORNERS}
LAST_ASIDE = 5, 150  # minutes before kickoff. Unibet is read less often in the leagues followed for corners


def _unibet(db, keys: list[str], now: datetime) -> dict[str, list[dict]]:
    """match_key -> Unibet's lines now, as the match page shows them. The leagues followed for corners have every reading, so the newest within the hour is taken."""
    where, offers, wrong = {"match_key": {"$in": keys}}, defaultdict(list), set()
    for s in db[MARKET_SNAPSHOTS].find(where, {"snapshot_key": 1, "offer_key": 1, "raw_payload_hash": 1}):
        if excluded_market(s) and s.get("raw_payload_hash"):
            wrong.add((s["offer_key"], s["raw_payload_hash"]))
    for o in db[MARKET_OFFERS].find(where):
        if (o.get("offer_key"), o.get("raw_payload_hash")) not in wrong:
            offers[o["match_key"]].append(o)
    for s in db[CORNER_SNAPSHOTS].find({**where, "snapshot_time": {"$gte": now - rules.FRESH}}):
        if not excluded_market(s):
            offers[s["match_key"]].append({**s, "updated_at": s["snapshot_time"]})
    return {key: current_offers(rows) for key, rows in offers.items()}


def _offered(part: dict, row: dict, unibet_at: datetime | None, now: datetime) -> dict[str, list[dict]]:
    """bookmaker -> every side of every line in one part of the tab, as a bet."""
    sources = [row["pinnacle_at"]]
    if part["model"] not in SHARP:
        sources += [p["at"] for p in row["bet365"] if (p["stat"], p["period"]) == (part["statKey"], WHOLE)]
    at = dict(bet365=datetime.fromisoformat(part["bet365At"]) if part["bet365At"] else None, unibet=unibet_at)
    out = {}
    for book, other in (rules.BOOKS, rules.BOOKS[::-1]):
        sold = [dict(line=line["line"], **line[book]) for line in part["lines"] if line.get(book)]
        if at[book] is None or not in_order(sold):
            continue
        fresh = all(t and now - utc(t) <= rules.FRESH for t in (*sources, at[book]))
        out[book] = [dict(scope="all" if part["scope"] == "total" else part["scope"], half=HALF.get(part["period"]), side=side, line=line["line"], book=book, against=other, odds=odds, other_odds=(line.get(other) or {}).get(side),
                          probability=chance, fair_odds=1 / chance, ev=chance * odds - 1, expected=part["expected"], model=part["model"], read_at=at[book], fresh=fresh,
                          **({"offer_key": line[book].get("offerKey"), "event_id": line[book].get("eventId")} if book == "unibet" else {}))
                     for line in part["lines"] if line["chance"] is not None for side, chance in (("over", line["chance"]), ("under", 1 - line["chance"])) if (odds := (line.get(book) or {}).get(side))]
    return out


def place(db, rows: list[dict], now: datetime, *, write: bool) -> list[dict]:
    """The first bet on each statistic of each match. rows: the documents of the coming matches, which odds/backtest_lines.py has just made."""
    ready = {r["match_key"]: r for r in rows if r["bet365"] and r["pinnacle_at"] and rules.FIRST <= r["start_time"] < rules.LAST and rules.LATEST <= r["start_time"] - now <= rules.EARLIEST}
    if not ready:
        return []
    keys = sorted(ready)
    where = {"match_key": {"$in": keys}}
    done = {r["_id"] for r in db[DAILY_TIPS].find(where, {"_id": 1})}
    matches = {m["match_key"]: m for name in (CORNER_MATCHES, FIXTURES_CANONICAL) for m in db[name].find(where)}
    links = {r["match_key"]: r for name in (CORNER_MATCHES, OTHER_BOOK_LINKS) for r in db[name].find(where, {"match_key": 1, "bet365_id": 1, "pinnacle_id": 1})}
    unibet, out = _unibet(db, keys, now), []
    for key in keys:
        row, match = ready[key], matches.get(key)
        # Without the result files there is no number of ours in a league that has them
        if match is None or not links.get(key, {}).get("bet365_id") or not row["ours"] and match["league_key"] in team_corners.FILES or all(f"{rules.VERSION}:{key}:{stat}" in done for stat in KINDS):
            continue
        models = rules.CORNER_LEAGUE_MODELS if match["league_key"] in CORNER_LEAGUES else rules.MODELS
        offers = unibet.get(key, [])
        seen = max((utc(o["updated_at"]) for o in offers if o.get("updated_at")), default=None)
        sold: dict = defaultdict(lambda: defaultdict(list))
        for part in (read_backtest(db, key, offers, now, row["start_time"], row) or {"parts": []})["parts"]:
            if part["model"] in models and part["least"] is not None:
                for book, bets in _offered(part, row, seen, now).items():
                    sold[part["statKey"]][book] += bets
        for stat, offered in sorted(sold.items()):
            name, found = f"{rules.VERSION}:{key}:{stat}", [{k: v for k, v in b.items() if k != "fresh" and (k, v) != ("half", None)} for b in rules.pick(offered)]
            if name in done or not found:
                continue
            bet = found[0]
            out.append(dict(_id=name, version=rules.VERSION, model=bet["model"], match_key=key, stat_key=stat, stage=window((row["start_time"] - now).total_seconds() / 60), observed_at=bet["read_at"], created_at=now,
                            match_start_time=row["start_time"], bet365_id=str(links[key]["bet365_id"]), pinnacle_id=links[key].get("pinnacle_id") or row.get("pinnacle_id"), **{field: match.get(field) for field in goal_bets.MATCH},
                            compared=sum(map(len, offered.values())), options=found, bet=bet))
    if write and out:
        try:
            db[DAILY_TIPS].insert_many(out, ordered=False)
        except BulkWriteError as error:  # another run may have stored the same bet first. That one stands.
            if any(e["code"] != 11000 for e in error.details["writeErrors"]):
                raise
    return out


def _last_at_unibet(db, tip: dict, kind) -> dict:
    """Unibet often sells one side only, so its fee is taken out as Topplistan does. The halves are not read near kickoff."""
    start, (source, within) = utc(tip["match_start_time"]), (Aside(db), LAST_ASIDE) if tip["league_key"] in CORNER_LEAGUES else (db, LAST)
    low = max(start - timedelta(minutes=within[1]), utc(tip["observed_at"]))
    last = None if tip["bet"].get("half") else closing_odds({**tip, "match_start_time": start}, [{**s, "snapshot_time": utc(s["snapshot_time"])} for s in source[MARKET_SNAPSHOTS].find(
        {"match_key": tip["match_key"], "period": WHOLE, "snapshot_time": {"$gt": low, "$lte": start - timedelta(minutes=within[0])}}, {"_id": 0})], excluded_market, within=within)
    return dict(closing_odds=last, closing_chance=1 / last - FEE["unibet", tip["stat_key"]] if last else None)


def settle(db, now: datetime, *, dry_run: bool) -> dict:
    waiting, groups, rows = goal_bets.waiting_for(db, now, DAILY_TIPS, DAILY_RESULTS), defaultdict(list), []
    for tip in waiting:
        groups[tip["bet"]["book"], tip["stat_key"], bool(tip["bet"].get("half"))].append(tip)
    for (book, stat, half), tips in sorted(groups.items()):
        rows += goal_bets.graded(db, tips, now, goal_bets.CORNER_HALVES if half else KINDS[stat], **({"last": _last_at_unibet} if book == "unibet" else {}))
    if not dry_run:
        goal_bets.store(db, DAILY_RESULTS, rows)
    return dict(waiting=len(waiting), graded=len(rows), dry_run=dry_run)


def bootstrap(db) -> None:
    bootstrap_indexes(db, plan=[row for row in build_core_index_plan() if row["collection"] in (DAILY_TIPS, DAILY_RESULTS)])
