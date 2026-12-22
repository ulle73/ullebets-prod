"""Verify published scope exclusions against complete V2 event payloads, read only."""
from collections import Counter
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from ullebets_v2.config import V2Config
from ullebets_v2.odds.interval_evidence import is_interval_snapshot
from ullebets_v2.odds.mapper import REGULATION_CRITERIA, is_interval_market, map_unibet_odds
from ullebets_v2.odds.market_evidence import scope_keys
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database
from ullebets_v2.support.schemas import stable_json_hash


def check(snapshot, payload):
    """Match both directions. Never exclude if the original market also has that price."""
    event, = payload["events"]
    if str(event["id"]) != str(snapshot["event_id"]):
        raise ValueError("Wrong event")
    stat = snapshot["stat_key"]
    wanted = snapshot["over_odds"], snapshot["under_odds"]
    scopes = set()
    for offer in payload["betOffers"]:
        if str(offer.get("eventId")) != str(event["id"]):
            continue
        c = offer["criterion"]
        identity = REGULATION_CRITERIA.get(str(c["id"]))
        if is_interval_market(c["label"], offer):
            interval = {2100095462: "cornerKicks", 2100121908: "shotsOnGoal"}.get(c["id"])
            if interval != stat or c.get("order") not in ([0, 4], [0, 14]):
                continue
            scope = "interval"
        elif identity and identity[:2] == (stat, snapshot["period"]):
            scope = identity[2]
        else:
            continue
        prices = {p["type"]: p["odds"] / 1000 for p in offer["outcomes"]
                  if p.get("line") == snapshot["line"] * 1000 and p.get("odds")}
        if prices and (prices.get("OT_OVER"), prices.get("OT_UNDER")) == wanted:
            scopes.add(scope)
    if len(scopes) != 1 or snapshot["scope"] in scopes:
        raise ValueError("No unique conflicting source")
    original, = scopes
    if original == "interval":
        if "Inter" not in (event["homeName"], event["awayName"]):
            raise ValueError("Unexpected interval collision")
    elif snapshot["scope"] != "total" or event[original + "Name"] != "Sydney":
        raise ValueError("Unexpected team collision")
    return stat, original


def audit(db):
    keys = scope_keys()
    matches = sorted({key.split("|")[0] for key in keys})
    query = {"match_key": {"$in": matches}}
    raw = {}
    mapped = {}
    for row in db.raw_odds_kambi.find(dict(query, payload_kind="event_odds", source_provider="kambi")):
        body = row["payload"]
        if stable_json_hash(body) != row["payload_hash"]:
            raise ValueError("Wrong payload digest")
        key = row["match_key"], row["event_id"], row["fetched_at"], row["payload_hash"]
        raw[key] = body
        event, = body["events"]
        mapped[key] = map_unibet_odds(body["betOffers"], event["homeName"], event["awayName"])
    seen = set()
    reasons = Counter()
    retained = 0
    for s in db.market_snapshots.find(query):
        if s["stat_key"] not in {"totalShots", "shotsOnGoal", "cornerKicks"}:
            continue
        receipt = s["match_key"], s["event_id"], s["snapshot_time"], s["raw_payload_hash"]
        body = raw[receipt]
        if s["snapshot_key"] in keys:
            reasons[check(s, body)] += 1
            seen.add(s["snapshot_key"])
        else:
            if is_interval_snapshot(s):
                continue
            quotes = mapped[receipt]
            if not any((p["statKey"], p["period"], p["scope"], p["line"], p["odds"]["over"], p["odds"]["under"])
                       == (s["stat_key"], s["period"], s["scope"], s["line"], s["over_odds"], s["under_odds"])
                       for p in quotes):
                raise ValueError(f"Lost existing price {s['snapshot_key']}")
            retained += 1
    if seen != keys or sum(reasons.values()) != len(keys):
        raise ValueError("Incomplete or duplicate evidence")
    print("matches", len(matches), "receipts", len(raw), "retained", retained, reasons)


if __name__ == "__main__":
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    database = get_database(config)
    try:
        audit(database)
    finally:
        database.client.close()
