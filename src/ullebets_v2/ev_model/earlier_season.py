"""113. V1-only falsification under an assumed historical release delay."""
import numpy as np

from ullebets_v2.ev_model.count_distribution import prepare, replay
from ullebets_v2.ev_model.price_coherence import interval, select
from ullebets_v2.ev_model.style_transfer import SPLIT, first_prices


def partition(history, quotes, excluded):
    if (history.match_key.duplicated().any() or set(quotes.match_key) & set(excluded)
            or set(history.match_key) & set(excluded) or not (quotes.day >= SPLIT).all()
            or not (quotes.start > quotes.observed + 900).all()):
        raise ValueError("Invalid archive universe")
    proxy = history.assign(available=history.start + 10800)
    before = proxy.available < SPLIT
    return proxy[before].copy(), proxy[~before].copy()


def predict_history(history, archive, excluded, *, prepare_features=prepare):
    seed = first_prices(archive)
    prior, subsequent = partition(history, seed, excluded)
    cols = ["key", "match_key", "home", "away", "start", "observed", "created", "day",
            "stat", "scope", "line", "odds", "under", "price"]
    frame, held = prepare_features(prior, subsequent, seed[cols])
    labels = seed[["key", "h", "a", "y"]]
    labeled = frame.merge(labels, on="key", how="left", validate="one_to_one")
    scored = replay(labeled.assign(available=labeled.start + 10800))
    audit = dict(prior=len(prior), subsequent=len(subsequent), seed=len(seed), supported=len(frame))
    if held is not None:
        audit["held"] = held.match_key.nunique()
    return scored, seed, audit


def settle_history(scored, seed, model):
    if model not in ("control", "candidate") or not (scored.train_end < scored.day).all():
        raise ValueError("Invalid historical test")
    selected = select(scored.assign(candidate=scored[model]))
    closing = ["key", "closing_time", "closing_odds", "under_time", "close_under"]
    selected = selected.merge(seed[closing], on="key", how="left", validate="one_to_one")
    over = selected.side == "over"
    win = selected.y.where(over, 1 - selected.y)
    last = selected.closing_odds.where(over, selected.close_under)
    time = selected.closing_time.where(over, selected.under_time)
    valid = (time > selected.decision) & (selected.start - time).between(300, 900) & (last > 1) & np.isfinite(last)
    return selected.assign(profit=selected.taken * win - 1, historical_clv=(selected.taken / last - 1).where(valid))


def summarize(frame, picks, *, comparisons=3):
    losses = frame[["candidate", "control", "price"]].sub(frame.y, axis=0).pow(2).groupby(frame.match_key).mean()
    result = dict(fixtures=len(losses), prices=len(frame), brier=losses.mean().to_dict(),
                  paired=interval(losses.candidate - losses.control, .05 / comparisons))
    for model, rows in picks.items():
        subset = rows[rows.stat == frame.stat.iloc[0]]
        result[model] = dict(choices=len(subset), wins=int((subset.profit > 0).sum()),
                             roi=subset.profit.mean() if len(subset) else None,
                             roi_interval=interval(subset.profit), paired_prices=int(subset.historical_clv.count()),
                             historical_clv=subset.historical_clv.mean() if subset.historical_clv.count() else None)
    return result
