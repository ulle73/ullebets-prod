"""Replay 082 from a V2 capture and the pinned multi-season archive."""
import argparse
import json

import pandas as pd

from run_price_coherence import CUTOFF, ROOT, evaluate, inputs, select, settle
from strength_data import archive_counts
from ullebets_v2.ev_model.half_corners import complete_counts, replay

FOLDER = ROOT / "data/v2/research_082"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse-sha256")
    args = parser.parse_args()
    data, digest = inputs(args.reuse_sha256, folder=FOLDER, corner_halves=True)
    print("Capture", digest, flush=True)
    counts = archive_counts(ROOT, include_halves=True)
    old = counts[counts.stat == "cornerKicks"]
    live = pd.DataFrame(data["counts"])
    history = complete_counts(old)
    recent = complete_counts(live)
    frame = replay(pd.DataFrame(data["prices"]), pd.concat([history, recent], ignore_index=True))
    settled = settle(select(frame), pd.DataFrame(data["closes"]), data["until"])
    result = evaluate(frame, settled, data["until"])
    report = dict(cutoff=CUTOFF.isoformat(), digest=digest, audit=data["audit"],
                  excluded=data["excluded"], eligible=len(data["prices"]),
                  archive=len(history), archive_excluded=old.match_key.nunique() - len(history),
                  live=len(recent), live_excluded=live.match_key.nunique() - len(recent), **result)
    output = json.dumps(report, indent=2, allow_nan=False)
    frame.to_parquet(FOLDER / "predictions.parquet", index=False)
    settled.to_parquet(FOLDER / "settled.parquet", index=False)
    (FOLDER / "report.json").write_text(output, encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
