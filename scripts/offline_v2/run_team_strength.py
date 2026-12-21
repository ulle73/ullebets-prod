"""Run the registered experiment 080 replay without writes to MongoDB."""
import argparse
from datetime import datetime, UTC
from hashlib import sha256
import json
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from strength_data import archive_counts, read_live
from ullebets_v2.config import V2Config
from ullebets_v2.ev_model.team_strength import evaluate, replay
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database

CUTOFF = datetime(2026, 12, 21, 15, 50, tzinfo=UTC)
FOLDER = ROOT / "data/v2/research_080"


def inputs(reuse_digest):
    snapshot = FOLDER / "input.json"
    if reuse_digest:
        content = snapshot.read_bytes()
        if sha256(content).hexdigest() != reuse_digest.lower():
            raise ValueError("Snapshot digest mismatch")
        data = json.loads(content)
    else:
        if snapshot.exists():
            raise FileExistsError("Use --reuse-sha256 to replay the existing snapshot")
        config = V2Config.from_env(ROOT)
        ensure_v2_database(config)
        db = get_database(config)
        try:
            data = read_live(db, ROOT, CUTOFF)
        finally:
            db.client.close()
        content = json.dumps(data).encode()
        with snapshot.open("xb") as file:
            file.write(content)
    if (data["until"] != CUTOFF.timestamp() or data["audit"]["invalid_scores"]
            or data["audit"]["scores"] != len(data["prices"]) + sum(data["excluded"].values())):
        raise ValueError("Wrong cutoff or failed audit")
    return data, sha256(content).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse-sha256", help="Verify and reuse audited local inputs")
    args = parser.parse_args()
    FOLDER.mkdir(parents=True, exist_ok=True)
    old = archive_counts(ROOT)
    data, digest = inputs(args.reuse_sha256)
    live = pd.DataFrame(data["counts"])
    prices = pd.DataFrame(data["prices"])
    print(f"Snapshot {digest}", flush=True)
    frame = replay(pd.concat([old, live], ignore_index=True), prices)
    report = dict(archive_matches=old.match_key.nunique(), live_matches=live.match_key.nunique(),
                  input_digest=digest, cutoff=CUTOFF.isoformat(), score_audit=data["audit"],
                  excluded=data["excluded"], prices=len(prices),
                  **evaluate(frame, data["until"]))
    result = json.dumps(report, indent=2, allow_nan=False)
    frame.to_parquet(FOLDER / "replay.parquet", index=False)
    (FOLDER / "report.json").write_text(result, encoding="utf-8")
    print(result)


if __name__ == "__main__":
    main()
