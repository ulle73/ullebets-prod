"""114. Sensitivity of fixed forecasts to missing grades. No output labels."""
import numpy as np

from ullebets_v2.ev_model.price_coherence import interval

REFERENCES = ["price", "control", "v6"]


def fixture_bounds(group):
    """Each larger count can be truncated to the cap without crossing any line."""
    if (group.match_key.nunique() != 1 or group.stat.nunique() != 1
            or not group.scope.isin(["all", "home", "away"]).all()
            or not ((group.line > 0) & (group.line % 1 == .5)).all()):
        raise ValueError("Invalid fixture")
    if group.y.isna().all():
        cap = int(group.line.max()) + 1
        home, away = np.indices((cap + 1, cap + 1)).reshape(2, -1, 1)
        values = (home * (group.scope != "away").to_numpy()
                  + away * (group.scope != "home").to_numpy())
        targets = values > group.line.to_numpy()
    elif group.y.isin([0, 1]).all():
        targets = group.y.to_numpy()[None, :]
    else:
        raise ValueError("Partially graded fixture")
    # (p-y)^2 - (q-y)^2 is affine in the shared outcome.
    p = group.candidate.to_numpy()[:, None]
    q = group[REFERENCES].to_numpy()
    losses = (p ** 2 - q ** 2).mean(axis=0) - 2 * targets @ (p - q) / len(group)
    return np.stack((losses.min(axis=0), losses.max(axis=0)), axis=1)


def summarize(frame, picks, status):
    if (frame.stat.nunique() != 1 or not picks.stat.isin(frame.stat).all()
            or picks.match_key.duplicated().any() or not picks.key.isin(frame.key).all()
            or not picks.side.isin(["over", "under"]).all()
            or not (picks.taken > 1).all()):
        raise ValueError("Invalid fixed selections")
    bounds = np.mean([fixture_bounds(g) for _, g in frame.groupby("match_key")], axis=0)
    reasons = picks.match_key.map(status).fillna("no_label")
    if not reasons.eq("verified").equals(picks.y.notna()):
        raise ValueError("Unexpected grade evidence")
    win = picks.y.where(picks.side == "over", 1 - picks.y)
    profit = picks.taken * win - 1
    optimistic = profit.fillna(picks.taken - 1)
    summary = picks.assign(reason=reasons).groupby("reason").agg(
        choices=("key", "size"), closing_pairs=("clv", "count"))
    return dict(matches=frame.match_key.nunique(), unknown_matches=frame.loc[frame.y.isna(), "match_key"].nunique(),
                reasons=summary.to_dict("index"), brier_delta_bounds=dict(zip(REFERENCES, bounds.tolist())),
                roi_bounds=[float(profit.fillna(-1).mean()), float(optimistic.mean())],
                best_case_lower=interval(optimistic)[0])
