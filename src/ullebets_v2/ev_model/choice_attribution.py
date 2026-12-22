"""109. Paired first-choice attribution on fixed, previously inspected forecasts."""
import numpy as np
import pandas as pd

from ullebets_v2.ev_model.price_coherence import select

IDS = ["stat", "match_key"]


def choices(frame, until):
    if (frame.key.duplicated().any()
            or not ((frame.observed <= frame.decision) & (frame.decision < frame.start)).all()
            or not frame.y.isna().equals(frame.available.isna())
            or not frame.y.dropna().isin([0, 1]).all()
            or not (frame.available.dropna() >= (frame.start + 10800)[frame.available.notna()]).all()
            or frame.groupby(IDS)[["start", "available"]].nunique(dropna=False).gt(1).any().any()):
        raise ValueError("Invalid fixture timing or grade")
    cols = IDS + ["key", "decision", "odds", "under"]
    panel = frame[IDS + ["start", "available"]].drop_duplicates()
    for model in ("candidate", "control"):
        picks = select(frame[cols].assign(candidate=frame[model]))
        selected = picks[IDS + ["key", "side", "taken"]].merge(
            frame[["key", "y"]], on="key", validate="one_to_one")
        win = selected.y.where(selected.side == "over", 1 - selected.y)
        selected["profit"] = selected.taken * win - 1
        panel = panel.merge(selected.set_index(IDS).drop(columns="y").add_prefix(model + "_"),
                            how="left", left_on=IDS, right_index=True, validate="one_to_one")
    a, b = panel.candidate_key.notna(), panel.control_key.notna()
    same = panel.candidate_key.eq(panel.control_key) & panel.candidate_side.eq(panel.control_side)
    panel["choice"] = np.select([same, a & b, a, b], ["same", "different", "candidate", "control"], "neither")
    panel["graded"] = panel.available < until
    for model in ("candidate", "control"):
        profit = model + "_profit"
        panel[profit] = panel[profit].where(panel[model + "_key"].notna(), 0.).where(panel.graded)
    panel["difference"] = panel.candidate_profit - panel.control_profit
    panel["week"] = pd.to_datetime(panel.start, unit="s", utc=True).dt.strftime("%G-W%V")
    return panel


def sign_tail(values):
    """Exact conditional tail, with ties, under week-level sign symmetry."""
    x = np.asarray(values, dtype=float)
    x = x[x != 0]
    if len(x) > 20 or not np.isfinite(x).all():
        raise ValueError("Expected at most 20 finite nonzero weekly differences")
    sums = np.zeros(1)
    for value in x:
        sums = np.r_[sums + value, sums - value]
    return float(np.mean(sums >= x.sum() - 1e-10))


def bounds(num, den, alpha):
    valid = den > 0
    if not valid.any():
        return None
    return np.quantile(num[valid] / den[valid], [alpha / 2, 1 - alpha / 2]).tolist()


def summarize(panel):
    graded = panel[panel.graded]
    if (panel.stat.nunique() != 1 or graded.match_key.duplicated().any()
            or graded.difference.isna().any() or graded.week.nunique() < 2):
        raise ValueError("Expected distinct graded matches from one target across multiple weeks")
    weekly = graded.groupby("week").agg(fixtures=("match_key", "size"), bets=("candidate_key", "count"),
                                        units=("candidate_profit", "sum"), delta=("difference", "sum"))
    draws = np.random.default_rng(109).integers(len(weekly), size=(50000, len(weekly)))
    fixtures, bets, units, delta = weekly.to_numpy()[draws].sum(axis=1).T
    remaining = weekly.bets.sum() - weekly.bets
    excluding = ((weekly.units.sum() - weekly.units) / remaining.where(remaining > 0)).dropna()
    parts = graded.groupby("choice").agg(matches=("match_key", "size"), model=("candidate_profit", "sum"),
                                        baseline=("control_profit", "sum"), delta=("difference", "sum"))
    return dict(matches=len(graded), weeks=len(weekly), breakdown=parts.to_dict("index"),
                bets=int(weekly.bets.sum()), control_bets=int(graded.control_key.count()),
                units=float(weekly.units.sum()), control_units=float(graded.control_profit.sum()),
                delta_per_match=float(graded.difference.mean()), adjusted=bounds(delta, fixtures, .05 / 3),
                roi_interval=bounds(units, bets, .05), zero_stake_draws=int((bets == 0).sum()),
                omit_one_week=[excluding.min(), excluding.max()] if len(excluding) else None,
                sign_tail=sign_tail(weekly.delta))
