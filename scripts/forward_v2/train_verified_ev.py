"""097. Freeze paired shadow models only when the parent training population changes."""
import argparse
from datetime import datetime, UTC
import json

from train_adaptive_ev import ROOT, training_inputs
from ullebets_v2.config import V2Config
from ullebets_v2.ev_model import adaptive
from ullebets_v2.ev_model.training_receipts import verified_inputs
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.collections import ADAPTIVE_EV_MODELS
from ullebets_v2.storage.mongo import get_database


def fit_pair(reference, inputs, accepted):
    scores, results, stats, digest, _ = inputs
    version = reference["version"]
    model, support = adaptive.fit_with_support(
        [r for r in scores if r["match_key"] in accepted], results, stats,
        cutoff=reference["cutoff"], version=version, artifact_sha=digest,
    )
    if model["matches"] != len(accepted):
        raise ValueError("Verified training membership changed")
    return dict(model, version=adaptive.VERIFIED[version], reference=reference, support=support)


def train(db, version, *, dry_run):
    models = db[ADAPTIVE_EV_MODELS]
    reference = models.find_one({"version": version}, sort=[("fitted_at", -1)])
    if not reference:
        return dict(version=version, status="no_reference")
    if reference["_id"] != adaptive.model_fingerprint(reference) or reference["status"] != "shadow_only":
        raise ValueError("Invalid parent fit")
    previous = models.find_one({"version": adaptive.VERIFIED[version]}, sort=[("fitted_at", -1)])
    if previous and previous["_id"] != adaptive.model_fingerprint(previous):
        raise ValueError("Invalid previous receipt fit")
    if previous and previous["reference"]["training_digest"] == reference["training_digest"]:
        return dict(version=previous["version"], status="unchanged", fit=previous["_id"])
    inputs = training_inputs(db, ROOT, version=version, cutoff=reference["cutoff"],
                             interval_digest=reference.get("interval_exclusion_digest"))
    accepted, report = verified_inputs(db, reference, inputs)
    model = fit_pair(reference, inputs, accepted)
    stamp = datetime.now(UTC)
    model["fitted_at"] = stamp.replace(microsecond=stamp.microsecond // 1000 * 1000)
    if not reference["cutoff"] <= reference["fitted_at"] < model["fitted_at"]:
        raise ValueError("Invalid reference timing")
    model["_id"] = adaptive.model_fingerprint(model)
    if not dry_run:
        if db.name != "ullebets_v2":
            raise ValueError("Unexpected write database")
        models.insert_one(dict(model))
    return dict(model=model, audit=report, dry_run=dry_run)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    try:
        for version in adaptive.VERIFIED:
            print(json.dumps(train(db, version, dry_run=args.dry_run), indent=2, default=str), flush=True)
    finally:
        db.client.close()


if __name__ == "__main__":
    main()
