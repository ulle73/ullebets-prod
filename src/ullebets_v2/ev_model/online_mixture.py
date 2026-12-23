"""127. Online mixture of three pre-match probabilities on a daily clock."""
import numpy as np
import pandas as pd
from scipy.special import softmax

from ullebets_v2.ev_model.price_coherence import DAY

EXPERTS = ["price", "recent", "long"]
WEIGHTS = ["weight_" + name for name in EXPERTS]


def combine(predictions):
    frame = predictions.rename(columns={"control": "recent", "candidate": "long"}).reset_index(drop=True)
    ready = frame.available.notna()
    if (frame.empty or frame.key.duplicated().any()
            or len(frame[["stat", "period"]].drop_duplicates()) != 1
            or not frame.y.notna().equals(ready)
            or not frame.loc[ready, "y"].isin([0, 1]).all()
            or frame.groupby("match_key").available.nunique(dropna=False).gt(1).any()
            or not (frame.loc[ready, "available"] >= frame.loc[ready, "start"] + 10800).all()
            or not (frame.day == frame.observed // DAY * DAY).all()
            or not ((frame.train_end < frame.day) & (frame.latest_input < frame.day)
                    & (frame.observed <= frame.decision) & (frame.decision < frame.start - 900)).all()):
        raise ValueError("Invalid mixture timeline or release")
    probabilities = frame[EXPERTS].to_numpy(dtype=float)
    if not ((probabilities > 0) & (probabilities < 1)).all():
        raise ValueError("Invalid expert probability")
    y = frame.loc[ready, "y"].to_numpy()[:, None]
    p = probabilities[ready]
    likelihood = np.where(y == 1, np.log(p), np.log1p(-p))
    losses = pd.DataFrame(likelihood, columns=EXPERTS, index=frame.index[ready])
    pooled = losses.groupby(frame.loc[ready, "match_key"]).mean()
    release = frame[ready].groupby("match_key").available.first().reindex(pooled.index).to_numpy(dtype=float)
    weights = np.empty_like(probabilities)
    support = np.zeros(len(frame), dtype=int)
    for day, positions in frame.groupby("day").indices.items():
        seen = release < day
        decay = np.exp2(-(day - release[seen]) / (45 * DAY))
        weights[positions] = softmax(decay @ pooled.to_numpy()[seen])
        support[positions] = seen.sum()
    frame[WEIGHTS] = weights
    return frame.assign(candidate=(weights * probabilities).sum(axis=1),
                        control=probabilities.mean(axis=1), released_matches=support)
