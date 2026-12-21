"""Capture all same-event V2 full-time thresholds for the audited 081 cohort."""
import gzip
from hashlib import sha256
import json

from capture_player_prices import SOURCE
from run_price_coherence import ROOT, STATS, inputs
from ullebets_v2.config import V2Config
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database

FOLDER = ROOT / "data/v2/research_085"
FIELDS = ["match_key", "stat_key", "snapshot_key", "scope", "snapshot_time", "match_start_time",
          "line", "over_odds", "under_odds", "offer_key", "raw_payload_hash", "event_id"]


def capture(db, prices):
    keys = sorted({row["match_key"] for row in prices})
    receipts = {(row["match_key"], row["observed"]) for row in prices}
    query = {"match_key": {"$in": keys}, "stat_key": {"$in": list(STATS)},
             "period": "ALL", "invalid_for_model": False, "source_provider": "kambi"}
    cursor = db.market_snapshots.find(query, {**dict.fromkeys(FIELDS, 1), "_id": 0})
    for row in cursor:
        row["snapshot_time"] = row["snapshot_time"].timestamp()
        row["match_start_time"] = row["match_start_time"].timestamp()
        if (row["match_key"], row["snapshot_time"]) in receipts:
            yield row


def main():
    data, _ = inputs(SOURCE)
    FOLDER.mkdir(parents=True, exist_ok=True)
    file = FOLDER / "ladders.json.gz"
    if file.exists():
        raise FileExistsError("Use the existing pinned ladder capture")
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    try:
        rows = sorted(capture(db, data["prices"]), key=lambda r: r["snapshot_key"])
    finally:
        db.client.close()
    content = json.dumps(dict(source=SOURCE, rows=rows), sort_keys=True, allow_nan=False).encode()
    temp = file.with_suffix(".partial")
    temp.write_bytes(gzip.compress(content, mtime=0))
    temp.rename(file)
    print("Snapshots", len(rows), "content digest", sha256(content).hexdigest())


if __name__ == "__main__":
    main()
