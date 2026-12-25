"""S1. Forecast how the bookmaker's implied count moves from the first price to the last."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import run_count_model as archive
from ullebets_v2.ev_model import count_model as cm
from ullebets_v2.ev_model.team_strength import DAY, STATS

OUT = ROOT / "data/v2/closing_model"
SETTINGS = ROOT / "models/ev/count_model_v1/settings.json"
KEY = ["match_key", "stat", "scope"]
CONTROL = ["gap_total", "hours", "tilt"]


def pairs():
    """First price with forecast, joined with the implied count of the last price."""
    settings = json.loads(SETTINGS.read_text())
    counts = archive.load_counts()
    first, last = archive.load_prices(first=True), archive.load_prices()
    with ProcessPoolExecutor(8) as pool:
        levels = archive.weekly_levels(pool, counts, settings)
        past = archive.corrected(archive.price_forecasts(pool, counts, pd.concat([first, last]), settings), levels)
    first, last = (archive.attach(x, past, settings) for x in (first, last))
    last = last[KEY + ["observed", "market_mean", "minutes_before", "line", "price", "over", "under"]]
    rows = first.merge(last, on=KEY, suffixes=("", "_c"), validate="one_to_one")
    rows = rows[rows.minutes_before.ge(60) & (rows.observed_c - rows["observed"]).ge(1800)].copy()
    rows["move"] = np.log(rows.market_mean_c / rows.market_mean)
    rows["signal"] = np.log(rows["mean"] / rows.market_mean)
    wide = rows.pivot(index=["match_key", "stat"], columns="scope", values="market_mean")
    gap = np.log((wide.home + wide.away) / wide["all"]).rename("gap_total")
    rows = rows.join(gap, on=["match_key", "stat"])
    rows["gap_total"] = rows.gap_total.fillna(0) * np.where(rows.scope == "all", 1, -1)
    rows["hours"], rows["tilt"] = np.log(rows.minutes_before / 60), cm.logit(rows.price)
    rows["closing"] = rows.minutes_before_c.between(5, 30.5)
    return rows.reset_index(drop=True)


def ridge(train, test, features):
    """Equal match weight, one intercept per scope, standardized inputs, unit penalty."""
    weight = 1 / train.groupby("match_key").line.transform("size").to_numpy()
    mean = np.average(train[features], axis=0, weights=weight)
    scale = np.sqrt(np.average((train[features] - mean) ** 2, axis=0, weights=weight)).clip(1e-9)

    def matrix(rows):
        return np.column_stack([*(rows.scope == s for s in ("all", "home", "away")), (rows[features] - mean) / scale]).astype(float)

    x = matrix(train)
    beta = np.linalg.solve(x.T @ (weight[:, None] * x) + np.eye(x.shape[1]), x.T @ (weight * train.move))
    return matrix(test) @ beta, dict(zip(features, beta[3:] / scale))


def walk_forward(rows):
    out = rows.assign(model=np.nan, control=np.nan, weight=np.nan, day=rows["observed"] // DAY * DAY)
    for (stat, day), batch in out.groupby(["stat", "day"]):
        train = out[(out.stat == stat) & (out.start < day)]
        if train.match_key.nunique() < 100:
            continue
        out.loc[batch.index, "control"], _ = ridge(train, batch, CONTROL)
        out.loc[batch.index, "model"], beta = ridge(train, batch, ["signal"] + CONTROL)
        out.loc[batch.index, "weight"] = beta["signal"]
    return out.dropna(subset=["model"])


def interval(values, level):
    draws = np.random.default_rng(1).choice(np.asarray(values), size=(10000, len(values))).mean(axis=1)
    return [float(x) for x in np.quantile(draws, [(1 - level) / 2, (1 + level) / 2])]


def errors(rows):
    e = pd.DataFrame(dict(match_key=rows.match_key, model=(rows.move - rows.model) ** 2, control=(rows.move - rows.control) ** 2, none=rows.move ** 2))
    e = e.groupby("match_key").mean()
    return dict(matches=len(e), rows=len(rows), mse={k: float(e[k].mean()) for k in e}, weight=float(rows.weight.mean()),
                correlation=float(np.corrcoef(rows.move, rows.model)[0, 1]),
                **{f"minus_{k}": [float((e.model - e[k]).mean()), *interval(e.model - e[k], 1 - .05 / 3)] for k in ("none", "control")})


def bets(rows, prices):
    """The side expected to shorten, scored on the identical line at the close."""
    close = prices[prices.minutes_before.between(5, 30.5) & (prices.period == "ALL") & prices.ladder_ok].sort_values("observed")
    close = close.drop_duplicates(KEY + ["line"], keep="last")[KEY + ["line", "over", "under"]]
    r = rows.drop(columns=["over_c", "under_c"]).merge(close, on=KEY + ["line"], how="left", suffixes=("", "_c"))
    r["side_over"] = r.model > 0
    r = r[r.side_over | r.under.gt(1)]
    r = r.assign(size=r.model.abs()).sort_values("size", ascending=False).drop_duplicates(["match_key", "stat"])
    odds, closing = np.where(r.side_over, r.over, r.under), np.where(r.side_over, r.over_c, r.under_c)
    r = r.assign(odds=odds, clv=odds / closing - 1, won=np.where(r.side_over, r.actual > r.line, r.actual < r.line))
    fair = np.where(r.side_over, 1 / r.over_c, 1 / r.under_c) / (1 / r.over_c + 1 / r.under_c)
    r["fair"] = odds * fair - 1
    report = {}
    for name, part in (("all", r), ("top_quarter", r[r["size"] >= r["size"].quantile(.75)])):
        c = part.dropna(subset=["clv"])
        report[name] = dict(bets=len(part), line_kept=len(c), beat=float((c.clv > 0).mean()), worse=float((c.clv < 0).mean()), clv=float(c.clv.mean()),
                            clv_interval=interval(c.clv, .95), fair=None if c.fair.isna().all() else float(c.fair.mean()),
                            roi=float(np.where(part.won, part.odds - 1, -1).mean()))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "pairs.parquet"
    if args.rebuild or not path.exists():
        pairs().to_parquet(path)
    rows = walk_forward(pd.read_parquet(path))
    rows.to_parquet(OUT / "predictions.parquet")
    prices = pd.read_parquet(archive.SOURCE / "prices.parquet")
    report = {}
    for s in STATS:
        part = rows[rows.stat == s]
        report[s] = dict(closing=errors(part[part.closing]), every=errors(part), bets=bets(part[part.closing], prices))
    (OUT / "report.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=None).replace('"cornerKicks"', '\n"cornerKicks"').replace('"shotsOnGoal"', '\n"shotsOnGoal"').replace('"totalShots"', '\n"totalShots"'))


if __name__ == "__main__":
    main()
