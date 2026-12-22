"""Capture V2 evidence for 081 outcomes with no updates to any source."""
import gzip
from hashlib import sha256
import json

from capture_player_prices import ROOT, SOURCE
from run_price_coherence import CUTOFF, inputs
from ullebets_v2.ev_model.training_receipts import capture
from ullebets_v2.config import V2Config
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database

FOLDER = ROOT / "data/v2/research_091"
FILE = FOLDER / "evidence.json.gz"


def main():
    FOLDER.mkdir(parents=True, exist_ok=True)
    if FILE.exists():
        raise FileExistsError("Use the pinned capture")
    data, _ = inputs(SOURCE)
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    try:
        records = capture(db, data["counts"], cutoff=CUTOFF)
    finally:
        db.client.close()
    content = json.dumps(dict(input_digest=SOURCE, records=records), sort_keys=True, allow_nan=False).encode()
    with FILE.open("xb") as file:
        file.write(gzip.compress(content, mtime=0))
    print(len(records), sha256(content).hexdigest())


if __name__ == "__main__":
    main()
