"""095. Test historical player production as a pre-match team feature."""
import argparse
from hashlib import sha256
import json

import pandas as pd

from capture_shooters import FOLDER, OLD, RAW_HASH, ROOT, audited, digest, receipt_index, token
from run_half_pressure import read_pinned
from run_player_signal import aligned, with_labels
from run_price_coherence import evaluate, select, settle
from ullebets_v2.ev_model.player_signal import TARGETS, player_ladders, player_summary
from ullebets_v2.ev_model.price_coherence import compare_closes
from ullebets_v2.ev_model.shooters import DAY, linked_features, profile, replay, shares, validate

DIGESTS = {
    "historical": "b95e0ba6aca1e5b69b522e19761f156aae172854aca23cc40759094824737e4c",
    "recent": "7861cd061f42ad4a4094f9ac530e024866d0681e915c7c34e1e89e68ba4cad17",
    "names": "2e90dadd5f1e9157d2a71fd5cc43ec326c203c5c25e77ea7220dec588f06b837",
}


def linked(prices, labels):
    path = ROOT / "data/v2/research_089/verified_counts.parquet"
    if sha256(path.read_bytes()).hexdigest() != OLD or digest() != RAW_HASH:
        raise ValueError("Unexpected history")
    old = pd.read_parquet(path).to_dict("records")
    blobs = {k: read_pinned(FOLDER / f"{k}.json.gz", v) for k, v in DIGESTS.items()}
    history, audit = validate(blobs["historical"] + blobs["recent"], old + labels)
    raw, snapshots, roles = receipt_index(prices)
    names = {(m, t): p for m, t, p in blobs["names"]}
    if names.keys() != raw.keys() or len(names) != len(blobs["names"]):
        raise ValueError("Unmatched price receipts")
    cached = {}
    rows = []
    for p in prices:
        key = p["match_key"], p["observed"]
        stat = p["stat"]
        if stat not in TARGETS or not roles.get(key):
            continue
        if not aligned(p, snapshots.get(p["key"]), raw[key]):
            raise ValueError("Unverified anchor")
        if (key, stat) not in cached:
            offers = raw[key]["offers"]
            summary = player_summary(offers, roles[key], stat)
            groups = {}
            if summary:
                _, owners = player_ladders(offers, roles[key], stat)
                for side in ("home", "away"):
                    codes = [names[key].get(token(pid)) for pid, team in owners.items() if team == side]
                    past = profile(history, p[side], p["observed"] // DAY * DAY, p["match_key"])
                    groups[side] = shares(past, codes)
            cached[key, stat] = summary, groups
        summary, groups = cached[key, stat]
        if summary:
            extra = linked_features(p, summary, groups)
            if extra:
                rows.append(dict(p, **extra))
    return pd.DataFrame(rows), audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--coverage-only", action="store_true")
    args = parser.parse_args()
    data, status = audited()
    labels = [r for r in data["counts"] if status[r["match_key"]] == "verified"]
    frame, audit = linked(data["prices"], labels)
    print(audit, flush=True)
    if frame.empty:
        raise ValueError("No matching player coverage")
    print(frame.groupby("stat").agg({"key": "size", "match_key": "nunique", "matched": "mean"}))
    if args.coverage_only:
        return
    predictions = replay(with_labels(frame, labels))
    picks = select(predictions)
    closes = pd.DataFrame(data["closes"])
    settled = settle(picks, closes, data["until"])
    priced = compare_closes(picks, closes, data["until"])
    metrics = {}
    for stat in TARGETS:
        group = predictions[predictions.stat == stat]
        if group.empty:
            metrics[stat] = {"screen_passed": False, "reason": "Insufficient history"}
            continue
        result = evaluate(group, settled[settled.stat == stat], data["until"])
        prices = priced[priced.stat == stat]
        early = prices[prices.decision <= prices.start - 900]
        result.update(picks=len(prices), early=len(early), early_closes=int(early.clv.count()),
                      price_only_closes=int(prices.clv.count()),
                      price_only_clv=prices.clv.mean() if prices.clv.count() else None)
        metrics[stat] = result
    report = json.dumps(dict(input_digest=DIGESTS, audit=audit, results=metrics), indent=2, allow_nan=False)
    for name, rows in (("predictions", predictions), ("settled", settled), ("priced", priced)):
        rows.to_parquet(FOLDER / f"{name}.parquet", index=False)
    (FOLDER / "report.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
