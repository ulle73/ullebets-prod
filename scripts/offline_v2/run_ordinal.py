"""085: evaluate ordered probabilities across same-capture half-lines."""
import argparse
import gzip
from hashlib import sha256
import json

import pandas as pd

from capture_ladders import FOLDER, SOURCE
from capture_player_prices import digest
from run_player_signal import receipt_index, with_labels
from run_price_coherence import STATS, archive_lines, inputs, select, settle
from ullebets_v2.ev_model.adaptive import BASE
from ullebets_v2.ev_model.ordinal import LAYER, curves, evaluate, replay
from ullebets_v2.ev_model.player_signal import aligned

RAW_HASH = "8ce4de6d251d6c0466b6528c55eeb9f11f1f62efb93f5b3be71511ad551e2760"


def link(prices, rows):
    raw, snapshots, roles = receipt_index(prices)
    anchors = []
    for p in prices:
        receipt = (p["match_key"], p["observed"])
        if not roles.get(receipt):
            continue
        if not aligned(p, snapshots.get(p["key"]), raw[receipt]):
            raise ValueError("Unverified anchor")
        anchors.append(dict(p, event_id=raw[receipt]["event_id"],
                            raw_payload_hash=raw[receipt]["payload_hash"]))
    anchor = pd.DataFrame(anchors)
    identity = LAYER + ["raw_payload_hash", "event_id"]
    # One decision time for the whole curve. V6 exists only at the exact original price.
    context = anchor.groupby(identity + ["home", "away"], as_index=False).created.max()
    prices = pd.DataFrame(rows).rename(columns={
        "stat_key": "stat", "match_start_time": "start", "snapshot_time": "observed",
        "over_odds": "odds", "under_odds": "under", "offer_key": "offer"})
    prices["scope"] = prices.scope.replace({"total": "all"})
    prices["key"] = BASE + "|" + prices.snapshot_key + "|over"
    if prices.key.duplicated().any():
        raise ValueError("Duplicate snapshots")
    prices = prices[(prices.stat != "cornerKicks") | prices.under.notna()]
    prices = prices.merge(context, on=identity, validate="many_to_one")
    exact = identity + ["key", "scope", "line", "odds", "under", "offer"]
    exact = list(dict.fromkeys(exact))
    prices = prices.merge(anchor[exact + ["v6"]], on=exact, how="left", validate="one_to_one")
    if prices.v6.count() != len(anchor) or not prices.groupby(LAYER).v6.count().gt(0).all():
        raise ValueError("Missing or mismatched main line")
    return prices.assign(decision=prices.created)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ladder-sha256", required=True)
    parser.add_argument("--coverage-only", action="store_true")
    args = parser.parse_args()
    content = gzip.decompress((FOLDER / "ladders.json.gz").read_bytes())
    if sha256(content).hexdigest() != args.ladder_sha256 or digest() != RAW_HASH:
        raise ValueError("Unexpected capture")
    batch = json.loads(content)
    if batch["source"] != SOURCE:
        raise ValueError("Wrong universe")
    data, _ = inputs(SOURCE)
    eligible = link(data["prices"], batch["rows"])
    quotes = curves(eligible)
    archive = curves(archive_lines())
    print("Linked", len(eligible), "eligible", len(quotes), "archive", len(archive), flush=True)
    print(quotes.groupby("stat").agg({"key": "size", "v6": "count", "match_key": "nunique"}))
    if args.coverage_only:
        return
    predictions = replay(archive, with_labels(quotes, data["counts"]))
    settled = settle(select(predictions), pd.DataFrame(data["closes"]), data["until"])
    metrics = {stat: evaluate(predictions[predictions.stat == stat], settled[settled.stat == stat],
                              data["until"]) for stat in STATS}
    report = json.dumps(dict(input_digest=args.ladder_sha256, results=metrics), indent=2, allow_nan=False)
    predictions.to_parquet(FOLDER / "predictions.parquet", index=False)
    settled.to_parquet(FOLDER / "settled.parquet", index=False)
    (FOLDER / "report.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
