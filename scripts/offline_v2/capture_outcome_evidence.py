"""Capture V2 evidence for 081 outcomes with no updates to any source."""
import gzip
from hashlib import sha256
import json

from capture_archive_counts import compact
from capture_player_prices import ROOT, SOURCE
from run_price_coherence import CUTOFF, inputs
from strength_data import teams
from ullebets_v2.config import V2Config
from ullebets_v2.fixtures.replay import canonical_json_hash
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database

FOLDER = ROOT / "data/v2/research_091"
FILE = FOLDER / "evidence.json.gz"
SOURCES = ("raw_results", "raw_match_statistics", "raw_incidents")


def extract(kind, payload):
    if kind == "raw_match_statistics":
        return compact(dict(matchId=0, matchDetails=payload), kind)["items"]
    if kind == "raw_incidents":
        return [{k: item.get(k) for k in ("text", "time", "homeScore", "awayScore", "isLive")}
                for item in payload if isinstance(item, dict) and item.get("incidentType") == "period"]
    event = payload.get("event", payload)
    record = {k: event.get(k) for k in ("id", "status", "homeScore", "awayScore", "startTimestamp")}
    for side in ("home", "away"):
        record[side] = (event.get(side + "Team") or {}).get("id")
    return record


def capture(db, counts, *, cutoff=CUTOFF):
    query = {"match_key": {"$in": sorted({row["match_key"] for row in counts})},
             "fetched_at": {"$lt": cutoff}}
    matches = {}
    for result in db.match_results_canonical.find(query):
        home, away = teams(result)
        key = result["match_key"]
        if key in matches:
            raise ValueError("Duplicate canonical result")
        matches[key] = dict(home=home, away=away, start=result["start_time"].timestamp(),
                            fetched=result["fetched_at"].timestamp(),
                            score=[result.get("home_score"), result.get("away_score")],
                            evidence={kind: [] for kind in SOURCES})
    projection = {k: 1 for k in ("match_key", "source_match_id", "payload", "payload_hash", "fetched_at")}
    for kind in SOURCES:
        linked = 0
        for row in db[kind].find(query, projection, batch_size=100):
            key = row["match_key"]
            record = matches.get(key)
            if record is None or record["fetched"] != row["fetched_at"].timestamp():
                continue
            payload = row["payload"]
            record["evidence"][kind].append(dict(
                id=str(row["source_match_id"]), digest=row["payload_hash"],
                valid=canonical_json_hash(payload) == row["payload_hash"],
                data=extract(kind, payload)))
            linked += 1
        print(kind, linked, flush=True)
    return matches


def main():
    FOLDER.mkdir(parents=True, exist_ok=True)
    if FILE.exists():
        raise FileExistsError("Use the pinned capture")
    data, _ = inputs(SOURCE)
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    try:
        records = capture(db, data["counts"])
    finally:
        db.client.close()
    content = json.dumps(dict(input_digest=SOURCE, records=records), sort_keys=True, allow_nan=False).encode()
    with FILE.open("xb") as file:
        file.write(gzip.compress(content, mtime=0))
    print(len(records), sha256(content).hexdigest())


if __name__ == "__main__":
    main()
