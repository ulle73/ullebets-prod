"""098. Paired daily replay for the attacking versus conceded xG distribution."""
import argparse
from hashlib import sha256

import pandas as pd

from run_outcome_evidence import SOURCE, audited
from run_player_signal import with_labels
from run_pressure import ROOT, OLD, write_report
from run_shooters import DIGESTS, FOLDER as MAPS, read_pinned, validate
from ullebets_v2.ev_model.quality_mix import features, replay

FOLDER = ROOT / "data/v2/research_098"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--coverage-only", action="store_true")
    args = parser.parse_args()
    data, status = audited()
    path = ROOT / "data/v2/research_089/verified_counts.parquet"
    if sha256(path.read_bytes()).hexdigest() != OLD:
        raise ValueError("Unexpected history")
    labels = [r for r in data["counts"] if status[r["match_key"]] == "verified"]
    counts = pd.read_parquet(path).to_dict("records") + labels
    maps = {k: DIGESTS[k] for k in ("historical", "recent")}
    raw = [r for name, digest in maps.items()
           for r in read_pinned(MAPS / f"{name}.json.gz", digest)]
    history, audit = validate(raw, counts)
    frame = features(data["prices"], history, counts)
    print(audit, flush=True)
    print(frame.groupby("stat").agg({"key": "size", "match_key": "nunique", "offer": "nunique"}))
    if args.coverage_only:
        return
    predictions = replay(with_labels(frame, labels))
    FOLDER.mkdir(parents=True, exist_ok=True)
    predictions.to_parquet(FOLDER / "predictions.parquet", index=False)
    write_report(predictions, data, audit, folder=FOLDER, input_digest=dict(prices=SOURCE, **maps))


if __name__ == "__main__":
    main()
