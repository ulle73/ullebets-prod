"""Fit and freeze a shadow calibration from settled V6 observations only."""
from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
import sys

import joblib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from ullebets_v2.config import V2Config
from ullebets_v2.ev_model import shot_calibration as shots
from ullebets_v2.ev_model.adaptive import BASE, VERSION, fit_with_support, model_fingerprint
from ullebets_v2.ev_model.domain import extract_categorical_training_domain
from ullebets_v2.ev_model.forward_scores import audit_forward_score_docs
from ullebets_v2.formula_journal.materialize import annotate_score_domain
from ullebets_v2.odds.interval_evidence import DIGEST, is_interval_snapshot
from ullebets_v2.odds.market_evidence import SCOPE_DIGEST, scope_keys
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.collections import ADAPTIVE_EV_MODELS
from ullebets_v2.storage.mongo import get_database


def training_inputs(db, root: Path, *, cutoff: datetime, version: str, reference=None):
    # A previous fit must still be reproducible with its original population.
    interval_digest = DIGEST if reference is None else reference.get("interval_exclusion_digest")
    scope_digest = SCOPE_DIGEST if reference is None else reference.get("scope_exclusion_digest")
    if scope_digest not in (SCOPE_DIGEST, None):
        raise ValueError("Unknown scope exclusion set")
    if interval_digest not in (DIGEST, None):
        raise ValueError("Unknown interval exclusion set")
    folder = root / "models" / "ev" / BASE
    manifest = json.loads((folder / "model_manifest.json").read_text(encoding="utf-8"))
    path = folder / manifest["artifact"]
    digest = sha256(path.read_bytes()).hexdigest()
    if digest != manifest["artifact_sha256"] or manifest["model_id"] != BASE:
        raise RuntimeError("Frozen V6 artifact mismatch")
    domain = extract_categorical_training_domain(joblib.load(path))
    if not domain:
        raise RuntimeError("Missing V6 training domain")
    stat_filter = {"$in": list(shots.STATS)} if version == shots.VERSION else "cornerKicks"
    scores = list(db.ev_model_scores.find({
        "model_id": BASE, "artifact_sha256": digest, "stat_key": stat_filter,
        "score_created_at": {"$gte": cutoff - timedelta(days=98), "$lt": cutoff},
        "match_start_time": {"$gte": cutoff - timedelta(days=90), "$lte": cutoff - timedelta(hours=3)},
    }, projection={"_id": 0}))
    audit = audit_forward_score_docs(scores, model_id=BASE)
    if audit["invalid_scores"]:
        raise RuntimeError(f"V6 training data failed integrity audit: {audit}")
    if interval_digest:
        retained = [row for row in scores if not is_interval_snapshot(row)]
        audit["interval_exclusions"] = len(scores) - len(retained)
        scores = retained
    if scope_digest:
        retained = [row for row in scores if row["snapshot_key"] not in scope_keys()]
        audit["scope_exclusions"] = len(scores) - len(retained)
        scores = retained
    keys = sorted({row["match_key"] for row in scores})
    results, stats = [], []
    for offset in range(0, len(keys), 50):
        query = {"match_key": {"$in": keys[offset:offset + 50]}}
        results.extend(db.match_results_canonical.find(query, projection={"_id": 0}))
        stats.extend(db.match_stats_canonical.find({**query, "stat_key": stat_filter}, projection={"_id": 0}))
    return [annotate_score_domain(row, domain) for row in scores], results, stats, digest, audit


def train(db, root: Path, *, dry_run: bool, version: str = VERSION) -> dict:
    cutoff = datetime.now(UTC).replace(microsecond=0)
    scores, results, stats, digest, audit = training_inputs(db, root, cutoff=cutoff, version=version)
    model, support = fit_with_support(scores, results, stats, cutoff=cutoff,
                                      artifact_sha=digest, version=version)
    if model["status"] == "shadow_only":
        model["interval_exclusion_digest"] = DIGEST
        model["scope_exclusion_digest"] = SCOPE_DIGEST
        model["fitted_at"] = datetime.now(UTC)
        model["fitted_at"] = model["fitted_at"].replace(microsecond=model["fitted_at"].microsecond // 1000 * 1000)
        model["_id"] = model_fingerprint(model)
        if not dry_run:
            if db.name != "ullebets_v2":
                raise ValueError("Unexpected write database")
            db[ADAPTIVE_EV_MODELS].create_index(
                [("version", 1), ("fitted_at", -1)], name="adaptive_version_time",
            )
            db[ADAPTIVE_EV_MODELS].insert_one(dict(model))
    return {"model": model, "training_support": support, "score_audit": audit, "dry_run": dry_run}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--shots", action="store_true", help="Fit prospective one-sided experiment 079")
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    try:
        version = shots.VERSION if args.shots else VERSION
        print(json.dumps(train(db, ROOT, dry_run=args.dry_run, version=version), indent=2, default=str))
    finally:
        db.client.close()


if __name__ == "__main__":
    main()
