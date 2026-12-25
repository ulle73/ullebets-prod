"""S4. Do the expected-value bets on first prices beat the close, and does the closing model sort them?"""
from __future__ import annotations

import numpy as np
import pandas as pd

import run_closing_model as s1
import run_count_model as archive
from ullebets_v2.ev_model import count_model as cm
from ullebets_v2.ev_model.team_strength import STATS

KEY = s1.KEY


def first_bets():
    rows = pd.read_parquet(s1.OUT / "first_attached.parquet")
    rows = pd.concat([cm.walk_forward_counts(rows[rows.stat == s].reset_index(drop=True)) for s in STATS])
    sides = pd.concat([rows.assign(side="over", odds=rows.over, ev=rows.blend * rows.over - 1), rows.assign(side="under", odds=rows.under, ev=(1 - rows.blend) * rows.under - 1)])
    bets = sides[sides.ev > 0].sort_values(["ev", "scope"], ascending=[False, True]).drop_duplicates(["match_key", "stat"])
    won = np.where(bets.side == "over", bets.actual > bets.line, bets.actual < bets.line)
    return bets.assign(won=won, pnl=np.where(won, bets.odds - 1, -1))


def main():
    prices = pd.read_parquet(archive.SOURCE / "prices.parquet")
    close = prices[prices.minutes_before.between(5, 30.5) & (prices.period == "ALL") & prices.ladder_ok].sort_values("observed")
    close = close.drop_duplicates(KEY + ["line"], keep="last")[KEY + ["line", "over", "under"]]
    moves = pd.read_parquet(s1.OUT / "predictions.parquet")[KEY + ["model", "minutes_before_c"]].rename(columns={"model": "move_expected"})
    bets = first_bets().merge(moves, on=KEY, how="left").merge(close, on=KEY + ["line"], how="left", suffixes=("", "_c"))
    bets["clv"] = np.where(bets.side == "over", bets.over / bets.over_c, bets.under / bets.under_c) - 1
    bets["agree"] = np.where(bets.side == "over", bets.move_expected, -bets.move_expected) > 0
    bets.to_parquet(s1.OUT / "agreement.parquet")
    known = bets.dropna(subset=["move_expected"])
    fmt = lambda x: [round(float(v), 4) for v in x]
    for s in (*STATS, "all"):
        b = known if s == "all" else known[known.stat == s]
        groups = {}
        for name, g in (("agree", b[b.agree]), ("not", b[~b.agree])):
            c = g.dropna(subset=["clv"])
            groups[name] = c.clv.to_numpy()
            print(s, name, "bets", len(g), "ev", round(g.ev.mean(), 3), "roi", fmt([g.pnl.mean(), *s1.interval(g.pnl, .95)]) if len(g) > 5 else None,
                  "| closed", len(c), "beat", round((c.clv > 0).mean(), 2), "clv", fmt([c.clv.mean(), *s1.interval(c.clv, .95)]) if len(c) > 5 else None)
        if min(map(len, groups.values())) > 5:
            rng = np.random.default_rng(4)
            d = [rng.choice(groups["agree"], len(groups["agree"])).mean() - rng.choice(groups["not"], len(groups["not"])).mean() for _ in range(10000)]
            print("   difference", fmt([groups["agree"].mean() - groups["not"].mean(), *np.quantile(d, [.025, .975])]))


if __name__ == "__main__":
    main()
