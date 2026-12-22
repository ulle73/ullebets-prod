"""092. Verify supplementary match statistics on the same receipts as 091."""
import gzip
from hashlib import sha256
import json

from capture_outcome_evidence import FILE as EVIDENCE, ROOT
from run_outcome_evidence import CAPTURE, audited
from ullebets_v2.config import V2Config
from ullebets_v2.ev_model.archive_integrity import _read_copy
from ullebets_v2.ev_model.pressure import EXTRA
from ullebets_v2.fixtures.replay import canonical_json_hash
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database

FOLDER = ROOT / "data/v2/research_092"
FILE = FOLDER / "pressure.json"


def extract(payload):
    rows = []
    for period in payload["statistics"]:
        for group in period["groups"]:
            for item in group["statisticsItems"]:
                if item["key"] in EXTRA:
                    rows.append([item["key"], period["period"], item["home"], item["away"],
                                 item["homeValue"], item["awayValue"]])
    shown, clean = _read_copy(rows, stats=EXTRA)
    if clean != set(EXTRA):
        return []
    return [dict(stat=k, period=p, h=h, a=a) for (k, p), (h, a) in sorted(shown.items())]


def capture(file, extractor):
    file.parent.mkdir(parents=True, exist_ok=True)
    if file.exists():
        raise FileExistsError("Use pinned capture")
    _, status = audited()
    records = json.loads(gzip.decompress(EVIDENCE.read_bytes()))["records"]
    valid = {k: records[k] for k, s in status.items() if s == "verified"}
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    rows = {}
    try:
        docs = db.raw_match_statistics.find({"match_key": {"$in": sorted(valid)}},
            {"match_key": 1, "fetched_at": 1, "payload": 1, "payload_hash": 1})
        for row in docs:
            key = row["match_key"]
            if valid[key]["fetched"] != row["fetched_at"].timestamp():
                continue
            original = valid[key]["evidence"]["raw_match_statistics"][0]["digest"]
            if (key in rows or original != row["payload_hash"]
                    or original != canonical_json_hash(row["payload"])):
                raise ValueError("Unexpected statistics receipt")
            rows[key] = extractor(row["payload"])
    finally:
        db.client.close()
    if rows.keys() != valid.keys():
        raise ValueError("Missing audited receipt")
    payload = json.dumps(dict(evidence=CAPTURE, rows=rows), sort_keys=True, allow_nan=False).encode()
    with file.open("xb") as output:
        output.write(payload)
    print("Matched", len(rows), "complete", sum(bool(v) for v in rows.values()), sha256(payload).hexdigest())


def main():
    capture(FILE, extract)


if __name__ == "__main__":
    main()
