"""Read-only comparison of the latest 078/079 training digests with same-fetch receipts."""
import json
import sys

from capture_outcome_evidence import ROOT
from ullebets_v2.config import V2Config
from ullebets_v2.ev_model import adaptive, shot_calibration
from ullebets_v2.ev_model.training_receipts import verified_inputs
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.collections import ADAPTIVE_EV_MODELS
from ullebets_v2.storage.mongo import get_database

sys.path.insert(0, str(ROOT / "scripts/forward_v2"))
from train_adaptive_ev import training_inputs


def audit(db, version):
    model = db[ADAPTIVE_EV_MODELS].find_one({"version": version}, sort=[("fitted_at", -1)])
    inputs = training_inputs(db, ROOT, version=version, cutoff=model["cutoff"],
                             interval_digest=model.get("interval_exclusion_digest"))
    _, report = verified_inputs(db, model, inputs)
    return report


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
