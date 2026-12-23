"""135. Test companion prices on exact three-statistic receipts."""
from hashlib import sha256
import json

import pandas as pd
from threadpoolctl import threadpool_limits

from run_closing_transfer import ROOT, archive_inputs
from run_quote_timing import (DIGEST, FOLDER, STATS, align, audited, context_receipts,
                              evaluate_choices, excluded_snapshot_keys)
from ullebets_v2.ev_model.distribution_blend import wide
from ullebets_v2.ev_model.market_dependence import RECEIPT, compare, project

OUT = ROOT / "data/v2/research_135"
PINS = {
    "cornerKicks": "0ff4dfbbbf79441ba1fdfbfc9939565620841008136b7b33a8f982551a4a4e06",
    "shotsOnGoal": "1eb203df654abc1a7bb7342d8f375d864c63b11087d57af608dedb1f3c1b5010",
    "totalShots": "4957ce39e44d4e2aaa77317ca9dcbcbdf18a5420b6778e83bc12f536b3781381",
}


def supported(stat):
    file = ROOT / f"data/v2/research_134/{stat}_ALL_supported.parquet"
    if sha256(file.read_bytes()).hexdigest() != PINS[stat]:
        raise ValueError("Unexpected 134 support")
    return pd.read_parquet(file).astype({"under": float})


def main():
    data, status = audited()
    receipts, snapshots, _, _ = context_receipts(data["prices"], FOLDER, DIGEST)
    verified = align(data["prices"], receipts, snapshots)
    fields = RECEIPT + ["key", "stat", "offer", "line", "odds", "under", "created", "price"]
    prior = pd.concat([supported(stat) for stat in STATS], ignore_index=True)
    rows = prior.merge(verified[fields], on=fields, validate="one_to_one")
    if len(rows) != len(set(prior.key) & set(verified.key)):
        raise ValueError("Unmatched price fields")
    if not rows.available.notna().equals(rows.match_key.map(status).eq("verified")):
        raise ValueError("Unexpected grade availability")
    _, counts = archive_inputs()
    history = wide(counts, "ALL")
    if len(history) != 5828:
        raise ValueError("Unexpected 089 population")
    closes = [c for c in data["closes"]
              if f"{c['match_key']}|{c['offer']}|T_MINUS_10M" not in excluded_snapshot_keys()]
    OUT.mkdir(exist_ok=True)
    report = {}
    with threadpool_limits(limits=1):
        inputs = project(rows, history)
        print(len(verified), len(rows), len(inputs), inputs.match_key.nunique(), flush=True)
        inputs.to_parquet(OUT / "inputs.parquet", index=False)
        for stat in STATS:
            predictions = compare(inputs[inputs.stat == stat])
            priced, settled, summary = evaluate_choices(predictions, dict(data, closes=closes), [stat],
                                                       comparisons=len(STATS))
            graded = predictions[predictions.available < data["until"]]
            loss = (graded.price_control - graded.y).pow(2).groupby(graded.match_key).mean().mean()
            result = summary[stat]
            result["brier"]["price_control"] = loss
            result["screen_passed"] = bool(result["screen_passed"] and result["brier"]["candidate"] < loss)
            report[stat] = result
            print(stat, result["matches"], result["screen_passed"], flush=True)
            for tag, frame in (("predictions", predictions), ("priced", priced), ("settled", settled)):
                frame.to_parquet(OUT / f"{stat}_{tag}.parquet", index=False)
    (OUT / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
