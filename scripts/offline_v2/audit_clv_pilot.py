"""Read-only V2 source check for the pinned corner pilot (no collection writes)."""
from collections import Counter
import os

from clv_pilot import PIN, DECISION, CLOSE, EARLY, dt, json, prepare, excluded_snapshot_keys
from ullebets_v2.odds.mapper import map_unibet_odds
from ullebets_v2.support.schemas import stable_json_hash


def audit(db, stat="cornerKicks", data=None, panel=None):
    if db.name != "ullebets_v2":
        raise ValueError("Unexpected database")
    if data is None:
        data = json.loads(PIN.read_bytes())
    end = dt("2026-12-23T00:00:00+00:00")
    official = list(db.closing_lines.find({
        "closing_is_official": True, "closing_quality": "t10",
        "closing_snapshot_label": CLOSE, "closing_snapshot_time": {"$lt": end}
    }, {"_id": 0, "price_history": 0}))
    print("official rows / fixtures by month", len(official),
          Counter(t[:7] for _, t in {(r["match_key"], r["match_start_time"].isoformat()) for r in official}))
    closes = {(r["match_key"], r["offer_key"]): r for r in official}
    if len(closes) != len(official):
        raise ValueError("Duplicate official key")
    query = {"match_key": {"$in": list(data)}, "stat_key": stat,
             "source_provider": "kambi", "invalid_for_model": False,
             "snapshot_label": {"$in": [EARLY, DECISION, CLOSE]}}
    snaps = {}
    for r in db.market_snapshots.find(query):
        k = (r["match_key"], r["snapshot_label"], r["scope"], r["period"], r["line"])
        if k in snaps:
            raise ValueError("Duplicate snapshot")
        snaps[k] = r
    raw = {}
    for r in db.raw_odds_kambi.find({"match_key": query["match_key"], "payload_kind": "event_odds",
                                     "source_provider": "kambi", "payload_hash": {"$in": list({
                                         s["raw_payload_hash"] for s in snaps.values()})}}):
        body = r["payload"]
        if stable_json_hash(body) != r["payload_hash"]:
            raise ValueError("Wrong hash")
        event, = body["events"]
        if str(event["id"]) != str(r["event_id"]):
            raise ValueError("Wrong event")
        mapped = map_unibet_odds(body["betOffers"], event["homeName"], event["awayName"])
        raw[r["match_key"], r["event_id"], r["fetched_at"], r["payload_hash"]] = {
            (p["statKey"], p["period"], p["scope"], p["line"], p["odds"]["over"], p["odds"]["under"])
            for p in mapped}
    count = Counter()
    verified = {}
    for mid, (ko, rows) in data.items():
        choices, by = prepare(mid, ko, rows, stat, panel) if panel else prepare(mid, ko, rows)
        for key in choices:
            scope, period, line, side = key
            current = snaps[mid, DECISION, scope, period, line]
            for cp in (EARLY, DECISION, CLOSE):
                if cp != CLOSE and (cp, key) not in by:
                    continue
                r = snaps[mid, cp, scope, period, line]
                receipt = mid, r["event_id"], r["snapshot_time"], r["raw_payload_hash"]
                if r["snapshot_key"] in excluded_snapshot_keys():
                    raise ValueError("Excluded snapshot")
                if cp == CLOSE:
                    obs = r["snapshot_time"].isoformat()
                    odds = r[side+"_odds"]
                    if not (choices[key][2] < dt(obs) < dt(ko) and odds and odds > 1
                            and {v[4] for v in by[DECISION, key].values()} == {odds}):
                        raise ValueError("Official price or timing mismatch")
                    if (cp, key) in by:
                        v = by[cp, key]["V6"]
                        if (dt(v[0]), v[2]) != (dt(obs), odds):
                            raise ValueError("Published close mismatch")
                    else:
                        count["without_close_forecast"] += 1
                else:
                    obs, _, odds, _, _ = by[cp, key]["V6"]
                if not ((stat, period, scope, line, r["over_odds"], r["under_odds"]) in raw[receipt]
                        and r["match_start_time"] == dt(ko) and r["snapshot_time"] == dt(obs)
                        and r[side+"_odds"] == odds and r["event_id"] == current["event_id"]
                        and r["offer_key"] == current["offer_key"]):
                    raise ValueError((mid, key, cp))
                count[cp] += 1
                if cp == CLOSE:
                    c = closes[mid, r["offer_key"]]
                    if (c["stat_key"], c["period"], c["scope"], c["line"]) != (stat, period, scope, line):
                        raise ValueError("Close identity mismatch")
                    if not (c["closing_snapshot_time"] == dt(obs) and c["match_start_time"] == dt(ko)
                            and c["event_id"] == r["event_id"] and c["closing_"+side+"_odds"] == odds
                            and c.get("eligible_for_promotion_clv", True) is True):
                        raise ValueError("Close mismatch")
                    verified[mid, stat, *key] = (dt(obs), odds)
    august = [r["match_key"] for r in official if r["match_start_time"].month == 8]
    print("August in-domain T30 corner formulas", db.formula_observations.distinct("formula_id", {
        "match_key": {"$in": sorted(set(august))}, "snapshot_label": DECISION,
        "valid_for_comparison": True, "domain_status": "in_domain", "stat_key": "cornerKicks"}))
    print("raw receipts", len(raw), "verified sides", count)
    return verified


if __name__ == "__main__":
    from pymongo import MongoClient
    with MongoClient(os.environ["MONGODB_URI"], tz_aware=True) as client:
        audit(client.ullebets_v2)
