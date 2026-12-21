"""Read-only comparison of the latest 078/079 training digests with same-fetch receipts."""
from collections import defaultdict
import json
import sys

from capture_outcome_evidence import ROOT, capture
from strength_data import STATS, live_counts
from ullebets_v2.config import V2Config
from ullebets_v2.ev_model import adaptive, shot_calibration
from ullebets_v2.ev_model.outcome_evidence import verify_training_match
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.collections import ADAPTIVE_EV_MODELS
from ullebets_v2.storage.mongo import get_database

sys.path.insert(0, str(ROOT / "scripts/forward_v2"))
from train_adaptive_ev import training_inputs


def audit(db, version):
    model = db[ADAPTIVE_EV_MODELS].find_one({"version": version}, sort=[("fitted_at", -1)])
    cutoff = model["cutoff"]
    scores, results, stats, digest, checks = training_inputs(db, ROOT, version=version, cutoff=cutoff)
    groups, evidence = adaptive.training_samples(scores, results, stats, version=version,
                                                  cutoff=cutoff, artifact_sha=digest)
    if (digest != model["artifact_sha256"] or len(groups) != model["matches"]
            or len(evidence) != model["rows"] or adaptive.training_digest(evidence) != model["training_digest"]):
        raise ValueError("Current inputs cannot reproduce frozen training digest")
    labels = defaultdict(list)
    keys = sorted(groups)
    for i in range(0, len(keys), 50):
        batch = set(keys[i:i + 50])
        full = db.match_stats_canonical.find({"match_key": {"$in": sorted(batch)}, "period": "ALL",
                                              "stat_key": {"$in": list(STATS)}})
        for row in live_counts([r for r in results if r["match_key"] in batch], full):
            labels[row["match_key"]].append(row)
    receipts = capture(db, [{"match_key": key} for key in keys], cutoff=cutoff)
    report = defaultdict(lambda: dict(matches=0, rows=0))
    for key, samples in groups.items():
        status = verify_training_match(key, labels[key], receipts.get(key), samples, evidence)
        report[status]["matches"] += 1
        report[status]["rows"] += len(samples)
    return dict(version=version, cutoff=cutoff.isoformat(), digest=model["training_digest"],
                scores=checks["scores"], matches=len(groups), rows=len(evidence), receipts=report)


def main():
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    try:
        for version in (shot_calibration.VERSION, adaptive.VERSION):
            print(json.dumps(audit(db, version), indent=2), flush=True)
    finally:
        db.client.close()


if __name__ == "__main__":
    main()
