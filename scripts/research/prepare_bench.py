"""Build the shared bench tables in data/v2/research from the archive and the unchanged 135 model.

matches  one row per match with counts for every statistic and period
jobs     every (match, UTC day) that needs a forecast, from results released before that day
baseline 135 forecasts (level corrected), 134 forecasts and league means for every job
rows_*   the price rows of 135 at the last and the first capture, with its own predictions
captures near-even line and price-implied mean for every capture
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
import os
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts/offline_v2")]

import run_count_model as rc
from ullebets_v2.ev_model import count_model as cm
from ullebets_v2.ev_model.research import bench, core

OUT, rc.SOURCE = bench.DATA, bench.ARCHIVE
BEGIN = datetime(2024, 12, 2, tzinfo=UTC).timestamp()


def matches(counts_all, labelled):
    wide = counts_all.pivot(index="match_key", columns=["stat", "period"], values=["h", "a"])
    wide.columns = [f"{side}_{stat}_{period}" for side, stat, period in wide.columns]
    base = labelled.drop_duplicates("match_key").set_index("match_key")[["start", "league", "home", "away", "source"]]
    fixtures = pd.read_parquet(OUT / "fixtures.parquet").set_index("match_key")[["tournament", "season", "round"]]
    meta = pd.read_parquet(OUT / "meta.parquet").set_index("match_key")[["home_name", "away_name", "home_score", "away_score"]]
    out = base.join(fixtures).join(meta).join(wide).reset_index().sort_values(["start", "match_key"], ignore_index=True)
    out["day"] = out.start // core.DAY * core.DAY
    out["named"] = out.league.isin(rc.NAMED)
    return out


def capture_table(prices, settings):
    """Every capture. Market mean from the near-even line and from a fit to the whole ladder."""
    p = prices[prices.ladder_ok & (prices.observed <= prices.start - 300) & prices.over.gt(1)].copy()
    p = p[(p.stat != "cornerKicks") | p.under.gt(1)]
    p["price"] = core.fair_over(p.over.to_numpy(), p.under.to_numpy())
    p["margin"] = 1 / p.over + 1 / p.under - 1
    spread = {(s, scope): settings[s]["total_spread" if scope == "all" else "team_spread"] for s in core.STATS for scope in core.SCOPES}
    p["spread"] = [spread[k] for k in zip(p.stat, p.scope)]
    p["line_mean"] = core.implied_mean(p.line, p.price, p.spread)
    p["gap"] = (p.price - .5).abs()
    key = ["match_key", "stat", "period", "scope", "observed", "source"]
    near = p.sort_values([*key, "gap", "line"]).drop_duplicates(key)
    weight = p.price * (1 - p.price)
    ladder = (p.line_mean * weight).groupby([p[k] for k in key]).sum() / weight.groupby([p[k] for k in key]).sum()
    size = p.groupby(key).agg(lines=("line", "size"), margin_all=("margin", "mean"))
    out = near.set_index(key)[["line", "over", "under", "price", "margin", "spread", "line_mean", "actual", "start", "minutes_before", "last_price"]]
    return out.rename(columns={"line_mean": "market_mean"}).join(ladder.rename("ladder_mean")).join(size).reset_index()


def main():
    settings = bench.SETTINGS
    counts_all = pd.read_parquet(rc.SOURCE / "counts.parquet")
    counts = rc.load_counts()
    table = matches(counts_all, counts)
    table.to_parquet(OUT / "matches.parquet", index=False)
    last, first = rc.load_prices(), rc.load_prices(first=True)
    games = table[table.start >= BEGIN]
    # Coming matches have zeros as results. All of them are forecast as of the day the first one starts: on a later day those zeros would count as played.
    coming = games.source == "coming"
    wanted = pd.concat([last[["match_key", "observed"]].assign(use="last"), first[["match_key", "observed"]].assign(use="first"),
                        games[["match_key"]].assign(observed=games.start.where(~coming, games.start[coming].min()), use="kickoff")])
    wanted["day"] = wanted.observed // core.DAY * core.DAY
    jobs = pd.get_dummies(wanted.drop_duplicates(["match_key", "day", "use"])[["match_key", "day", "use"]], columns=["use"], prefix="", prefix_sep="")
    jobs = jobs.groupby(["match_key", "day"], as_index=False)[["kickoff", "last", "first"]].max().rename(columns=dict(last="at_last", first="at_first"))
    jobs = jobs.merge(table[["match_key", "start", "league", "named", "home", "away"]], on="match_key").sort_values(["day", "match_key"], ignore_index=True)
    jobs.to_parquet(OUT / "jobs.parquet", index=False)
    with ProcessPoolExecutor(int(os.environ.get("RESEARCH_PROCS", 8))) as pool:
        old = rc.price_forecasts(pool, counts, wanted[["match_key", "observed"]], settings)
        levels = rc.weekly_levels(pool, counts, settings)
    new = rc.corrected(old, levels)
    keys = ["match_key", "day", "stat"]
    base = new.merge(old[[*keys, "mh", "ma"]], on=keys, suffixes=("", "_134")).rename(
        columns=dict(mh="h", ma="a", mh_134="h_134", ma_134="a_134", lh="h_league", la="a_league", model_level="level"))
    base.drop(columns=["latest", "league_level"]).to_parquet(OUT / "baseline.parquet", index=False)
    for name, prices in (("last", last), ("first", first)):
        rows = rc.attach(prices, new, settings)
        done = pd.concat([cm.walk_forward_counts(rows[rows.stat == s]) for s in core.STATS])
        rows = rows.merge(done[["match_key", "stat", "scope", "control", "blend", "weight", "control_mean", "blend_mean"]], on=["match_key", "stat", "scope"], how="left")
        rows.drop(columns=["latest", "gap"]).to_parquet(OUT / f"rows_{name}.parquet", index=False)
        if name == "last":
            official = pd.read_parquet(rc.FOLDER / "predictions_follow.parquet")
            check = rows.dropna(subset=["blend"]).merge(official, on=["match_key", "stat", "scope"], suffixes=("", "_official"))
            print("same rows as 135:", len(check) == len(official) == rows.blend.notna().sum(), "largest difference", float((check.blend - check.blend_official).abs().max()))
    captures = capture_table(pd.read_parquet(rc.SOURCE / "prices.parquet"), settings)
    captures.to_parquet(OUT / "captures.parquet", index=False)
    print({k: len(v) for k, v in dict(matches=table, jobs=jobs, baseline=base, captures=captures).items()}, "days", jobs.day.nunique())


if __name__ == "__main__":
    main()
