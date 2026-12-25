"""Expected goals per team implied by 1X2 and over/under goals, without looking ahead.

goals       one row per match and source: ref_open, ref_close (SofaScore's bookmaker) and every Kambi capture
goals_jobs  one row per (match_key, day) in jobs: the latest goal prices known at that time. Kambi at or before the
            capture, otherwise ref_open. `closing_*` holds ref_close and is only allowed for prices close to kickoff.

In ref_open over and under are swapped on the 2.5 line in two matches of three (222). Leaving that line out changes no forecast
for the better (233), so the tables stay as the models were chosen with. skip_open=2.5 builds them without it.
"""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd
from scipy.special import gammainc
from scipy.stats import poisson

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from ullebets_v2.ev_model.research import bench


def total_mean(lines, prob):
    """Poisson mean per quote."""
    low, high = np.full(len(lines), .05), np.full(len(lines), 12.)
    for _ in range(50):
        m = (low + high) / 2
        above = gammainc(np.floor(lines) + 1, m) > prob
        high, low = np.where(above, m, high), np.where(above, low, m)
    return (low + high) / 2


def split(total, edge):
    """Home and away means with the given total whose P(home win) - P(away win) equals edge."""
    k = np.arange(13)
    low, high = np.full(len(total), .02), np.full(len(total), .98)
    for _ in range(40):
        share = (low + high) / 2
        h, a = poisson.pmf(k[None], (total * share)[:, None]), poisson.pmf(k[None], (total * (1 - share))[:, None])
        below = np.cumsum(a, axis=1) - a
        made = (h * below).sum(1) - (a * (np.cumsum(h, axis=1) - h)).sum(1)
        high, low = np.where(made > edge, share, high), np.where(made > edge, low, share)
    share = (low + high) / 2
    return total * share, total * (1 - share)


def solve(three, goals, key):
    """three: key, p1, px, p2 (raw 1/odds). goals: key, line, over, under (odds)."""
    three = three.dropna().copy()
    margin = three.p1 + three.px + three.p2
    three[["p1", "px", "p2"]] = three[["p1", "px", "p2"]].div(margin, axis=0)
    three["margin"] = margin - 1
    g = goals.dropna().copy()
    g = g[(g.line % 1 == .5) & (g.over > 1) & (g.under > 1)]
    g["p"] = (1 / g.over) / (1 / g.over + 1 / g.under)
    g = g[g.p.between(.12, .88)]
    g["mean"] = total_mean(g.line.to_numpy(float), g.p.to_numpy(float))
    g["w"] = g.p * (1 - g.p)
    t = g.assign(m=g["mean"] * g.w).groupby(key)[["m", "w"]].sum()
    out = three.set_index(key).join((t.m / t.w).rename("goals"), how="inner").reset_index()
    out["gh"], out["ga"] = split(out.goals.to_numpy(), (out.p1 - out.p2).to_numpy())
    return out


def main(skip_open=None):
    o = bench.load("ref_odds")
    parts = []
    for when in ("open", "close"):
        three = 1 / o[o.market == "Full time"].pivot_table(index="match_key", columns="choice", values=when, aggfunc="first")[["1", "X", "2"]]
        goals = o[o.market == "Match goals"].assign(line=lambda d: pd.to_numeric(d.line)).pivot_table(index=["match_key", "line"], columns="choice", values=when, aggfunc="first").reset_index()
        goals = goals[(goals.line != skip_open) | (when == "close")]
        parts.append(solve(three.set_axis(["p1", "px", "p2"], axis=1).reset_index(), goals.rename(columns=dict(Over="over", Under="under")), ["match_key"]).assign(kind=f"ref_{when}"))
    k = bench.load_kambi(["match_key", "observed", "criterion", "offer_type", "side", "line", "odds"])
    k = k[k.match_key.notna()]
    three = k[(k.criterion == "Full Time") & (k.offer_type == "Match")]
    three = 1 / three.pivot_table(index=["match_key", "observed"], columns="side", values="odds", aggfunc="first")[["OT_ONE", "OT_CROSS", "OT_TWO"]]
    goals = k[(k.criterion == "Total Goals") & (k.offer_type == "Over/Under")]
    goals = goals.pivot_table(index=["match_key", "observed", "line"], columns="side", values="odds", aggfunc="first").reset_index()
    parts.append(solve(three.set_axis(["p1", "px", "p2"], axis=1).reset_index(), goals.rename(columns=dict(OT_OVER="over", OT_UNDER="under")), ["match_key", "observed"]).assign(kind="kambi"))
    table = pd.concat(parts, ignore_index=True)
    table.to_parquet(bench.DATA / "goals.parquet", index=False)
    print(table.groupby("kind").agg(rows=("gh", "size"), matches=("match_key", "nunique"), gh=("gh", "mean"), ga=("ga", "mean"), margin=("margin", "median")).round(3).to_string())
    jobs = bench.load("jobs")
    seen = pd.concat([bench.load(f"rows_{w}")[["match_key", "day", "observed"]] for w in ("last", "first")]).groupby(["match_key", "day"], as_index=False)["observed"].min()
    jobs = jobs.merge(seen, on=["match_key", "day"], how="left")
    jobs["known"] = jobs.observed.fillna(jobs.start - 300)
    live = table[table.kind == "kambi"].merge(jobs[["match_key", "day", "known"]], on="match_key")
    live = live[live.observed <= live.known + 1].sort_values("observed").drop_duplicates(["match_key", "day"], keep="last")
    first = jobs[["match_key", "day"]].merge(table[table.kind == "ref_open"], on="match_key").assign(observed=np.nan)
    columns = ["match_key", "day", "gh", "ga", "p1", "px", "p2", "kind"]
    out = pd.concat([live[columns], first[columns]]).drop_duplicates(["match_key", "day"])
    close = table[table.kind == "ref_close"].set_index("match_key")[["gh", "ga"]].add_prefix("closing_")
    out = out.join(close, on="match_key")
    out.to_parquet(bench.DATA / "goals_jobs.parquet", index=False)
    full = jobs.merge(out[["match_key", "day", "kind"]], on=["match_key", "day"], how="left")
    full["q"] = pd.to_datetime(full.start, unit="s").dt.to_period("Q")
    print(pd.crosstab(full[full.kickoff & full.named].q, full.kind.fillna("saknas")).to_string())
    print("sista priset:", full[full.at_last].kind.fillna("saknas").value_counts().to_dict(), "första:", full[full.at_first].kind.fillna("saknas").value_counts().to_dict())
    t = bench.load("matches").set_index("match_key")
    x = full[full.kickoff & full.kind.notna()].merge(out[["match_key", "day", "gh", "ga"]], on=["match_key", "day"]).join(t[["home_score", "away_score", "h_totalShots_ALL", "a_totalShots_ALL", "h_cornerKicks_ALL", "a_cornerKicks_ALL"]], on="match_key")
    print("corr gh-ga mot mål, skott, hörnor (skillnad hemma-borta):", *[round(float(np.corrcoef((x.gh - x.ga)[(x[a] - x[b]).notna()], (x[a] - x[b]).dropna())[0, 1]), 3) for a, b in
          (("home_score", "away_score"), ("h_totalShots_ALL", "a_totalShots_ALL"), ("h_cornerKicks_ALL", "a_cornerKicks_ALL"))])


if __name__ == "__main__":
    main()
