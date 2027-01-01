"""How the odds have moved on every line of a match, and links to the same line at Unibet."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ullebets_v2.odds.fetch import UNIBET_EVENT_BASE_URL
from ullebets_v2.odds.mapper import map_unibet_odds
from ullebets_v2.odds.market_evidence import excluded_market
from ullebets_v2.read_api.corner_bets import LABELS as CORNER_LABELS, corner_bets
from ullebets_v2.read_api.goal_bets import LABELS as GOAL_LABELS, ONE_HALF, goal_bets
from ullebets_v2.read_api.other_books import read_other_books
from ullebets_v2.storage.collections import FIXTURES_CANONICAL, MARKET_OFFERS, MARKET_SNAPSHOTS, RAW_ODDS_KAMBI, TEAMPROFILES

SIDES = ("over", "under")
# bet365 has lines on these also where Unibet has none.
ALWAYS = ("cornerKicks", "shotsOnGoal", "totalShots", "yellowCards")
NOT_LINES = [*GOAL_LABELS, *CORNER_LABELS]
# Only what the mapper and the goal and corner bets read. A whole payload is close to a megabyte.
OFFER = {
    "criterion": {k: f"$$o.criterion.{k}" for k in ("id", "label", "englishLabel", "order")},
    "outcomes": {"$map": {"input": "$$o.outcomes", "as": "x", "in": {k: f"$$x.{k}" for k in ("id", "label", "englishLabel", "line", "odds", "status", "type", "participant")}}},
}


def _utc(value: Any) -> datetime | None:
    if not isinstance(value, datetime):
        return None
    return (value if value.tzinfo else value.replace(tzinfo=UTC)).astimezone(UTC)


def _history(database: Any, match_key: str, kickoff: datetime | None) -> dict[str, list[list]]:
    """offer key -> [time, over, under] for every capture before kickoff."""
    fields = {"_id": 0, "offer_key": 1, "snapshot_key": 1, "raw_payload_hash": 1, "stat_key": 1, "scope": 1, "period": 1, "line": 1,
              "event_id": 1, "match_key": 1, "over_odds": 1, "under_odds": 1, "snapshot_time": 1}
    lines: dict[str, dict[datetime, list]] = {}
    for row in database[MARKET_SNAPSHOTS].find({"match_key": match_key}, fields):
        at = _utc(row.get("snapshot_time"))
        if at is None or (kickoff and at >= kickoff) or excluded_market(row):
            continue
        # The same capture can be stored under two labels.
        lines.setdefault(row["offer_key"], {})[at] = [at.isoformat(), row.get("over_odds"), row.get("under_odds")]
    return {key: [points[at] for at in sorted(points)] for key, points in lines.items()}


def _outcomes(offers: list[dict], fixture: dict, stored: dict[str, dict]) -> dict[str, dict[str, int]]:
    """offer key -> Unibet's own id for over and under. Only where line and odds equal what we have stored."""
    best: dict[str, dict[str, int]] = {}
    size = 0
    # Unibet can list the teams the other way around. The stored odds tell which way fits.
    for turned in (False, True):
        found: dict[str, dict[str, int]] = {}
        hits = 0
        for offer in offers:
            for outcome in offer.get("outcomes") or []:
                if outcome.get("id") is None or outcome.get("status") not in (None, "OPEN"):
                    continue
                for row in map_unibet_odds([{**offer, "outcomes": [outcome]}], fixture.get("home_team_name"), fixture.get("away_team_name"), source_reversed=turned):
                    key = f"{fixture['match_key']}|{row['statKey']}|{row['scope']}|{row['period']}|{row['line']}"
                    for side in SIDES:
                        if row["odds"][side] is not None and (stored.get(key) or {}).get(f"{side}_odds") == row["odds"][side]:
                            found.setdefault(key, {})[side] = outcome["id"]
                            hits += 1
        if hits > size:
            best, size = found, hits
    return best


def _earlier(database: Any, fixture: dict, stats: list[str], now: datetime, kickoff: datetime | None) -> dict[str, list[dict]]:
    """Every earlier match of both teams, home and away, with the count per statistic and period: [the team, the opponent]."""
    teams = {side: fixture.get(f"{side}_team_key") for side in ("home", "away")}
    keys = [key for key in teams.values() if key]
    result: dict[str, list[dict]] = {"home": [], "away": []}
    if not keys or not stats:
        return result
    before = min(now, kickoff) if kickoff else now
    # Newest saved day per team and venue. It holds the most matches, and the time check below removes those played later.
    fields = {"_id": 0, "team_key": 1, "match_type": 1, **{f"statistics.for.{stat}": 1 for stat in stats}}
    profiles = [profile for team in dict.fromkeys(keys) for venue in ("home", "away")
                for profile in database[TEAMPROFILES].find({"team_key": team, "match_type": venue, "profile_date": {"$lt": "current"}}, fields, sort=[("profile_date", -1)], limit=1)]
    for profile in profiles:
        team, venue = profile["team_key"], profile["match_type"]
        matches: dict[str, dict] = {}
        for stat, periods in ((profile.get("statistics") or {}).get("for") or {}).items():
            for period, values in (periods or {}).items():
                for row in (values or {}).get("history") or []:
                    if not isinstance(row.get("timestamp"), (int, float)) or row["timestamp"] >= before.timestamp() or not isinstance(row.get("val"), (int, float)):
                        continue
                    match = matches.setdefault(str(row.get("matchId")), {"id": str(row.get("matchId")), "date": row.get("date"), "at": row["timestamp"], "opponent": row.get("opp"), "venue": venue, "counts": {}})
                    match["counts"].setdefault(stat, {})[period] = [row["val"], row.get("oppVal")]
        for side, key in teams.items():
            if key == team:
                result[side] += matches.values()
    return {side: sorted(rows, key=lambda m: m["at"], reverse=True) for side, rows in result.items()}


def read_prices(database: Any, match_key: str, *, now: datetime | None = None) -> dict[str, Any] | None:
    fixture = database[FIXTURES_CANONICAL].find_one({"match_key": match_key}, {"_id": 0})
    if fixture is None:
        return None
    now, kickoff = now or datetime.now(UTC), _utc(fixture.get("start_time"))
    history, links, event = _history(database, match_key, kickoff), {}, None
    goals = corners = None
    if kickoff and now < kickoff:
        raw = next(iter(database[RAW_ODDS_KAMBI].aggregate([
            {"$match": {"match_key": match_key, "payload_kind": "event_odds"}}, {"$sort": {"fetched_at": -1}}, {"$limit": 1},
            {"$project": {"_id": 0, "event_id": 1, "fetched_at": 1, "payload.events.homeName": 1, "payload.events.awayName": 1, "offers": {"$map": {"input": {"$filter": {
                "input": "$payload.betOffers", "as": "o", "cond": {"$or": [
                    {"$eq": ["$$o.betOfferType.englishName", "Over/Under"]}, {"$in": ["$$o.criterion.englishLabel", NOT_LINES]},
                    {"$regexMatch": {"input": {"$ifNull": ["$$o.criterion.englishLabel", ""]}, "regex": f"{ONE_HALF}$"}}]}}}, "as": "o", "in": OFFER}}}}])), None)
        if raw:
            event = f"{UNIBET_EVENT_BASE_URL}/{raw['event_id']}"
            offers = raw.get("offers") or []
            source = offers, next(iter((raw.get("payload") or {}).get("events") or []), {}), _utc(raw.get("fetched_at"))
            goals, corners = goal_bets(*source), corner_bets(*source)
            lined = [o for o in offers if (name := str((o.get("criterion") or {}).get("englishLabel"))) not in NOT_LINES and not name.endswith(ONE_HALF)]
            stored = {row["offer_key"]: row for row in database[MARKET_OFFERS].find({"match_key": match_key}, {"_id": 0, "offer_key": 1, "over_odds": 1, "under_odds": 1})}
            # The address opens the match with the line in the bet slip, without a stake. Nothing is placed.
            links = {key: {side: f"{event}?coupon=single%7C{outcome}%7C%7Cappend%7C" for side, outcome in sides.items()}
                     for key, sides in _outcomes(lined, fixture, stored).items()}
    stats = sorted({*ALWAYS, *(key.split("|")[1] for key in history)})
    return {"matchKey": match_key, "eventUrl": event, "goalBets": goals, "cornerBets": corners, "otherLines": read_other_books(database, match_key, kickoff)["lines"], "earlier": _earlier(database, fixture, stats, now, kickoff),
            "lines": {key: {"history": history.get(key, []), "links": links.get(key, {})} for key in sorted({*history, *links})}}
