"""How the bets stand against other bookmakers' last prices, and how the variant with their odds does beside 218. Reads only.

value   our odds times the chance in the last price without margin, less one. Above 0 is a good price. This is the number to look at.
beat    how often our odds were higher than the last odds on the same line. Beating the last odds is not a profit: the margin is still in them.
The variant's own value against Pinnacle or bet365 is no proof of anything, since it is fed with their odds.

Paper bets at bet365 (bet365_model.py). The test, written on 28 December 2026 before the first decision:
  counts  log loss of home and away counts of shots and shots on goal together, our count against the one in bet365's own odds at the decision,
          one value per match, every match with a decision and not only those with a bet. Read at 300, 600 and 1,000 matches.
          Passed when ours is better by at least 2.3 times the error. Not there at 1,000 matches: rejected.
  moves   how much of our gap to the price the price has closed when it is read again before kickoff. Looked at from 100 matches. A sign, no proof.
  money   shown from the start, over and under apart, decides nothing before 300 bets.
Whether bet365 follows Unibet: price_lag, with its own test in odds/price_lag.py.
When bet365 puts up its lines, and how much they move until we read them: bet365_opening.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import UTC, datetime, timedelta
import json
from math import log, sqrt
from pathlib import Path
from statistics import median, pstdev
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from scripts.forward_v2.settle_count_bets import results as settled
from ullebets_v2.config import V2Config
from ullebets_v2.ev_model.average_model import goals_from_odds
from ullebets_v2.ev_model.count_bet_rules import AVERAGE, final_decisions, grade
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.ev_model.bet365_model import BOOK, market_mean
from ullebets_v2.ev_model.other_books_model import VERSION, closing_value
from ullebets_v2.odds import bet365_opening, price_lag
from ullebets_v2.odds.book_comparison import unibet_readings, utc
from ullebets_v2.odds.market_evidence import excluded_market
from ullebets_v2.odds.other_books import BET365_LEAGUES, NOT_PLAYED
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.collections import (
    BET365_TIPS, COUNT_MODELS, COUNT_RESULTS, COUNT_TIPS, FIXTURES_CANONICAL, LINEUP_PRICES, MARKET_SNAPSHOTS, MATCH_RESULTS_CANONICAL, MATCH_STATS_CANONICAL, OTHER_BOOK_PRICES, OTHER_BOOK_TIPS,
)
from ullebets_v2.storage.mongo import get_database

SHOTS = ("shotsOnGoal", "totalShots")
READ_AT, NEEDED = (300, 600, 1000), 2.3


def last_prices(rows: list[dict]) -> dict:
    """match -> book -> last known ladders. A late reading fills in what no closing price exists for."""
    out = {}
    for r in sorted(rows, key=lambda r: (r["moment"] == "closing", r["fetched_at"])):
        if r["moment"] in ("closing", "late"):
            book = out.setdefault(r["match_key"], {}).setdefault(r["book"], dict(ladders={}))
            book["ladders"] = {**book["ladders"], **r["ladders"]}
    return out


def mean(values):
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 4) if values else None


def closing_summary(bets: list[dict], prices: dict, stats: dict, results: dict) -> dict:
    """stat -> number of bets, profit per unit, and per book the value and how often the last odds were beaten. bets: tips with a bet."""
    groups = defaultdict(list)
    for tip in bets:
        counts = results.get((tip["match_key"], tip["stat_key"]))
        groups[tip["stat_key"]].append((closing_value(tip["bet"], tip["stat_key"], prices.get(tip["match_key"], {}), stats[tip["stat_key"]]),
                                        grade(tip["bet"], counts[tip["bet"]["scope"]])["profit"] if counts else None))
    return {stat: dict(bets=len(rows), settled=sum(p is not None for _, p in rows), profit_per_bet=mean([p for _, p in rows]), books={
        book: dict(bets=len(x), value=mean([v["value"] for v in x]), beat_share=mean([float(v["beat"] > 0) for v in x if v["beat"] is not None]),
                   beat=mean([v["beat"] for v in x]))
        for book in ("bet365", "pinnacle", "unibet") if (x := [v[book] for v, _ in rows if book in v])}) for stat, rows in sorted(groups.items())}


def count_loss(actual: int, expected: float, spread: float) -> float:
    return -log(max(1e-12, over(actual - 1, expected, spread) - over(actual, expected, spread)))


def against_218(tips: list[dict], stats: dict, results: dict) -> dict:
    """The test in collect_other_books.py. One value per match: loss of the variant less loss of 218, below zero is better."""
    per_match = defaultdict(list)
    for tip in tips:
        counts = results.get((tip["match_key"], tip["stat_key"]))
        if tip["stat_key"] not in SHOTS or not tip["market_moved"] or not counts:
            continue
        expected = [{q["scope"]: q["blend_mean"] for q in part["quotes"]} for part in (tip, tip["base"])]
        spread = stats[tip["stat_key"]]["team_spread"]
        for scope in ("home", "away"):
            if all(scope in e for e in expected):
                per_match[tip["match_key"], tip["stage"]].append(count_loss(counts[scope], expected[0][scope], spread) - count_loss(counts[scope], expected[1][scope], spread))
    stages = defaultdict(list)
    for (match, _), values in per_match.items():
        stages[match].append(sum(values) / len(values))
    d = [sum(v) / len(v) for v in stages.values()]
    if len(d) < 2:
        return dict(matches=len(d), verdict="UNPROVEN")
    average = sum(d) / len(d)
    error = sqrt(sum((x - average) ** 2 for x in d) / (len(d) - 1) / len(d))
    return dict(matches=len(d), difference=round(average, 5), z=round(average / error, 2) if error else None, next_reading=next((n for n in READ_AT if n > len(d)), None),
                rule=f"read at {READ_AT} matches, passed at z below -{NEEDED}", verdict="UNPROVEN")


def exchange_summary(rows: list[dict]) -> dict:
    """What Betfair's goal prices rest on: how many pass the rule in other_books_format.py, the money matched, and the distance to Pinnacle's goals."""
    out, pinnacle = {}, {}
    for r in sorted(rows, key=lambda r: r["fetched_at"]):
        if r["book"] == "pinnacle" and r["three"]:
            pinnacle.setdefault(r["match_key"], []).append(r)
    for moment in ("now", "late"):
        mine = [r for r in rows if r["book"] == "betfair" and r["moment"] == moment]
        apart = []
        for r in mine:
            near = [p for p in pinnacle.get(r["match_key"], []) if abs((p["fetched_at"] - r["fetched_at"]).total_seconds()) <= 3600]
            goals = [goals_from_odds(x["three"], x["totals"]) for x in (r, *near[-1:])]
            if len(goals) == 2 and all(goals):
                apart += [log(goals[0][i] / goals[1][i]) for i in (0, 1)]
        if mine:
            matched = lambda kind: median([r["money"].get(kind, {}).get("matched", 0) for r in mine])
            out[moment] = dict(readings=len(mine), usable=sum(r["money"]["usable"] for r in mine), matched_1x2=round(matched("MATCH_ODDS")),
                               matched_goals=round(matched("OVER_UNDER_25")), goals_from_pinnacle=round(pstdev(apart), 4) if apart else None)
    return out


def price_moves(tips: list[dict], prices: dict, stats: dict) -> dict:
    """Share of our gap to bet365's price that the price itself has closed at the late reading. 0: it does not move our way, 1: all the way."""
    per_match = defaultdict(lambda: [0., 0.])
    for tip in tips:
        ladder = prices.get(tip["match_key"], {}).get(BOOK, {}).get("ladders", {}).get(tip["stat_key"], [])
        for scope, q in {q["scope"]: q for q in tip["quotes"]}.items():
            late = market_mean([r for r in ladder if r["scope"] == scope], stats[tip["stat_key"]], scope)
            if late and tip["stat_key"] in SHOTS:
                gap = log(q["mean"] / q["market_mean"])
                pair = per_match[tip["match_key"]]
                pair[0], pair[1] = pair[0] + gap * log(late / q["market_mean"]), pair[1] + gap * gap
    size = sum(b for _, b in per_match.values())
    if len(per_match) < 2 or not size:
        return dict(matches=len(per_match))
    share = sum(a for a, _ in per_match.values()) / size
    n = len(per_match)
    return dict(matches=n, share=round(share, 3), error=round(sqrt(n / (n - 1) * sum((a - share * b) ** 2 for a, b in per_match.values())) / size, 3))


def bet365_summary(db, window: dict, stats: dict, now: datetime) -> dict:
    """Paper bets at bet365. Graded here from the stored statistics, since Unibet may have had no price for the match."""
    tips, prices, matches, found = list(db[BET365_TIPS].find(window)), [], [], []
    keys = sorted({t["match_key"] for t in tips})
    for i in range(0, len(keys), 50):
        where = {"match_key": {"$in": keys[i:i + 50]}}
        prices += db[OTHER_BOOK_PRICES].find({**where, "book": BOOK, "moment": {"$in": ["closing", "late"]}}, {"_id": 0})
        matches += db[MATCH_RESULTS_CANONICAL].find(where, {"_id": 0})
        found += db[MATCH_STATS_CANONICAL].find({**where, "period": "ALL", "stat_key": {"$in": sorted({t["stat_key"] for t in tips})}}, {"_id": 0})
    counts, last = {(r["match_key"], r["stat_key"]): r["counts"] for r in settled(tips, matches, found, now)}, last_prices(prices)
    price = [{**t, "market_moved": True, "base": dict(quotes=[{**q, "blend_mean": q["market_mean"]} for q in t["quotes"]])} for t in tips]
    return dict(matches=len(keys), with_late_price=len(last), counts_against_the_price=against_218(price, stats, counts), price_moves=price_moves(tips, last, stats),
                **{side: closing_summary([t for t in tips if t["bet"] and t["bet"]["side"] == side], last, stats, counts) for side in ("over", "under")})


def coverage(db, now: datetime, days: int = 7) -> dict:
    """How many of the matches played in the last days bet365 was read for: the day before, close to kickoff, both, and with a decision."""
    played = {f["match_key"]: f["league_key"] for f in db[FIXTURES_CANONICAL].find(
        {"start_time": {"$gte": now - timedelta(days=days), "$lte": now}, "league_key": {"$in": list(BET365_LEAGUES)}},
        {"match_key": 1, "league_key": 1, "status_type": 1}) if f.get("status_type") not in NOT_PLAYED}
    where = {"match_key": {"$in": sorted(played)}}
    read = {m: {r["match_key"] for r in db[OTHER_BOOK_PRICES].find({**where, "book": BOOK, "moment": m}, {"match_key": 1})} for m in ("now", "late")} if played else dict(now=set(), late=set())
    decided = {r["match_key"] for r in db[BET365_TIPS].find(where, {"match_key": 1})} if played else set()
    return {league: dict(matches=len(keys), before=len(keys & read["now"]), late=len(keys & read["late"]), both=len(keys & read["now"] & read["late"]), decided=len(keys & decided))
            for league in ("all", *sorted(set(played.values()))) for keys in [{k for k, l in played.items() if league in ("all", l)}]}


def lag(db, stats: dict, now: datetime, days: int) -> dict:
    """Who follows whom. Only matches that have started, and only readings from the last eight hours before kickoff, where both are read side by side."""
    followed = {r["match_key"] for r in db[OTHER_BOOK_PRICES].find({"book": BOOK, "moment": "track", "fetched_at": {"$gte": now - timedelta(days=days)}}, {"match_key": 1})}
    starts = {f["match_key"]: f["start_time"] for f in db[FIXTURES_CANONICAL].find({"match_key": {"$in": sorted(followed)}, "start_time": {"$lte": now}}, {"match_key": 1, "start_time": 1})} if followed else {}
    rows, keys = {}, sorted(starts)
    for i in range(0, len(keys), 50):
        where = {"match_key": {"$in": keys[i:i + 50]}}
        inside = lambda r, name: timedelta(0) < utc(starts[r["match_key"]]) - utc(r[name]) <= timedelta(hours=9)  # noqa: E731
        readings = [r for r in db[OTHER_BOOK_PRICES].find({**where, "book": BOOK, "source": BOOK, "moment": {"$in": ["now", "late", "track"]}}, {"_id": 0}) if inside(r, "fetched_at")]
        prices = [r for table in (MARKET_SNAPSHOTS, LINEUP_PRICES) for r in db[table].find({**where, "period": "ALL"}, {"_id": 0, "raw_payload_hash": 0}) if inside(r, "snapshot_time")]
        rows |= price_lag.moments(readings, unibet_readings([], prices, excluded_market), stats)
    return price_lag.summary(rows)


def report(db, now: datetime, days: int) -> dict:
    window = {"match_start_time": {"$gte": now - timedelta(days=days), "$lte": now}}
    average = [t for t in final_decisions(list(db[COUNT_TIPS].find({**window, "version": AVERAGE}, {"quotes": 0}))) if t.get("bet")]
    tips = list(db[OTHER_BOOK_TIPS].find({**window, "version": VERSION}))
    model = db[COUNT_MODELS].find_one({"_id": {"$gte": f"{AVERAGE}:", "$lt": f"{AVERAGE};"}}, {"matches": 0}, sort=[("_id", -1)])
    if model is None:
        raise RuntimeError("No average model has been trained")
    keys, prices, results = sorted({t["match_key"] for t in [*average, *tips]}), [], {}
    for i in range(0, len(keys), 100):
        where = {"match_key": {"$in": keys[i:i + 100]}}
        prices += db[OTHER_BOOK_PRICES].find({**where, "moment": {"$in": ["closing", "late"]}}, {"_id": 0})
        results |= {(r["match_key"], r["stat_key"]): r["counts"] for r in db[COUNT_RESULTS].find(where, {"match_key": 1, "stat_key": 1, "counts": 1})}
    last, stats = last_prices(prices), model["stats"]
    # Pinnacle is stored for every match every second hour, so this part looks at the last two weeks only.
    exchange = list(db[OTHER_BOOK_PRICES].find({"book": {"$in": ["betfair", "pinnacle"]}, "moment": {"$in": ["now", "late"]},
                                                "fetched_at": {"$gte": now - timedelta(days=min(days, 14))}}, {"_id": 0, "ladders": 0}))
    return dict(days=days, matches_with_last_prices=len(last), average_218=closing_summary(average, last, stats, results),
                variant=closing_summary([t for t in tips if t["bet"]], last, stats, results),
                same_moment_218=closing_summary([{**t, "bet": t["base"]["bet"]} for t in tips if t["base"]["bet"]], last, stats, results),
                variant_against_218=against_218(tips, stats, results), betfair=exchange_summary(exchange),
                bet365=bet365_summary(db, window, stats, now), bet365_coverage=coverage(db, now), price_lag=lag(db, stats, now, days),
                bet365_opening=bet365_opening.summary(db, stats, now))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--days", type=int, default=120)
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    print(json.dumps(report(get_database(config), datetime.now(UTC), args.days), indent=2))


if __name__ == "__main__":
    main()
