"""118. Read-only reproduction of a paired training population."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/forward_v2"))
from train_adaptive_ev import training_inputs
from ullebets_v2.config import V2Config
from ullebets_v2.ev_model import adaptive, shot_calibration as shots
from ullebets_v2.ev_model.shot_support import sensitivity
from ullebets_v2.ev_model.training_receipts import verified_inputs
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database


def inspect(db, fit_id):
    collection = db.adaptive_ev_models
    pair = collection.find_one({"version": adaptive.VERIFIED[shots.VERSION], "_id": fit_id})
    if not pair or pair["_id"] != adaptive.model_fingerprint(pair):
        raise ValueError("Invalid pair")
    parent = collection.find_one({"_id": pair["reference"]["_id"]})
    if (not parent or parent != pair["reference"] or parent["version"] != shots.VERSION
            or parent["_id"] != adaptive.model_fingerprint(parent)
            or not pair["cutoff"] == parent["cutoff"] <= parent["fitted_at"] < pair["fitted_at"]
            or pair["artifact_sha256"] != parent["artifact_sha256"]):
        raise ValueError("Invalid pair reference")
    inputs = training_inputs(db, ROOT, version=shots.VERSION, cutoff=pair["cutoff"],
                             interval_digest=parent.get("interval_exclusion_digest"))
    accepted, receipt_report = verified_inputs(db, parent, inputs)
    scores, results, stats, digest, _ = inputs
    report = dict(cutoff=pair["cutoff"].isoformat(), receipts=receipt_report)
    for name, fit in (("parent", parent), ("paired", pair)):
        subset = scores if name == "parent" else [s for s in scores if s["match_key"] in accepted]
        groups, evidence = adaptive.training_samples(
            subset, results, stats, cutoff=fit["cutoff"], version=shots.VERSION, artifact_sha=digest)
        report[name] = sensitivity(groups, evidence, fit)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fit-id", required=True)
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    try:
        report = inspect(db, args.fit_id)
    finally:
        db.client.close()
    content = json.dumps(report, indent=2, allow_nan=False)
    folder = ROOT / "data/v2/research_118"
    folder.mkdir(exist_ok=True)
    (folder / f"{args.fit_id}.json").write_text(content, encoding="utf-8")
    print(content)


if __name__ == "__main__":
    main()
