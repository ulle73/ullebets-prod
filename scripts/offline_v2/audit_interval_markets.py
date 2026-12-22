"""Reproduce the exact historical interval exclusion set from V2, read-only."""
from collections import Counter, defaultdict
from datetime import datetime, UTC
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from ullebets_v2.config import V2Config
from ullebets_v2.odds.mapper import INTERVAL_CRITERIA
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database

CUTOFF = datetime(2026, 12, 22, 20, 10, tzinfo=UTC)
CRITERIA = {
    2100095462: ("cornerKicks", "total"),
    2100128725: ("cornerKicks", "home"),
    2100128726: ("cornerKicks", "away"),
    2100121908: ("shotsOnGoal", "total"),
}


def receipt(row):
    return row["match_key"], str(row["event_id"]), row["payload_hash"], row["fetched_at"]


def exclude(raw, snapshots):
    # Identical prices can be received on two different occasions.
    evidence = {}
    for row in raw:
        k = receipt(row)
        if k in evidence:
            raise ValueError("Duplicate raw receipt")
        prices = set()
        for offer in row["offers"]:
            c = offer["criterion"]
            if c["order"] not in ([0, 4], [0, 14]) or str(offer["eventId"]) != k[1]:
                raise ValueError("Unexpected interval or event")
            for outcome in offer["outcomes"]:
                if outcome["type"] != "OT_OVER":
                    raise ValueError("Unexpected interval side")
                prices.add((*CRITERIA[c["id"]], outcome["line"] / 1000, outcome["odds"] / 1000))
        evidence[k] = prices
    groups = defaultdict(list)
    for s in snapshots:
        match = s["match_key"]
        k = (match, str(s["event_id"]), s["raw_payload_hash"], s["snapshot_time"])
        sig = (s["stat_key"], s["scope"], s["line"], s["over_odds"])
        if (s["period"] != "ALL" or s["under_odds"] is not None
                or sig not in evidence.get(k, set())):
            continue
        suffix = "|".join([s["stat_key"], s["scope"], "ALL", str(s["line"]), s["snapshot_label"]])
        if s["snapshot_key"] != f"{match}|{match}|{suffix}" or not match.startswith("sofascore:"):
            raise ValueError("Unexpected snapshot identity")
        groups[suffix].append(int(match.split(":")[1]))
    return {suffix: sorted(ids) for suffix, ids in sorted(groups.items())}


def collect(db):
    if {str(k) for k in CRITERIA} != INTERVAL_CRITERIA:
        raise ValueError("Review interval criteria before rebuilding")
    match = {"payload_kind": "event_odds", "source_provider": "kambi", "fetched_at": {"$lt": CUTOFF}}
    project = {"match_key": 1, "event_id": 1, "payload_hash": 1, "fetched_at": 1,
               "offers": {"$filter": {"input": "$payload.betOffers", "as": "o",
                                      "cond": {"$in": ["$$o.criterion.id", list(CRITERIA)]}}}}
    raw = db.raw_odds_kambi.aggregate([{"$match": match}, {"$project": project},
                                      {"$match": {"offers.0": {"$exists": True}}}], maxTimeMS=120000)
    query = {"snapshot_time": {"$lt": CUTOFF}, "period": "ALL",
             "stat_key": {"$in": ["shotsOnGoal", "cornerKicks"]}, "under_odds": None}
    fields = ("match_key", "event_id", "snapshot_key", "snapshot_label", "snapshot_time", "raw_payload_hash",
              "stat_key", "scope", "period", "line", "over_odds", "under_odds")
    return exclude(raw, db.market_snapshots.find(query, {k: 1 for k in fields}))


def main():
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    try:
        groups = collect(db)
    finally:
        db.client.close()
    counts = Counter(name.split("|")[0] for name, ids in groups.items() for _ in ids)
    content = json.dumps(groups, sort_keys=True).encode()
    print(counts, len({i for ids in groups.values() for i in ids}), sha256(content).hexdigest())
    path = ROOT / "src/ullebets_v2/odds/interval_snapshots.json"
    if json.loads(path.read_bytes()) != groups:
        raise ValueError("Historical exclusion set mismatch")


if __name__ == "__main__":
    main()
