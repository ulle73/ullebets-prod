"""103. Daily pre-match shot-on-goal comparison on pinned Kambi receipts."""
import json

from run_outcome_evidence import CAPTURE, SOURCE, audited
from run_player_signal import with_labels
from run_price_coherence import ROOT, evaluate_choices
from run_shot_offers import DIGEST, verified_prices
from ullebets_v2.ev_model.keeper_signal import extract, replay

FOLDER = ROOT / "data/v2/research_103"


def main():
    prices, receipts, _ = verified_prices()
    frame, counts = extract(prices, receipts)
    print(counts, frame.match_key.nunique())
    data, status = audited()
    labels = [r for r in data["counts"] if status[r["match_key"]] == "verified"]
    predictions = replay(with_labels(frame, labels))
    priced, settled, metrics = evaluate_choices(predictions, data, ["shotsOnGoal"])
    report = json.dumps(dict(input_digest=SOURCE, offers=DIGEST, evidence=CAPTURE,
                             coverage=counts, fixtures=frame.match_key.nunique(),
                             results=metrics), indent=2, allow_nan=False)
    FOLDER.mkdir(exist_ok=True)
    for name, rows in (("predictions", predictions), ("priced", priced), ("settled", settled)):
        rows.to_parquet(FOLDER / f"{name}.parquet", index=False)
    (FOLDER / "report.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
