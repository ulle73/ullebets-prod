"""101. Fixed-choice retrospective repricing. Never use as an earlier model feature."""
import numpy as np
import pandas as pd

from ullebets_v2.ev_model.price_coherence import probabilities, select

LINE = ["match_key", "start", "period", "scope", "line", "offer"]
GROUP = ["month", "period", "scope"]


def margins(rows):
    if (rows.period.nunique() != 1 or not rows.stat.eq("cornerKicks").all()
            or rows.key.duplicated().any() or not (rows.observed <= rows.decision).all()
            or not (rows.decision < rows.start - 900).all()):
        raise ValueError("Expected early prices in one corner period")
    probabilities(rows)
    month = pd.to_datetime(rows.start, unit="s", utc=True).dt.strftime("%Y-%m")
    quotes = rows.assign(month=month, overround=1 / rows.odds + 1 / rows.under - 1)
    per_game = quotes.groupby(GROUP + ["match_key"]).overround.median()
    table = per_game.groupby(level=GROUP).agg(["median", "size"]).reset_index()
    ticks = quotes.sort_values("observed").groupby(LINE).overround.agg(["first", "last", "size"])
    repeats = ticks[ticks["size"] >= 2]
    changes = repeats["last"] - repeats["first"]
    return quotes, table, changes


def reprice(picks, table, month):
    reference = table[table.month == month][["period", "scope", "median"]].rename(
        columns={"median": "scenario_margin"})
    out = picks.merge(reference, how="left", on=["period", "scope"], validate="many_to_one")
    if (not np.isfinite(out.scenario_margin).all() or not out.side.isin(["over", "under"]).all()
            or not out.candidate.between(0, 1).all() or not out.price.between(0, 1, inclusive="neither").all()):
        raise ValueError("Invalid or missing reference")
    q = out.price.where(out.side == "over", 1 - out.price)
    p = out.candidate.where(out.side == "over", 1 - out.candidate)
    if not np.allclose(out.taken * q * (1 + out.overround), 1., atol=1e-10, rtol=0):
        raise ValueError("Quoted margin does not reconstruct the selected price")
    out["max_margin"] = p / q - 1
    out["scenario_odds"] = 1 / (q * (1 + out.scenario_margin))
    if not (out.scenario_odds > 1).all():
        raise ValueError("Invalid theoretical odds")
    out["scenario_ev"] = p * out.scenario_odds - 1
    win = out.y.where(out.side == "over", 1 - out.y)
    out["original_profit"] = win * out.taken - 1
    out["scenario_profit"] = win * out.scenario_odds - 1
    return out


def stress(rows, month):
    quotes, table, changes = margins(rows)
    picks = reprice(select(quotes), table, month)
    return picks, dict(
        monthly=table.to_dict("records"), repeated=len(changes),
        median_change=float(changes.median()) if len(changes) else None,
        moves_above_one_point=int((changes.abs() > .01).sum()),
        selections=len(picks), graded=int(picks.y.count()),
        median_max_margin=picks.max_margin.median(), median_original_ev=picks.ev.median(),
        still_positive=int((picks.scenario_ev > 0).sum()), median_scenario_ev=picks.scenario_ev.median(),
        original_roi=picks.original_profit.mean(), scenario_roi=picks.scenario_profit.mean(),
    )
