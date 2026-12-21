"""089. Reconcile archived shot and corner counts, measure sensitivity of 080."""
import argparse
import gzip
from hashlib import sha256
import json

import pandas as pd

from capture_archive_counts import FILE, FOLDER, ROOT
from run_team_strength import inputs
from strength_data import archive_counts
from ullebets_v2.ev_model.archive_integrity import from_sources
from ullebets_v2.ev_model.team_strength import evaluate, replay

SOURCE = "6f596e307455f099ad1c51914f7cb064ee2a0f1e010a6eebb030249f8769888a"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture-sha256", required=True)
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()
    payload = gzip.decompress(FILE.read_bytes())
    if sha256(payload).hexdigest() != args.capture_sha256:
        raise ValueError("Unexpected count capture")
    raw = archive_counts(ROOT, all_periods=True)
    old, log = from_sources(raw, json.loads(payload))
    kept = log[log.status == "verified"]
    audit = dict(status=log.status.value_counts().to_dict(), mongo_only=int(kept.mongo_only.sum()),
                 restored=int((~kept.previously_valid).sum()),
                 newly_excluded=int(log.previously_valid.sum() - kept.previously_valid.sum()),
                 changed_in_previously_valid=int((kept.previously_valid & kept.changed).sum()),
                 numeric_mismatch_verified=int(kept.numeric_mismatch.sum()))
    print(audit, flush=True)
    log.to_parquet(FOLDER / "provenance.parquet", index=False)
    old.to_parquet(FOLDER / "verified_counts.parquet", index=False)
    if args.audit_only:
        return
    original = raw[raw.period == "ALL"].drop(columns="period")
    if original.sort_values(["match_key", "stat"]).reset_index(drop=True).equals(
            old.sort_values(["match_key", "stat"]).reset_index(drop=True).astype(original.dtypes)):
        raise ValueError("No changed input to justify a refit")
    data, _ = inputs(SOURCE)
    counts = pd.concat([old, pd.DataFrame(data["counts"])], ignore_index=True)
    frame = replay(counts, pd.DataFrame(data["prices"]))
    overall = evaluate(frame, data["until"])
    metrics = {stat: evaluate(batch, data["until"]) for stat, batch in frame.groupby("stat")}
    report = json.dumps(dict(input_digest=SOURCE, raw_digest=args.capture_sha256,
                             audit=audit, overall=overall, by_stat=metrics), indent=2, allow_nan=False)
    frame.to_parquet(FOLDER / "replay.parquet", index=False)
    (FOLDER / "report.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
