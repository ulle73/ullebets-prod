"""Descriptive sensitivity. Fixed algorithms, no further model searches."""

import sys
from pathlib import Path
import numpy as np
import pandas as pd


def audit(folder):
    picks = pd.read_parquet(folder / "prices-picks.parquet")
    panel = pd.read_parquet(folder / "prices-panel.parquet")
    print("fixtures with later prices", panel[panel.clv.notna()].mid.nunique())
    for name in ("ridge", "trees"):
        g = picks[picks.rule == name].dropna(subset=["clv"]).copy()
        print(
            name,
            g.mid.nunique(),
            "fixtures",
            (g.clv > 0).sum(),
            "up",
            (g.clv == 0).sum(),
            "flat",
            (g.clv < 0).sum(),
            "down",
        )
        print(
            g.groupby("kind").agg(
                n=("mid", "size"), avg=("clv", "mean"), minutes=("minutes", "median")
            )
        )
        print("worst delete-one", min(g[g.mid != i].clv.mean() for i in g.mid.unique()))
        print(
            "missing average needed for zero",
            -g.clv.sum() / (len(picks[picks.rule == name]) - len(g))
            if len(g) < len(picks[picks.rule == name])
            else None,
        )
        print(
            "timing sensitivity",
            g.groupby(
                pd.cut(g.minutes, [0, 15, 60, 180, 360, 1440, np.inf]), observed=True
            ).clv.agg(["size", "mean"]),
        )
    complete = picks.groupby(["mid", "rule"]).clv.agg(["count", "mean"])
    wide = complete["mean"].where(complete["count"] == 2).unstack().dropna()
    day = (panel.set_index("mid").start.groupby(level=0).first() // 86400).loc[wide.index]
    print("joint", len(wide), day.nunique(), "days")
    for name in ("trees", "ridge"):
        for control in ("highest", "random", "ridge" if name == "trees" else "trees"):
            delta = wide[name] - wide[control]
            grouped = delta.groupby(day).agg(["sum", "size"])
            draw = np.random.default_rng(2312).integers(len(grouped), size=(10000, len(grouped)))
            boot = grouped["sum"].to_numpy()[draw].sum(axis=1) / grouped["size"].to_numpy()[
                draw
            ].sum(axis=1)
            print(name, control, round(delta.mean(), 4), np.quantile(boot, [0.025, 0.975]).round(4))


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
