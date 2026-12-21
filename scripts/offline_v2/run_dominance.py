"""Test the incremental information in Unibet three-way prices."""
import argparse
import json

import pandas as pd

from capture_player_prices import SOURCE, digest
from run_player_signal import attach_history, linked_prices, with_labels
from run_price_coherence import ROOT, evaluate, inputs, select, settle
from ullebets_v2.ev_model.market_dominance import TARGETS, discrepancy, dominance, replay

FOLDER = ROOT / "data/v2/research_084"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture-sha256", required=True)
    parser.add_argument("--coverage-only", action="store_true")
    args = parser.parse_args()
    if digest() != args.capture_sha256:
        raise ValueError("Unexpected raw capture digest")
    data, _ = inputs(SOURCE)
    linked, audit = linked_prices(data["prices"], TARGETS, dominance,
                                  lambda _, value: {"dominance": value})
    teams = discrepancy(linked)
    matched = attach_history(teams)
    print(audit)
    print(matched.groupby("stat").agg({"key": "size", "match_key": "nunique"}))
    if args.coverage_only:
        return
    predictions = replay(with_labels(matched, data["counts"]))
    settled = settle(select(predictions), pd.DataFrame(data["closes"]), data["until"])
    metrics = {stat: evaluate(predictions[predictions.stat == stat], settled[settled.stat == stat],
                              data["until"]) for stat in TARGETS}
    output = json.dumps(dict(input_digest=args.capture_sha256, audit=audit, results=metrics),
                        indent=2, allow_nan=False)
    FOLDER.mkdir(parents=True, exist_ok=True)
    predictions.to_parquet(FOLDER / "predictions.parquet", index=False)
    settled.to_parquet(FOLDER / "settled.parquet", index=False)
    (FOLDER / "report.json").write_text(output, encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
