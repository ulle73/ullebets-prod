"""279. How much to stake when every bet is an over and the level can be wrong for all of them at once.

    run.sh scripts/research/e279_stakes.py
"""
import numpy as np
import pandas as pd
from scipy.stats import norm

import e230_value as e230
from ullebets_v2.ev_model.research import bench, core, price_blend as pb
from ullebets_v2.ev_model.research.core import DAY

RULES = {"full Kelly": (1, None), "halv": (.5, None), "fjärdedel": (.25, None), "åttondel": (.125, None), "sextondel": (.0625, None), "fast 1 %": (None, .01), "fast 0,5 %": (None, .005)}
CAPS, DRAWS = (.05, .10, .20), 4000


def bets() -> pd.DataFrame:
    model = pd.read_parquet(pb.FOLDER / "218_mean3_first.parquet")
    b = e230.best(e230.priced(e230.quotes(), model)).query("stat != 'cornerKicks' and side == 'over' and ev > 0 and start >= @bench.SHIFT")
    return b.sort_values(["start", "match_key", "stat"], ignore_index=True).assign(date=lambda x: x.start // DAY)


def stakes(b, rule, cap) -> np.ndarray:
    share, flat = RULES[rule]
    x = np.full(len(b), flat) if share is None else share * (b.ev / (b.odds - 1)).to_numpy()
    total = pd.Series(x).groupby(b.date.to_numpy()).transform("sum").to_numpy()
    return x * np.minimum(1, cap / total)


def path(b, stake, wins) -> np.ndarray:
    """Bank after every day, one row per draw. All bets of a day are sized on the bank in the morning."""
    gain = stake * (wins * b.odds.to_numpy() - 1)
    days = b.date.to_numpy()
    edges = np.flatnonzero(np.r_[True, days[1:] != days[:-1]])
    return np.cumprod(1 + np.add.reduceat(np.atleast_2d(gain), edges, axis=1), axis=1)


def worst(bank) -> np.ndarray:
    top = np.maximum.accumulate(np.column_stack([np.ones(len(bank)), bank]), axis=1)
    return 1 - (np.column_stack([np.ones(len(bank)), bank]) / top).min(axis=1)


def together(b) -> float:
    """Correlation between the two bets of one match, in standard normal units of what the model missed."""
    u = norm.ppf(np.clip(np.where(b.win > 0, 1 - b.p / 2, (1 - b.p) / 2), .02, .98))  # middle of the part of the scale the result fell in
    w = b.assign(u=u).pivot(index="match_key", columns="stat", values="u").dropna()
    return float(w.corr().iloc[0, 1])


def draw(b, rng, real=1., common=.05, league=.05, same=.5) -> np.ndarray:
    """Results drawn again. `real`: the part of the value that is true."""
    month = pd.to_datetime(b.start, unit="s").dt.strftime("%Y-%m")
    m, l = pd.factorize(month)[0], pd.factorize(month + b.league)[0]
    match = pd.factorize(b.match_key)[0]
    shift = common * rng.standard_normal((DRAWS, m.max() + 1))[:, m] + league * rng.standard_normal((DRAWS, l.max() + 1))[:, l]
    mean = b["mean"].to_numpy() * np.exp(shift - (common ** 2 + league ** 2) / 2)
    p = core.over(b.line.to_numpy(), mean, b.spread.to_numpy())
    p = p - (1 - real) * (b.p - 1 / b.odds).to_numpy()
    z = np.sqrt(same) * rng.standard_normal((DRAWS, match.max() + 1))[:, match] + np.sqrt(1 - same) * rng.standard_normal((DRAWS, len(b)))
    return norm.cdf(z) < p


if __name__ == "__main__":
    b = bets()
    same = together(b)
    size = b.groupby("date").size()
    print(f"{len(b)} spel på {b.match_key.nunique()} matcher och {len(size)} dagar, som mest {size.max()} på en dag, väntat {b.ev.mean():+.1%}, utfall {b.profit.mean():+.1%}, Kelly i mitten {(b.ev / (b.odds - 1)).median():.1%}. Samband i samma match {same:.2f}")
    rng = np.random.default_rng(279)
    worlds = {"modellen har rätt i snitt": draw(b, rng, 1., same=max(same, .3)), "tre fjärdedelar av värdet är sant": draw(b, rng, .75, same=max(same, .3)), "inget värde alls": draw(b, rng, 0., same=max(same, .3))}
    for rule in RULES:
        for cap in CAPS:
            s = stakes(b, rule, cap)
            real = path(b, s, b.win.to_numpy())
            text = [f"insats i mitten {np.median(s):.2%}, största {s.max():.1%}", f"verklig väg x{real[0, -1]:.2f}, djupaste fall {worst(real)[0]:.0%}"]
            for name, wins in worlds.items():
                bank = path(b, s, wins)
                fall = worst(bank)
                text.append(f"{name}: x{np.median(bank[:, -1]):.2f} [{np.quantile(bank[:, -1], .05):.2f}, {np.quantile(bank[:, -1], .95):.2f}], halverad {np.mean(fall >= .5):.0%}")
            print(f"{rule}, högst {cap:.0%} per dag: " + " | ".join(text), flush=True)
