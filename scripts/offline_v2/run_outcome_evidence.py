"""Audit 081 releases, keeping all forecast keys and separating unresolved outcomes."""
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
import json

import pandas as pd

from capture_outcome_evidence import FILE, FOLDER, SOURCE
from run_price_coherence import inputs
from ullebets_v2.ev_model.outcome_evidence import verify

CAPTURE = "119607daf3af397382c771f03b2c15a0d8b4af26a0d8d2e68b8be012dc697ad3"


def audited():
    content = gzip.decompress(FILE.read_bytes())
    if sha256(content).hexdigest() != CAPTURE:
        raise ValueError("Unexpected capture")
    raw = json.loads(content)
    if raw["input_digest"] != SOURCE:
        raise ValueError("Wrong result universe")
    data, _ = inputs(SOURCE)
    rows = defaultdict(list)
    for result in data["counts"]:
        rows[result["match_key"]].append(result)
    status = {k: verify(k, labels, raw["records"].get(k)) for k, labels in rows.items()}
    return data, status


def main():
    data, status = audited()
    prices = Counter(status.get(p["match_key"], "no_label") for p in data["prices"])
    counts = pd.DataFrame([c for c in data["counts"] if status[c["match_key"]] == "verified"])
    report = json.dumps(dict(input_digest=SOURCE, raw_digest=CAPTURE, matches=Counter(status.values()),
                             linked_prices=prices, verified_counts=len(counts)), indent=2)
    counts.to_parquet(FOLDER / "verified_counts.parquet", index=False)
    (FOLDER / "status.json").write_text(json.dumps(status, sort_keys=True), encoding="utf-8")
    (FOLDER / "report.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
