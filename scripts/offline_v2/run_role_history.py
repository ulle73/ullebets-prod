"""096. Replay role histories separately from immutable 079 training."""
import argparse
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import json

import pandas as pd

from run_outcome_evidence import SOURCE, audited
from run_player_signal import with_labels
from run_pressure import ROOT, OLD, write_report
from ullebets_v2.config import V2Config
from ullebets_v2.ev_model.adaptive import BASE
from ullebets_v2.ev_model.forward_scores import audit_forward_score_docs
from ullebets_v2.ev_model.role_history import features, replay
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database

FOLDER = ROOT / "data/v2/research_096"
MISSING = "694f3a5ae74e8115acd60f794ca8dce16c24fed7fdd7a4741c54a62d3474230f"


def missing_keys(prices):
    """Use only the original audited in-domain price universe, including pending fixtures."""
    path = FOLDER / "missing_all.json"
    cut = datetime(2026, 12, 21, 21, 12, 49, tzinfo=UTC)
    keys = {p["key"] for p in prices if p["stat"] == "totalShots"
            and p["start"] >= (cut - timedelta(days=90)).timestamp()}
    if not path.exists():
        config = V2Config.from_env(ROOT)
        ensure_v2_database(config)
        db = get_database(config)
        try:
            rows = [r for r in db.ev_model_scores.find({
                "model_id": BASE, "stat_key": "totalShots",
                "match_start_time": {"$gte": cut - timedelta(days=90)},
                "score_created_at": {"$gte": cut - timedelta(days=98), "$lt": cut},
            }, {"_id": 0}) if r["score_key"] in keys]
        finally:
            db.client.close()
        if audit_forward_score_docs(rows, model_id=BASE)["invalid_scores"]:
            raise ValueError("Invalid source scores")
        payload = json.dumps(sorted(r["score_key"] for r in rows
                                    if r["feature_values"].get("history_role_expected_10") is None)).encode()
        if sha256(payload).hexdigest() != MISSING:
            raise ValueError("Changed source scores")
        with path.open("xb") as out:
            out.write(payload)
    payload = path.read_bytes()
    if sha256(payload).hexdigest() != MISSING or not set(json.loads(payload)) <= keys:
        raise ValueError("Unverified coverage sample")
    return set(json.loads(payload))


def coverage(frame):
    return dict(rows=len(frame), matches=frame.match_key.nunique(), offers=frame.offer.nunique())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--coverage-only", action="store_true")
    args = parser.parse_args()
    FOLDER.mkdir(exist_ok=True, parents=True)
    data, status = audited()
    path = ROOT / "data/v2/research_089/verified_counts.parquet"
    if sha256(path.read_bytes()).hexdigest() != OLD:
        raise ValueError("Unexpected history")
    labels = [r for r in data["counts"] if status[r["match_key"]] == "verified"]
    counts = pd.concat([pd.read_parquet(path), pd.DataFrame(labels)], ignore_index=True)
    missing = missing_keys(data["prices"])
    frame = features(data["prices"], counts)
    audit = {stat: coverage(group) for stat, group in frame.groupby("stat")}
    audit["missing"] = coverage(pd.DataFrame([p for p in data["prices"] if p["key"] in missing]))
    audit["rebuilt"] = coverage(frame[frame.key.isin(missing)])
    print(audit, flush=True)
    if args.coverage_only:
        return
    predictions = replay(with_labels(frame, labels))
    predictions.to_parquet(FOLDER / "predictions.parquet", index=False)
    write_report(predictions, data, audit, folder=FOLDER, input_digest=dict(prices=SOURCE, missing=MISSING))


if __name__ == "__main__":
    main()
