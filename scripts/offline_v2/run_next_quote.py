"""087. Offline next-quote forecasts from the frozen 085 price universe."""
from hashlib import sha256
import json

import pandas as pd

from capture_player_prices import ROOT, SOURCE
from run_player_signal import with_labels
from run_price_coherence import STATS, archive_lines, inputs, select, settle
from ullebets_v2.ev_model.next_quote import LINE, calibrate, forecast, report
from ullebets_v2.ev_model.ordinal import curves

QUOTES = ROOT / "data/v2/research_085/predictions.parquet"
DIGEST = "8abcaa0a27515259cd36372468c2680438c7fd2d19a166ae5f3fbfa9c4a56e8a"
FOLDER = ROOT / "data/v2/research_087"


def main():
    if sha256(QUOTES.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Unexpected 085 input")
    # No fitted candidates, controls, labels or outcome timestamps from 085.
    columns = LINE + ["observed", "decision", "key", "home", "away", "raw_payload_hash",
                      "odds", "under", "v6"]
    prices = pd.read_parquet(QUOTES, columns=columns)
    forecasts = forecast(prices)
    data, _ = inputs(SOURCE)
    labelled = with_labels(curves(prices), data["counts"])
    predictions = calibrate(curves(archive_lines()), labelled, forecasts)
    settled = settle(select(predictions), pd.DataFrame(data["closes"]), data["until"])
    metrics = {stat: report(predictions[predictions.stat == stat], settled[settled.stat == stat],
                            data["until"]) for stat in STATS}
    content = json.dumps(dict(input_digest=DIGEST, labels_digest=SOURCE, results=metrics),
                         indent=2, allow_nan=False)
    FOLDER.mkdir(parents=True, exist_ok=True)
    predictions.to_parquet(FOLDER / "predictions.parquet", index=False)
    settled.to_parquet(FOLDER / "settled.parquet", index=False)
    (FOLDER / "report.json").write_text(content, encoding="utf-8")
    print(content)


if __name__ == "__main__":
    main()
