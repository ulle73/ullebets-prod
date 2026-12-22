"""Capture only same-receipt player and comparison prices for research 083."""
import gzip
from hashlib import sha256
import json

from run_price_coherence import ROOT, inputs
from ullebets_v2.config import V2Config
from ullebets_v2.ev_model.adaptive import BASE
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database

SOURCE = "d0188ab6fb435e930e9a2d02347c22456420f0c07fefddc67b30b0fe20b19d0c"
FOLDER = ROOT / "data/v2/research_083"
CRITERIA = [1002035662, 1004544421, 1002035664, 1001159807]
FIELDS = ("type", "participantId", "eventParticipantId", "odds", "line", "status", "changedDate")


def raw_receipts(db, matches, *, criteria=CRITERIA, inventory_totals=False):
    condition = {"$in": ["$$o.criterion.id", criteria]}
    if inventory_totals:
        condition = {"$or": [condition, {"$eq": ["$$o.betOfferType.id", 6]}]}
    projection = {"_id": 0, "match_key": 1, "event_id": 1, "match_start_time": 1,
                  "payload_hash": 1, "fetched_at": 1, "events": "$payload.events",
                  "offers": {"$filter": {"input": "$payload.betOffers", "as": "o",
                                         "cond": condition}}}
    pipeline = [{"$match": {"payload_kind": "event_odds", "source_provider": "kambi",
                            "match_key": {"$in": matches}}}, {"$project": projection}]
    for row in db.raw_odds_kambi.aggregate(pipeline, maxTimeMS=60000):
        row["fetched_at"] = row["fetched_at"].timestamp()
        row["match_start_time"] = row["match_start_time"].timestamp()
        offers = row["offers"]
        row["offers"] = [
            dict(criterion=o["criterion"]["id"], lifetime=o["criterion"].get("lifetime"),
                 kind=o["betOfferType"]["id"], tags=o.get("tags", []), event_id=str(o["eventId"]),
                 outcomes=[{k: p.get(k) for k in FIELDS} for p in o["outcomes"]])
            for o in offers
        ]
        if inventory_totals:
            for item, o in zip(row["offers"], offers, strict=True):
                item.update(label=o["criterion"].get("englishLabel"), order=o["criterion"].get("order"))
        yield row


def capture(db, matches, prices):
    wanted = {p["key"] for p in prices if p["match_key"] in matches}
    receipts = {(p["match_key"], p["observed"]) for p in prices if p["key"] in wanted}
    snapshots = []
    for row in db.market_snapshots.find(
        {"match_key": {"$in": matches}, "period": "ALL", "stat_key": {"$in": [
            "cornerKicks", "shotsOnGoal", "totalShots"]}}, {"_id": 0}
    ):
        key = f"{BASE}|{row['snapshot_key']}|over"
        if key not in wanted:
            continue
        row["snapshot_time"] = row["snapshot_time"].timestamp()
        row["match_start_time"] = row["match_start_time"].timestamp()
        row.pop("captured_at", None)
        snapshots.append(dict(row, key=key))
    raw = [r for r in raw_receipts(db, matches) if (r["match_key"], r["fetched_at"]) in receipts]
    return dict(matches=matches, source=SOURCE, snapshots=snapshots, raw=raw)


def main():
    data, _ = inputs(SOURCE)
    matches = sorted({row["match_key"] for row in data["prices"]})
    FOLDER.mkdir(parents=True, exist_ok=True)
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    try:
        for i in range(0, len(matches), 32):
            keys = matches[i:i+32]
            file = FOLDER / f"capture-{i:03}.json.gz"
            if file.exists():
                continue
            batch = capture(db, keys, data["prices"])
            payload = json.dumps(batch, sort_keys=True, allow_nan=False).encode()
            temp = file.with_suffix(".partial")
            temp.write_bytes(gzip.compress(payload, mtime=0))
            temp.rename(file)
            print(file.name, len(batch["raw"]), len(batch["snapshots"]), flush=True)
    finally:
        db.client.close()
    print("Capture digest", digest())


def digest():
    return sha256(b"".join(p.read_bytes() for p in sorted(FOLDER.glob("capture-*.json.gz")))).hexdigest()


if __name__ == "__main__":
    main()
