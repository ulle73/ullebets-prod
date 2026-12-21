"""090. Compare the three target markets with and without pre-match goal paths."""
import gzip
import json

import pandas as pd

from capture_goal_context import FOLDER, digest
from capture_player_prices import ROOT, SOURCE, digest as receipt_digest
from run_ordinal import RAW_HASH
from run_player_signal import attach_history, index, receipt_index, with_labels
from run_price_coherence import STATS, evaluate, inputs, select, settle
from ullebets_v2.ev_model.goal_context import context, paths, replay
from ullebets_v2.ev_model.player_signal import aligned, receipt_teams

STRENGTH = "3500506c659f455e66e8f9a9c78d6e95a10d9e6b46899c8e59b18458990b3941"
CAPTURE = "067229b172d47deaaf8d1afa4e86bb835f8a37f13a19d6409c369265dcbb3db9"


def context_receipts(prices, folder, expected):
    if digest(folder) != expected or receipt_digest() != RAW_HASH:
        raise ValueError("Unexpected source")
    raw, snapshots, roles = receipt_index(prices)
    rows = [r for file in sorted(folder.glob("context-*.json.gz"))
            for r in json.loads(gzip.decompress(file.read_bytes()))]
    receipts = index(rows, lambda r: (r["match_key"], r["fetched_at"]))
    if receipts.keys() != raw.keys():
        raise ValueError("Receipt universe mismatch")
    checked = {}
    for key, row in receipts.items():
        fields = ["payload_hash", "event_id", "match_start_time"]
        if any(row[k] != raw[key][k] for k in fields):
            raise ValueError("Different receipt")
        if not roles[key] or receipt_teams(row) != roles[key]:
            continue
        checked[key] = row
    return checked, snapshots, roles, len(receipts)


def link(prices):
    receipts, snapshots, roles, total = context_receipts(prices, FOLDER, CAPTURE)
    markets = []
    for key, row in receipts.items():
        result = context(row["offers"], roles[key])
        if result is not None:
            markets.append(dict(match_key=key[0], observed=key[1], event_id=row["event_id"],
                                raw_payload_hash=row["payload_hash"], **result))
    states = paths(pd.DataFrame(markets))
    anchors = []
    for price in prices:
        key = price["match_key"], price["observed"]
        if key not in receipts:
            continue
        if not aligned(price, snapshots.get(price["key"]), receipts[key]):
            raise ValueError("Mismatched price")
        anchors.append(price)
    joined = pd.DataFrame(anchors).merge(states, on=["match_key", "observed"], validate="many_to_one")
    frame = attach_history(joined, path=ROOT / "data/v2/research_089/replay.parquet", digest=STRENGTH)
    return frame, dict(receipts=total, valid=len(markets), feasible=len(states),
                       anchored=len(joined), with_history=len(frame))


def main():
    data, _ = inputs(SOURCE)
    frame, audit = link(data["prices"])
    predictions = replay(with_labels(frame, data["counts"]))
    settled = settle(select(predictions), pd.DataFrame(data["closes"]), data["until"])
    metrics = {stat: evaluate(predictions[predictions.stat == stat], settled[settled.stat == stat],
                              data["until"]) for stat in STATS}
    content = json.dumps(dict(input_digest=SOURCE, raw_digest=CAPTURE, strength=STRENGTH,
                              audit=audit, results=metrics), indent=2, allow_nan=False)
    predictions.to_parquet(FOLDER / "predictions.parquet", index=False)
    settled.to_parquet(FOLDER / "settled.parquet", index=False)
    (FOLDER / "report.json").write_text(content, encoding="utf-8")
    print(content)


if __name__ == "__main__":
    main()
