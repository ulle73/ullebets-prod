"""Offline test 086: score-state-adjusted shot tendencies."""
import argparse
import gzip
from hashlib import sha256
import json

import pandas as pd

from capture_player_prices import SOURCE
from capture_score_states import FOLDER
from run_player_signal import attach_history, with_labels
from run_price_coherence import ROOT, evaluate, inputs, select, settle
from strength_data import archive_counts
from ullebets_v2.ev_model.score_states import TARGETS, project, replay, verified_history


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event-sha256", required=True)
    parser.add_argument("--coverage-only", action="store_true")
    args = parser.parse_args()
    content = gzip.decompress((FOLDER / "events-v2.json.gz").read_bytes())
    if sha256(content).hexdigest() != args.event_sha256:
        raise ValueError("Unexpected event capture")
    data, _ = inputs(SOURCE)
    counts = pd.concat([archive_counts(ROOT), pd.DataFrame(data["counts"])], ignore_index=True)
    history, audit = verified_history(json.loads(content), counts[counts.stat == "totalShots"])
    print("Verified", len(history), audit)
    quotes = attach_history(pd.DataFrame([p for p in data["prices"] if p["stat"] in TARGETS]))
    frame = pd.concat([project(batch, history[history.available < day], day)
                       for day, batch in quotes.groupby("day")], ignore_index=True)
    print(frame.groupby("stat").agg({"key": "size", "match_key": "nunique"}))
    if args.coverage_only:
        return
    predictions = replay(with_labels(frame, data["counts"]))
    settled = settle(select(predictions), pd.DataFrame(data["closes"]), data["until"])
    metrics = {stat: evaluate(predictions[predictions.stat == stat], settled[settled.stat == stat],
                              data["until"]) for stat in TARGETS}
    output = json.dumps(dict(input_digest=args.event_sha256, audit=audit,
                             verified=len(history), results=metrics), indent=2, allow_nan=False)
    predictions.to_parquet(FOLDER / "predictions.parquet", index=False)
    settled.to_parquet(FOLDER / "settled.parquet", index=False)
    (FOLDER / "report.json").write_text(output, encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
