"""088. Joint shot market replay from pinned, in-domain observations."""
import json

import pandas as pd
from threadpoolctl import threadpool_limits

from capture_player_prices import ROOT, SOURCE, digest
from run_ordinal import RAW_HASH
from run_player_signal import attach_history, receipt_index, with_labels
from run_price_coherence import evaluate, inputs, select, settle
from strength_data import archive_counts
from ullebets_v2.ev_model.player_signal import aligned
from ullebets_v2.ev_model.shot_accuracy import TARGETS, history, paired, project, replay
from ullebets_v2.ev_model.archive_integrity import reconcile
from ullebets_v2.ev_model.team_strength import predict_counts

FOLDER = ROOT / "data/v2/research_088"


def quotes(prices):
    if digest() != RAW_HASH:
        raise ValueError("Unexpected raw price capture")
    raw, snapshots, roles = receipt_index(prices)
    rows = []
    for price in prices:
        key = price["match_key"], price["observed"]
        if price["stat"] not in TARGETS or not roles.get(key):
            continue
        if not aligned(price, snapshots.get(price["key"]), raw[key]):
            raise ValueError("Mismatched anchor")
        rows.append(dict(price, event_id=raw[key]["event_id"], raw_payload_hash=raw[key]["payload_hash"]))
    anchors = attach_history(pd.DataFrame(rows)).drop(columns=["signal", "latest_input"])
    return paired(anchors)


def main():
    data, _ = inputs(SOURCE)
    archive, audit = reconcile(archive_counts(ROOT, all_periods=True))
    counts = pd.concat([archive, pd.DataFrame(data["counts"])], ignore_index=True)
    past = history(counts)
    prices = quotes(data["prices"])
    frames = []
    with threadpool_limits(limits=1):
        for day, batch in prices.groupby("day"):
            projected = project(batch, past[past.available < day], day)
            for stat, rows in projected.groupby("stat"):
                train = counts[(counts.stat == stat) & (counts.available < day)]
                frames.append(predict_counts(train, rows, day))
    ready = pd.concat(frames, ignore_index=True)
    predictions = replay(with_labels(ready, data["counts"]))
    settled = settle(select(predictions), pd.DataFrame(data["closes"]), data["until"])
    metrics = {stat: evaluate(predictions[predictions.stat == stat], settled[settled.stat == stat],
                              data["until"]) for stat in TARGETS}
    content = json.dumps(dict(input_digest=SOURCE, raw_digest=RAW_HASH, history=len(past), audit=audit,
                              paired_prices=len(prices), ready_prices=len(ready), results=metrics),
                         indent=2, allow_nan=False)
    FOLDER.mkdir(parents=True, exist_ok=True)
    predictions.to_parquet(FOLDER / "predictions.parquet", index=False)
    settled.to_parquet(FOLDER / "settled.parquet", index=False)
    (FOLDER / "report.json").write_text(content, encoding="utf-8")
    print(content)


if __name__ == "__main__":
    main()
