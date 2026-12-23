"""134. Conditional multinomial count forecasts and historical market comparison."""
from hashlib import sha256
import json

import pandas as pd
from threadpoolctl import threadpool_limits

from run_closing_transfer import (CORNERS, QUOTES, ROOT, TARGETS, archive_inputs, inputs,
                                  universes, verified_half_counts)
from run_player_signal import with_labels
from run_price_coherence import evaluate_choices
from run_scope_replay import eligible
from ullebets_v2.ev_model.distribution_blend import forecast, replay, wide
from ullebets_v2.odds.market_evidence import excluded_snapshot_keys

FOLDER = ROOT / "data/v2/research_134"
PINS = {
    "cornerKicks_1ST": "39ed016bc30c8383e7f47a7190a0cbe0bcbf943b4403a8bced0fd492bbdb3462",
    "cornerKicks_2ND": "b39d3b86308a877ac0857ebcc0f8540ea1d8c425f5ef767ba169d85d938fee7e",
    "cornerKicks_ALL": "edfc2b76e115c33a7ecc9ca74740ae7f9cccda6c29192db352a8b947d2ec07b4",
    "shotsOnGoal_ALL": "26cf08e2289118884d4f877c0880900e8345dc4d73cf0360d3d03a4826fc42a7",
    "totalShots_ALL": "59a7b6c6e093e70ac3412b5853708b7b3032b800010cd2a176f06d53720b40d3",
}


def uncertainty(name, raw):
    file = ROOT / f"data/v2/research_133/{name}.parquet"
    if sha256(file.read_bytes()).hexdigest() != PINS[name]:
        raise ValueError("Unexpected 133 choices")
    original = pd.read_parquet(file)
    keys = ["key", "match_key", "day", "line", "odds", "decision", "price"]
    paired = raw[keys + ["archive_scale"]].merge(original[keys + ["spread"]], on=keys, validate="one_to_one")
    return dict(matched=len(paired), original=len(original), calibration=paired.spread.median(),
                archive=paired.archive_scale.median(), smaller=int((paired.archive_scale < paired.spread).sum()))


def main():
    FOLDER.mkdir(exist_ok=True)
    prices, counts = archive_inputs()
    halves, _ = inputs(QUOTES, folder=CORNERS, corner_halves=True)
    recent, _ = verified_half_counts(halves["counts"])
    report = {}
    with threadpool_limits(limits=1):
        for stat, period, data, _, quotes, labels in universes(prices):
            name = f"{stat}_{period}"
            old, live = wide(counts, period), wide(recent, period)
            rows = forecast(eligible(quotes), old, live)
            batch = with_labels(rows, labels)
            predictions = replay(batch)
            clean = dict(data, closes=[c for c in data["closes"]
                                       if f"{c['match_key']}|{c['offer']}|T_MINUS_10M" not in excluded_snapshot_keys()])
            priced, settled, summary = evaluate_choices(predictions, clean, [stat], comparisons=len(TARGETS))
            graded = predictions[predictions.available < data["until"]]
            direct_loss = (graded.direct - graded.y).pow(2).groupby(graded.match_key).mean().mean()
            report[name] = dict(summary[stat], supported=len(rows), training=int(rows.training_fixtures.iloc[0]),
                                direct_loss=direct_loss, scale=uncertainty(name, rows),
                                median_share=predictions.groupby("day").share.first().median())
            for tag, frame in (("supported", batch), ("predictions", predictions),
                               ("priced", priced), ("settled", settled)):
                frame.to_parquet(FOLDER / f"{name}_{tag}.parquet", index=False)
            print(name, len(rows), len(predictions), summary[stat]["screen_passed"], flush=True)
    (FOLDER / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
