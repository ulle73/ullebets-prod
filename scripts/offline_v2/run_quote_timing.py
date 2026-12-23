"""129. Test the additional information in relative source update times."""
import json

from run_goal_context import ROOT, context_receipts
from run_outcome_evidence import audited
from run_player_signal import with_labels
from run_price_coherence import STATS, evaluate_choices
from run_shot_offers import DIGEST, FOLDER
from ullebets_v2.ev_model.quote_timing import align, replay
from ullebets_v2.odds.market_evidence import excluded_snapshot_keys

OUT = ROOT / "data/v2/research_129"


def main():
    data, status = audited()
    receipts, snapshots, _, _ = context_receipts(data["prices"], FOLDER, DIGEST)
    quotes = align(data["prices"], receipts, snapshots)
    print(quotes.groupby("stat").agg({"key": "size", "match_key": "nunique"}))
    labels = [r for r in data["counts"] if status[r["match_key"]] == "verified"]
    rows = replay(with_labels(quotes, labels))
    closes = [c for c in data["closes"]
              if f"{c['match_key']}|{c['offer']}|T_MINUS_10M" not in excluded_snapshot_keys()]
    priced, settled, results = evaluate_choices(rows, dict(data, closes=closes), STATS)
    OUT.mkdir(exist_ok=True)
    for name, frame in (("predictions", rows), ("priced", priced), ("settled", settled)):
        frame.to_parquet(OUT / f"{name}.parquet", index=False)
    report = json.dumps(results, indent=2, allow_nan=False)
    (OUT / "report.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
