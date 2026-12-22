"""123. Compare first vs all released V2 receipts in daily calibration."""
import numpy as np
from threadpoolctl import threadpool_limits

from run_memory_challenge import pinned_predictions
from run_team_errors import ROOT, run
from ullebets_v2.ev_model.price_coherence import DAY, select
from ullebets_v2.ev_model.team_memory import calibrate, features, first_balanced


def replay(history, quotes, *, old, live):
    batch = pinned_predictions(f"{history.stat.iloc[0]}_{history.period.iloc[0]}")
    if (set(batch.key) != set(quotes.loc[quotes.created < quotes.start - 900, "key"])
            or set(old.match_key) & set(batch.match_key)
            or old.available.max() >= batch.day.min()):
        raise ValueError("Different receipt universe")
    seed = first_balanced(history).reset_index(drop=True)
    with threadpool_limits(limits=1):
        prior = features(seed.assign(day=seed.observed // DAY * DAY, key=seed.match_key),
                         old.assign(available=old.start + 10800))
        baseline = calibrate(batch, prior=prior)
        result = calibrate(batch, prior=prior, opening_only=True)
    for col in ("candidate", "control", "train_end", "train_matches"):
        np.testing.assert_allclose(baseline[col], batch[col], rtol=0, atol=1e-8)
    for col in ("train_end", "train_matches"):
        np.testing.assert_array_equal(result[col], batch[col])
    return result.assign(control=batch.candidate)


def describe(source, history, rows):
    baseline = select(rows.assign(candidate=rows.control))
    current = select(rows)
    shared = current.merge(baseline[["key", "side"]], on=["key", "side"], validate="one_to_one")
    graded = rows[rows.y.notna()]
    return dict(control_choices=len(baseline), same_choice=len(shared),
                graded_inputs=len(graded), first_inputs=len(first_balanced(graded)),
                mean_absolute_change=(rows.candidate - rows.control).abs().mean())


if __name__ == "__main__":
    run(replay, ROOT / "data/v2/research_123", describe=describe, with_counts=True)
