"""Capture companion 1X2 and total-goals prices for previously audited receipts."""
import gzip
from hashlib import sha256
import json

from capture_player_prices import ROOT, SOURCE, raw_receipts
from run_price_coherence import inputs
from ullebets_v2.config import V2Config
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database

FOLDER = ROOT / "data/v2/research_090"
CRITERIA = [1001159858, 1001159926]


def digest(folder=FOLDER):
    return sha256(b"".join(p.read_bytes() for p in sorted(folder.glob("context-*.json.gz")))).hexdigest()


def capture_context(folder, criteria, *, inventory_totals=False):
    data, _ = inputs(SOURCE)
    wanted = {(p["match_key"], p["observed"]) for p in data["prices"]}
    matches = sorted({m for m, _ in wanted})
    folder.mkdir(parents=True, exist_ok=True)
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    try:
        for i in range(0, len(matches), 32):
            keys = matches[i:i+32]
            file = folder / f"context-{i:03}.json.gz"
            if file.exists():
                continue
            batch = [r for r in raw_receipts(db, keys, criteria=criteria, inventory_totals=inventory_totals)
                     if (r["match_key"], r["fetched_at"]) in wanted]
            payload = json.dumps(batch, sort_keys=True, allow_nan=False).encode()
            temp = file.with_suffix(".partial")
            temp.write_bytes(gzip.compress(payload, mtime=0))
            temp.rename(file)
            print(file.name, len(batch), flush=True)
    finally:
        db.client.close()
    print("Capture digest", digest(folder))


def main():
    capture_context(FOLDER, CRITERIA)


if __name__ == "__main__":
    main()
