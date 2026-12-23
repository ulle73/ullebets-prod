"""Capture pseudonymous prior shot and price identities for 095."""
from datetime import datetime
import gzip
from hashlib import sha256
import json
import unicodedata

import pandas as pd

from capture_player_prices import ROOT, digest
from run_ordinal import RAW_HASH
from run_outcome_evidence import audited
from run_player_signal import receipt_index
from run_pressure import OLD
from strength_data import START
from ullebets_v2.config import V2Config
from ullebets_v2.ev_model.player_signal import TARGETS
from ullebets_v2.fixtures.replay import canonical_json_hash
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database

FOLDER = ROOT / "data/v2/research_095"


def token(value):
    if not value:
        return None
    return sha256(str(value).encode("utf-8")).hexdigest()[:32]


def name_key(name):
    if not name or not isinstance(name, str):
        return None
    parts = unicodedata.normalize("NFKD", name.casefold())
    return token("".join(c for c in parts if c.isalnum()))


def shots(raw):
    if isinstance(raw, dict):
        raw = raw.get("shotmap")
    if not isinstance(raw, list):
        return []
    result = []
    for item in raw:
        player = item.get("player") or {}
        result.append([item.get("isHome"), token(item.get("id")), token(player.get("id")),
                       name_key(player.get("name")), item.get("xg")])
    return sorted(result, key=json.dumps)


def historical(db, old, *, extract=shots, fields_shot=("isHome", "id", "player.id", "player.name", "xg")):
    ids = set(old.match_key)
    for path in sorted((ROOT / "data/teamstats").glob("*match_stats.json")):
        if path.stat().st_mtime >= START.timestamp():
            raise ValueError("Unverified file date")
        blob = json.loads(path.read_text(encoding="utf-8-sig"))
        rows = blob.get("full", []) if isinstance(blob, dict) else blob
        for row in rows:
            if isinstance(row, dict) and row.get("shotmap") and f"sofascore:{row.get('matchId')}" in ids:
                yield project(row, extract)
    fields = ["matchId", "homeTeamId", "awayTeamId", "timestamp", "savedAt"]
    projection = {f"full.{k}": 1 for k in fields}
    for k in ("shotmap", "shotmap.shotmap"):
        for field in fields_shot:
            projection[f"full.{k}.{field}"] = 1
    for doc in db.client["app"]["teamstats"].find(
            {"full.timestamp": {"$lt": int(START.timestamp())}}, projection, batch_size=25):
        for row in doc.get("full", []):
            if (not row.get("savedAt") or not row.get("shotmap")
                    or f"sofascore:{row.get('matchId')}" not in ids):
                continue
            saved = datetime.fromisoformat(row["savedAt"])
            if saved.tzinfo and row["timestamp"] + 10800 <= saved.timestamp() < START.timestamp():
                yield project(row, extract)


def project(row, extract=shots):
    return dict(match_key=f"sofascore:{row['matchId']}", home=str(row.get("homeTeamId")),
                away=str(row.get("awayTeamId")), start=row.get("timestamp"),
                available=START.timestamp(), shots=extract(row.get("shotmap")))


def recent(db, labels, *, extract=shots):
    wanted = {r["match_key"]: r for r in labels if r["stat"] == "totalShots"}
    fields = {"match_key": 1, "source_match_id": 1, "payload": 1, "payload_hash": 1, "fetched_at": 1}
    from capture_outcome_evidence import FILE as EVIDENCE
    records = json.loads(gzip.decompress(EVIDENCE.read_bytes()))["records"]
    for row in db.raw_shotmaps.find({"match_key": {"$in": sorted(wanted)}}, fields, batch_size=100):
        key = row["match_key"]
        if row["fetched_at"].timestamp() != records[key]["fetched"]:
            continue
        if ("sofascore:" + str(row["source_match_id"]) != key
                or canonical_json_hash(row["payload"]) != row["payload_hash"]):
            raise ValueError("Mismatched shotmap")
        yield dict(**{k: wanted[key][k] for k in ("match_key", "home", "away", "start", "available")},
                   shots=extract(row["payload"]))


def names(db, raw):
    projection = {"_id": 0, "match_key": 1, "payload_hash": 1, "fetched_at": 1, "event_id": 1,
                  "offers": {"$filter": {"input": "$payload.betOffers", "as": "o",
                                         "cond": {"$in": ["$$o.criterion.id", list(TARGETS.values())]}}}}
    matches = sorted({m for m, _ in raw})
    for i in range(0, len(matches), 32):
        query = {"payload_kind": "event_odds", "source_provider": "kambi",
                 "match_key": {"$in": matches[i:i+32]}}
        for row in db.raw_odds_kambi.aggregate([{"$match": query}, {"$project": projection}], maxTimeMS=60000):
            key = row["match_key"], row["fetched_at"].timestamp()
            if key not in raw:
                continue
            if any(row[k] != raw[key][k] for k in ("payload_hash", "event_id")):
                raise ValueError("Wrong player price receipt")
            participants = {}
            for offer in row["offers"]:
                for item in offer["outcomes"]:
                    pid = token(item.get("participantId"))
                    code = name_key(item.get("participant"))
                    if pid and participants.setdefault(pid, code) != code:
                        participants[pid] = None
            yield [*key, participants]


def main():
    FOLDER.mkdir(parents=True, exist_ok=True)
    data, status = audited()
    path = ROOT / "data/v2/research_089/verified_counts.parquet"
    if sha256(path.read_bytes()).hexdigest() != OLD or digest() != RAW_HASH:
        raise ValueError("Wrong historical inputs")
    raw, _, _ = receipt_index(data["prices"])
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    try:
        labels = [r for r in data["counts"] if status[r["match_key"]] == "verified"]
        for name, stream in [("historical", historical(db, pd.read_parquet(path))),
                             ("recent", recent(db, labels)), ("names", names(db, raw))]:
            file = FOLDER / f"{name}.json.gz"
            if not file.exists():
                rows = sorted(stream, key=json.dumps)
                payload = json.dumps(rows, sort_keys=True, allow_nan=False).encode()
                temp = file.with_suffix(".partial")
                temp.write_bytes(gzip.compress(payload, mtime=0))
                temp.rename(file)
            payload = gzip.decompress(file.read_bytes())
            print(name, len(json.loads(payload)), sha256(payload).hexdigest(), flush=True)
    finally:
        db.client.close()


if __name__ == "__main__":
    main()
