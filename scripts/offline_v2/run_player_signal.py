"""Offline test 083. Reuse an audited V6 universe, not old fitted predictions."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json

import pandas as pd

from capture_player_prices import FOLDER, SOURCE, digest
from run_price_coherence import ROOT, evaluate, inputs, select, settle
from ullebets_v2.ev_model.player_signal import TARGETS, aligned, features, player_summary, receipt_teams, replay

STRENGTH_HASH = "6b1ca21471f0ce2d462fe1a4598aee164ee8c14e3659be2cdb68046ac28efab9"


def index(rows, key):
    lookup = {key(r): r for r in rows}
    if len(lookup) != len(rows):
        raise ValueError("Duplicate receipt or score reference")
    return lookup


def extract(prices):
    return linked_prices(prices, TARGETS, player_summary, features)


def receipt_index(prices):
    batches = [json.loads(gzip.decompress(p.read_bytes())) for p in sorted(FOLDER.glob("capture-*.json.gz"))]
    if (any(batch["source"] != SOURCE for batch in batches)
            or [m for b in batches for m in b["matches"]] != sorted({p["match_key"] for p in prices})):
        raise ValueError("Missing or unrelated capture")
    raw = index([r for b in batches for r in b["raw"]], lambda r: (r["match_key"], r["fetched_at"]))
    snapshots = index([s for b in batches for s in b["snapshots"]], lambda s: s["key"])
    roles = {k: receipt_teams(r) for k, r in raw.items()}
    return raw, snapshots, roles


def linked_prices(prices, targets, summarize, transform):
    raw, snapshots, roles = receipt_index(prices)
    counters = {s: Counter() for s in targets}
    summaries = {}
    records = []
    for price in prices:
        stat = price["stat"]
        if stat not in targets:
            continue
        receipt = (price["match_key"], price["observed"])
        count = counters[stat]
        count["input"] += 1
        if not roles.get(receipt):
            count["receipt"] += 1
            continue
        if not aligned(price, snapshots.get(price["key"]), raw[receipt]):
            count["alignment"] += 1
            continue
        if (receipt, stat) not in summaries:
            summaries[receipt, stat] = summarize(raw[receipt]["offers"], roles[receipt], stat)
        summary = summaries[receipt, stat]
        if summary is None:
            count["missing_market"] += 1
            continue
        count["linked"] += 1
        records.append({**price, **transform(price, summary)})
    return pd.DataFrame(records), counters


def attach_history(linked, *, path=ROOT / "data/v2/research_080/replay.parquet", digest=STRENGTH_HASH):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Need the audited archive features")
    join = ["key", "match_key", "stat", "home", "away", "scope", "line", "odds", "observed", "start"]
    earlier = pd.read_parquet(path, columns=join + ["signal", "latest_input", "day"])
    return linked.merge(earlier, on=join, validate="one_to_one")


def with_labels(frame, counts):
    frame = frame.merge(pd.DataFrame(counts), how="left", validate="many_to_one",
                        on=["match_key", "stat", "home", "away", "start"])
    actual = frame.h.where(frame.scope != "away", 0) + frame.a.where(frame.scope != "home", 0)
    frame["y"] = (actual > frame.line).astype(float).where(actual.notna())
    return frame


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture-sha256", required=True)
    parser.add_argument("--coverage-only", action="store_true")
    args = parser.parse_args()
    if digest() != args.capture_sha256:
        raise ValueError("Wrong player price input")
    data, _ = inputs(SOURCE)
    linked, counters = extract(data["prices"])
    frame = attach_history(linked)
    print(counters)
    print(frame.groupby("stat").agg({"key": "size", "match_key": "nunique"}))
    if args.coverage_only:
        return
    predictions = replay(with_labels(frame, data["counts"]))
    settled = settle(select(predictions), pd.DataFrame(data["closes"]), data["until"])
    metrics = {stat: evaluate(predictions[predictions.stat == stat], settled[settled.stat == stat],
                              data["until"]) for stat in TARGETS}
    report = json.dumps(dict(input_digest=args.capture_sha256, audit=counters, results=metrics),
                        indent=2, allow_nan=False)
    predictions.to_parquet(FOLDER / "predictions.parquet", index=False)
    settled.to_parquet(FOLDER / "settled.parquet", index=False)
    (FOLDER / "report.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
