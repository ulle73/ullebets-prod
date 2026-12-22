"""111. Verify both market receipts before linking fixed-player changes."""
import json

from run_ordinal import RAW_HASH
from run_outcome_evidence import CAPTURE, SOURCE, audited
from run_player_signal import TARGETS, receipt_index, with_labels
from run_price_coherence import ROOT, evaluate_choices
from run_shot_offers import DIGEST, verified_prices
from ullebets_v2.ev_model.player_revisions import pairs, replay

FOLDER = ROOT / "data/v2/research_111"


def main():
    prices, receipts, _ = verified_prices()
    data, status = audited()
    raw, _, roles = receipt_index(data["prices"])
    if any(raw[k]["payload_hash"] != receipt["payload_hash"] for k, receipt in receipts.items()):
        raise ValueError("Unmatched price receipts")
    frame, audit = pairs(prices, raw, roles)
    print(audit, frame.groupby("stat").match_key.nunique(), flush=True)
    labels = [r for r in data["counts"] if status[r["match_key"]] == "verified"]
    predictions = replay(with_labels(frame, labels))
    priced, grades, metrics = evaluate_choices(predictions, data, TARGETS)
    report = json.dumps(dict(input_digest=SOURCE, shots=DIGEST, players=RAW_HASH, evidence=CAPTURE,
                             coverage=audit, results=metrics), indent=2, allow_nan=False)
    FOLDER.mkdir(exist_ok=True)
    for name, rows in (("predictions", predictions), ("priced", priced), ("settled", grades)):
        rows.to_parquet(FOLDER / f"{name}.parquet", index=False)
    (FOLDER / "report.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
