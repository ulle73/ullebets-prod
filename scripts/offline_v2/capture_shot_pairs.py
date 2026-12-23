"""131. Read-only shot clocks from the 095 sources, no player fields."""
import gzip
from hashlib import sha256
import json

import pandas as pd

from capture_shooters import OLD, ROOT, historical, recent, token
from run_outcome_evidence import audited
from ullebets_v2.config import V2Config
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database

FIELDS = ("isHome", "id", "time", "addedTime", "timeSeconds")
FOLDER = ROOT / "data/v2/research_131"
FILE = FOLDER / "clocks.json.gz"


def clocks(raw):
    if isinstance(raw, dict):
        raw = raw.get("shotmap")
    if not isinstance(raw, list) or not all(isinstance(s, dict) for s in raw):
        return []
    return sorted([[s.get("isHome"), token(s.get("id")), s.get("time"),
                    s.get("addedTime"), s.get("timeSeconds")] for s in raw], key=json.dumps)


def archive():
    path = ROOT / "data/v2/research_089/verified_counts.parquet"
    if sha256(path.read_bytes()).hexdigest() != OLD:
        raise ValueError("Unexpected archive")
    return pd.read_parquet(path)


def main():
    if FILE.exists():
        raise FileExistsError("Use the existing pinned capture")
    FOLDER.mkdir(parents=True, exist_ok=True)
    data, status = audited()
    labels = [r for r in data["counts"] if status[r["match_key"]] == "verified"]
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    try:
        rows = list(historical(db, archive(), fields_shot=FIELDS, extract=clocks))
        print("Archive", len(rows), flush=True)
        rows.extend(recent(db, labels, extract=clocks))
    finally:
        db.client.close()
    payload = json.dumps(sorted(rows, key=json.dumps), sort_keys=True, allow_nan=False).encode()
    temporary = FILE.with_suffix(".partial")
    temporary.write_bytes(gzip.compress(payload, mtime=0))
    temporary.rename(FILE)
    print("Combined", len(rows), sha256(payload).hexdigest())


if __name__ == "__main__":
    main()
