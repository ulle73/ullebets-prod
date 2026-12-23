"""133. Count original first choices robust to parameter uncertainty."""
from hashlib import sha256
import json

import pandas as pd
from threadpoolctl import threadpool_limits

from run_closing_transfer import ROOT, archive_inputs, universes
from ullebets_v2.ev_model.common_opponents import BASE, DAY, EXTRA, FIELDS, features, first_balanced
from ullebets_v2.ev_model.conditional_dispersion import INDICATORS
from ullebets_v2.ev_model.price_coherence import compare_closes, select
from ullebets_v2.ev_model.price_uncertainty import sensitivity, stress
from ullebets_v2.odds.market_evidence import excluded_snapshot_keys

PINS = {
    "cornerKicks_1ST": "17ce59f6157dae290a3d428cb05309306c547422271cc401516888f720e832ee",
    "cornerKicks_2ND": "38477ccc9b7e10131fd5312a70a29265a4f3573f20559c686c7a2ca1c7e6426a",
    "cornerKicks_ALL": "7c0b5079a851b79381e5aa0000a26cc15001eb23372a7ad8001a12dd6ced720b",
    "shotsOnGoal_ALL": "cd0a47f8189fa1d015cc792995330f92322cbf2587241b4517b1e3f919da11f4",
    "totalShots_ALL": "da7ca5294d424280a0409e5443a23dc1fb35c313f67dc0808ade138ca9981c17",
}
FOLDER = ROOT / "data/v2/research_133"


def measure(name, history, old, source):
    file = ROOT / f"data/v2/research_132/{name}_v2.parquet"
    if sha256(file.read_bytes()).hexdigest() != PINS[name]:
        raise ValueError("Unexpected 132 forecast")
    rows = pd.read_parquet(file)
    seed = first_balanced(history).reset_index(drop=True)
    seed = seed.assign(day=seed.observed // DAY * DAY, decision=seed.observed,
                       key=seed.match_key + "|" + seed.stat + "|" + seed.scope)
    earlier = features(seed[FIELDS], old.assign(available=old.start + 10800))
    pool = pd.concat([earlier, rows], ignore_index=True)
    scored = pd.concat([sensitivity(pool[pool.available < day], batch, BASE + EXTRA, INDICATORS)
                        for day, batch in rows.groupby("day")], ignore_index=True)
    first = select(scored)
    pd.testing.assert_frame_equal(first[["key", "side"]].reset_index(drop=True),
                                  select(rows)[["key", "side"]].reset_index(drop=True))
    closes = pd.DataFrame([c for c in source["closes"]
                           if f"{c['match_key']}|{c['offer']}|T_MINUS_10M" not in excluded_snapshot_keys()])
    choices = stress(compare_closes(first, closes, source["until"]))
    choices.to_parquet(FOLDER / f"{name}.parquet", index=False)

    def counts(group):
        graded = group[group.available < source["until"]]
        return dict(actions=len(group), graded=len(graded), official=int(group.clv.count()),
                    joint=int(graded.clv.count()))

    return dict(original=counts(choices), positive=counts(choices[choices.stressed_ev > 0]),
                median_spread=choices.spread.median(), max_error=scored.error.max())


def main():
    FOLDER.mkdir(exist_ok=True)
    prices, counts = archive_inputs()
    report = {}
    with threadpool_limits(limits=1):
        for stat, period, data, history, _, _ in universes(prices):
            name = f"{stat}_{period}"
            old = counts[(counts.stat == stat) & (counts.period == period)]
            report[name] = measure(name, history, old, data)
            print(name, report[name], flush=True)
    (FOLDER / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
