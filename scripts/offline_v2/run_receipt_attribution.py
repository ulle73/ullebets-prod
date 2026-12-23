"""126. Attribute the first recorded 097 shot comparison, without outcomes."""
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np
from scipy.special import logit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/forward_v2"))
from train_adaptive_ev import training_inputs
from ullebets_v2.config import V2Config
from ullebets_v2.ev_model import adaptive, shot_calibration as shots
from ullebets_v2.ev_model.forward_scores import audit_forward_score_docs
from ullebets_v2.ev_model.receipt_attribution import attribute
from ullebets_v2.ev_model.training_receipts import classify_inputs
from ullebets_v2.formula_journal.observations import immutable_observation_fingerprint
from ullebets_v2.storage.mongo import get_database

QUERY = dict(match_key="sofascore:16363733", snapshot_label="T_MINUS_3D", stat_key="shotsOnGoal")
PAIR = adaptive.VERIFIED[shots.VERSION]


def load_fit(db, fit_id):
    fit = db.adaptive_ev_models.find_one({"_id": fit_id})
    if not fit or fit_id != adaptive.model_fingerprint(fit) or fit["status"] != "shadow_only":
        raise ValueError("Invalid frozen fit")
    return fit


def decompose(db):
    forecasts = list(db.formula_observations.find(dict(QUERY, model_id={"$in": [PAIR, shots.VERSION]})))
    scores = list(db.ev_model_scores.find(dict(QUERY, model_id=adaptive.BASE), {"_id": 0}))
    if (len(scores) != 3 or len(forecasts) != 6
            or audit_forward_score_docs(scores, model_id=adaptive.BASE)["invalid_scores"]):
        raise ValueError("Unexpected source scores")
    models = {}
    for version in (PAIR, shots.VERSION):
        fit_id, = {f["artifact_sha256"] for f in forecasts if f["model_id"] == version}
        models[version] = load_fit(db, fit_id)
        if models[version]["version"] != version:
            raise ValueError("Model version mismatch")
    pair, current = models[PAIR], models[shots.VERSION]
    parent = load_fit(db, pair["reference"]["_id"])
    if (parent != pair["reference"] or parent["training_digest"] != current["training_digest"]
            or not parent["cutoff"] <= parent["fitted_at"] < pair["fitted_at"] < current["fitted_at"]):
        raise ValueError("Different training populations or ordering")
    inputs = training_inputs(db, ROOT, version=shots.VERSION, cutoff=parent["cutoff"], reference=parent)
    membership, report = classify_inputs(db, parent, inputs)
    source, results, stats, digest, _ = inputs
    groups, evidence = adaptive.training_samples(source, results, stats, cutoff=parent["cutoff"],
                                                version=shots.VERSION, artifact_sha=digest)
    verified = {r["score_key"]: evidence[r["score_key"]] for k, rows in groups.items()
                if membership[k] == "verified" for r, _, _ in rows}
    if adaptive.training_digest(verified) != pair["training_digest"] or pair["rows"] != len(verified):
        raise ValueError("Paired membership mismatch")
    effects = attribute(groups, membership, parent, pair)
    loss = Counter()
    for r in source:
        if r["stat_key"] != "totalShots":
            continue
        if r["score_key"] in evidence:
            reason = membership[r["match_key"]]
        elif r.get("formula_domain_status") != "in_domain":
            reason = "outside_domain"
        elif r["feature_values"].get("history_role_expected_10") is None:
            reason = "missing_role_history"
        elif not adaptive.eligible(r, digest, version=shots.VERSION):
            reason = "other_ineligible"
        else:
            reason = "missing_grade"
        loss[reason] += 1
    output = {}
    for score in scores:
        source_key = score["score_key"]
        records = {r["model_id"]: r for r in forecasts if r["source_score_key"] == source_key}
        for version, model in models.items():
            r = records[version]
            if (r["observation_fingerprint_sha256"] != immutable_observation_fingerprint(r)
                    or r["domain_status"] != "in_domain" or not r["valid_for_comparison"]
                    or not model["fitted_at"] < score["odds_snapshot_time"] <= score["score_created_at"]
                    <= r["prediction_created_at"] < score["match_start_time"]
                    or any(r[k] != score[k] for k in ("snapshot_key", "direction", "scope", "line_value"))):
                raise ValueError("Invalid recorded observation")
            p, control = shots.probabilities(score, model)
            np.testing.assert_allclose([p, control, p * score["offered_odds"] - 1],
                                       [r["predicted_win_probability"], r["price_control_probability"],
                                        r["expected_roi_units"]], rtol=0, atol=1e-10)
        before, after = records[shots.VERSION], records[PAIR]
        if after["reference_fit_id"] != parent["_id"]:
            raise ValueError("Different paired reference")
        np.testing.assert_allclose(shots.probabilities(score, parent),
                                   [after["reference_probability"], after["reference_control_probability"]],
                                   rtol=0, atol=1e-10)
        x = np.asarray(shots.features(score))
        by_term = (np.asarray(pair["coefficients"]) - parent["coefficients"]) * x
        by_reason = {reason: float(x @ beta) for reason, beta in effects.items()}
        drift = logit(after["reference_probability"]) - logit(before["predicted_win_probability"])
        gap = logit(after["predicted_win_probability"]) - logit(before["predicted_win_probability"])
        np.testing.assert_allclose([drift + sum(by_reason.values()), drift + by_term.sum()], gap,
                                   rtol=0, atol=1e-8)
        output[score["scope"]] = dict(gap=gap, drift=drift, terms=by_term.tolist(), reasons=by_reason)
    if set(output) != {"total", "away", "home"}:
        raise ValueError("Missing side")
    return dict(training=report, total_shots=loss, paired=pair["_id"], latest=current["_id"], scopes=output)


if __name__ == "__main__":
    database = get_database(V2Config.from_env(ROOT))
    try:
        result = decompose(database)
    finally:
        database.client.close()
    folder = ROOT / "data/v2/research_126"
    folder.mkdir(exist_ok=True)
    content = json.dumps(result, indent=2, allow_nan=False, default=str)
    (folder / "report.json").write_text(content, encoding="utf-8")
    print(content)
