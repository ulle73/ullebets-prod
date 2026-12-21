"""094. Test team corner quotes against a distribution inferred without them."""
from hashlib import sha256
import json

import pandas as pd
from threadpoolctl import threadpool_limits

from capture_corner_distribution import FOLDER, ROOT
from run_goal_context import context_receipts
from run_outcome_evidence import audited
from run_player_signal import aligned, with_labels
from run_price_coherence import evaluate, select, settle
from run_pressure import OLD
from ullebets_v2.ev_model.corner_distribution import DAY, log_prior, margins, project, replay
from ullebets_v2.ev_model.price_coherence import compare_closes

CAPTURE = "be1a3f1e68bb929cc9484255e522eb5ef4ed46a4c8e49fad88523b2531a798d1"


def link(prices):
    receipts, snapshots, roles, total = context_receipts(prices, FOLDER, CAPTURE)
    path = ROOT / "data/v2/research_089/verified_counts.parquet"
    if sha256(path.read_bytes()).hexdigest() != OLD:
        raise ValueError("Unexpected archive")
    history = pd.read_parquet(path)
    if set(history.match_key) & {r["match_key"] for r in prices}:
        raise ValueError("Overlapping historical fixture")
    day = min(p["observed"] for p in prices) // DAY * DAY
    prior = log_prior(history[history.stat == "cornerKicks"], day)
    released = history.available.max()
    projected = {}
    rows = []
    with threadpool_limits(limits=1):
        for price in prices:
            key = price["match_key"], price["observed"]
            if key not in receipts or price["stat"] != "cornerKicks" or price["scope"] == "all":
                continue
            raw = receipts[key]
            if not aligned(price, snapshots.get(price["key"]), raw):
                raise ValueError("Mismatched anchor")
            if key not in projected:
                market = margins(raw["offers"], roles[key])
                projected[key] = project(prior, market) if market else None
            if projected[key] is None:
                continue
            simple, joint = projected[key]
            scope, k = price["scope"], int(price["line"]) + 1
            rows.append(dict(price, event_id=raw["event_id"], raw_payload_hash=raw["payload_hash"],
                             simple=simple[scope][k], joint=joint[scope][k], latest_input=released))
    return pd.DataFrame(rows), dict(receipts=total, validated=len(receipts), team_receipts=len(projected),
                                   reconstructed=sum(v is not None for v in projected.values()), linked=len(rows))


def main():
    data, status = audited()
    frame, audit = link(data["prices"])
    print(audit, flush=True)
    labels = [r for r in data["counts"] if status[r["match_key"]] == "verified"]
    predictions = replay(with_labels(frame, labels))
    picks = select(predictions)
    closes = pd.DataFrame(data["closes"])
    settled = settle(picks, closes, data["until"])
    priced = compare_closes(picks, closes, data["until"])
    early = priced[priced.decision <= priced.start - 900]
    result = evaluate(predictions, settled, data["until"])
    result.update(picks=len(picks), early=len(early), early_closes=int(early.clv.count()),
                  price_only_closes=int(priced.clv.count()),
                  price_only_clv=priced.clv.mean() if priced.clv.count() else None)
    report = json.dumps(dict(input_digest=CAPTURE, prior=OLD, audit=audit, results=result),
                        indent=2, allow_nan=False)
    for name, rows in (("predictions", predictions), ("settled", settled), ("priced", priced)):
        rows.to_parquet(FOLDER / f"{name}.parquet", index=False)
    (FOLDER / "report.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
