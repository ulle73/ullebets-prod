"""108. Leave the fit fixed and remove forty days of form only at inference."""
from hashlib import sha256
import json

import numpy as np
import pandas as pd
from scipy.special import logit
from threadpoolctl import threadpool_limits

from run_player_signal import with_labels
from run_style_matchup import FOLDER as ORIGINAL, sources
from ullebets_v2.ev_model.player_signal import predict
from ullebets_v2.ev_model.pressure import Profiles, STATS, design_profiles, features
from ullebets_v2.ev_model.price_coherence import interval
from ullebets_v2.ev_model.style_matchup import FIELDS, score_profiles

PIN = "1b3ed136715dc1a43edbbf2eac6c4f0553d1c72a691e5be255d74fdc6b944420"
FOLDER = ORIGINAL.parent / "research_108"


def panel():
    history, live, quotes, labels, _ = sources()
    train, current, counts = design_profiles(history, live, quotes, fields=FIELDS)
    delayed = Profiles(pd.concat([history, live], ignore_index=True), fields=FIELDS, gap_days=40)
    stressed = delayed.design(quotes[["match_key", "home", "away", "day"]].drop_duplicates())
    # One shared fit, two inference batches. Split at the original batch size per stat.
    scores, _, _ = score_profiles(train, pd.concat([current, stressed], ignore_index=True), counts)
    mask = scores.groupby("stat").cumcount() < len(current)
    original = with_labels(features(quotes, scores[mask]), labels)
    gap = features(quotes, scores[~mask])
    if not (gap.latest_input < gap.day).all() or gap.key.duplicated().any():
        raise ValueError("Invalid stressed profile timing or duplicate quote")
    return original, gap


def compare(original, gap, pinned):
    original = original.assign(intercept=1., log_price=logit(original.price))
    gap = gap.assign(intercept=1., log_price=logit(gap.price)).set_index("key", drop=False)
    cols = ["log_price", "signal", "delta"]
    with threadpool_limits(limits=1):
        for (stat, day), batch in original.groupby(["stat", "day"]):
            train = original[(original.stat == stat) & (original.day < day) & (original.available < day)]
            if train.match_key.nunique() < 50:
                continue
            supported = batch[batch.key.isin(gap.index)]
            both = pd.concat([batch, gap.loc[supported.key]], ignore_index=True)
            out = predict(train, both, cols, ["intercept", "total"]).to_numpy()
            original.loc[batch.index, "replayed"] = out[:len(batch)]
            original.loc[supported.index, "stressed"] = out[len(batch):]
    rows = original.dropna(subset=["replayed"])
    keys = ["key", "match_key", "stat", "odds", "observed", "decision", "y"]
    paired = rows.merge(pinned[keys + ["candidate"]], on=keys, how="outer",
                        validate="one_to_one", indicator=True)
    if not paired._merge.eq("both").all() or not np.allclose(
            paired.replayed, paired.candidate, atol=1e-8, rtol=0):
        raise ValueError("Did not reproduce 105")
    return paired.drop(columns="_merge")


def metrics(group):
    supported = group[group.stressed.notna()]
    shift = (supported.stressed - supported.candidate).abs()
    graded = supported.dropna(subset=["y"])
    loss = graded[["stressed", "candidate"]].sub(graded.y, axis=0).pow(2).groupby(graded.match_key).mean()
    return dict(prices=len(group), lost=len(group) - len(supported), mean_change=shift.mean(),
                p90_change=shift.quantile(.9), graded=len(graded), matches=len(loss),
                brier=loss.mean().to_dict(), paired=interval(loss.stressed - loss.candidate, .05 / len(STATS)))


def main():
    path = ORIGINAL / "predictions.parquet"
    if sha256(path.read_bytes()).hexdigest() != PIN:
        raise ValueError("Unverified 105 input")
    rows = compare(*panel(), pd.read_parquet(path))
    results = {stat: metrics(g) for stat, g in rows.groupby("stat")}
    report = json.dumps(dict(pin=PIN, max_replay_error=(rows.candidate - rows.replayed).abs().max(),
                             results=results), allow_nan=False, indent=2)
    FOLDER.mkdir(exist_ok=True)
    rows.to_parquet(FOLDER / "paired.parquet", index=False)
    (FOLDER / "report.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
