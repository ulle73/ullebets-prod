"""S2 and S3. See docs/research/STANGNING.md for the locked rules."""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import json

import numpy as np
import pandas as pd

import run_closing_model as s1
import run_count_model as archive
from ullebets_v2.ev_model import count_model as cm
from ullebets_v2.ev_model.team_strength import DAY, STATS

KEY = s1.KEY
CLOSE = (5, 30.5)


def shift(rows, new_mean, probability):
    """Move the quoted probability as far in logit as the count model moves on that line."""
    result = pd.Series(np.nan, rows.index)
    for spread, part in rows.groupby("spread"):
        i = part.index
        before, after = (cm.over(part.line.to_numpy(), m[i].to_numpy(), spread).clip(.001, .999) for m in (rows.market_mean, new_mean))
        result[i] = 1 / (1 + np.exp(-(cm.logit(probability[i]) + cm.logit(after) - cm.logit(before))))
    return result


def all_lines(prices):
    base = pd.read_parquet(s1.OUT / "predictions.parquet")
    base = base[base.closing][KEY + ["observed", "market_mean", "model", "spread"]]
    full = prices[(prices.period == "ALL") & prices.ladder_ok & (prices.line % 1 == .5)]
    rows = full.merge(base, on=KEY + ["observed"]).reset_index(drop=True)
    close = full[full.minutes_before.between(*CLOSE)].sort_values("observed").drop_duplicates(KEY + ["line"], keep="last")
    rows = rows.merge(close[KEY + ["line", "over", "under"]], on=KEY + ["line"], how="left", suffixes=("", "_c"))
    two = rows.under.gt(1)
    now = pd.Series(np.where(two, (1 / rows.over) / (1 / rows.over + 1 / rows.under), 1 / rows.over), rows.index)
    later = shift(rows, rows.market_mean * np.exp(rows.model), now)
    sides = []
    for side, odds, closing, ratio in (("over", rows.over, rows.over_c, later / now), ("under", rows.under, rows.under_c, (1 - later) / (1 - now))):
        fair = (1 / closing) / (1 / rows.over_c + 1 / rows.under_c)
        won = rows.actual > rows.line if side == "over" else rows.actual < rows.line
        sides.append(rows[["match_key", "stat", "scope", "line", "start"]].assign(side=side, odds=odds, expected=ratio - 1, clv=odds / closing - 1, fair=odds * fair - 1, won=won))
    bets = pd.concat(sides)
    bets = bets[bets.odds.between(1.4, 3.5) & bets.expected.ge(.05)]
    bets = bets.sort_values(["expected", "scope", "line"], ascending=[False, True, True]).drop_duplicates(["match_key", "stat"])
    report = {}
    for s in STATS:
        b = bets[bets.stat == s]
        c = b.dropna(subset=["clv"])
        if len(b) < 5:
            report[s] = dict(bets=len(b))
            continue
        month = pd.to_datetime(c.start, unit="s").dt.strftime("%Y-%m")
        report[s] = dict(bets=len(b), kept=len(c), expected=b.expected.mean(), beat=(c.clv > 0).mean(), clv=[c.clv.mean(), *s1.interval(c.clv, .95)],
                         fair=[c.fair.mean(), *s1.interval(c.fair, .95)] if s == "cornerKicks" else None,
                         roi=np.where(b.won, b.odds - 1, -1).mean(), by_month={k: [len(g), g.clv.mean()] for k, g in c.groupby(month)})
    return report


def every_capture(prices):
    """Near-even line of each capture, thinned to one per match and six hours."""
    path = s1.OUT / "captures.parquet"
    if path.exists():
        return pd.read_parquet(path)
    settings = json.loads(s1.SETTINGS.read_text())
    counts = archive.load_counts()
    p = prices[prices.period == "ALL"]
    last = cm.near_even(p)
    slot = p.assign(slot=p["observed"] // (6 * 3600))
    parts = [cm.near_even(g) for _, g in slot[slot.minutes_before >= 60].groupby(slot.minutes_before // 360)]
    rows = pd.concat(parts, ignore_index=True)
    with ProcessPoolExecutor(8) as pool:
        levels = archive.weekly_levels(pool, counts, settings)
        past = archive.corrected(archive.price_forecasts(pool, counts, pd.concat([rows, last]), settings), levels)
    columns = KEY + ["observed", "market_mean", "minutes_before"]
    rows = archive.attach(rows, past, settings).merge(archive.attach(last, past, settings)[columns], on=KEY, suffixes=("", "_c"), validate="many_to_one")
    rows = rows[rows.observed_c - rows["observed"] >= 1800].sort_values(KEY + ["observed"]).reset_index(drop=True)
    log_mean, group = np.log(rows.market_mean), rows.groupby(KEY)
    rows["move"], rows["signal"] = np.log(rows.market_mean_c) - log_mean, np.log(rows["mean"]) - log_mean
    rows["since_first"] = log_mean - np.log(group.market_mean.transform("first"))
    rows["since_previous"] = (log_mean - log_mean.groupby([rows[k] for k in KEY]).shift()).fillna(0)
    wide = rows.pivot_table(index=["match_key", "stat", "observed"], columns="scope", values="market_mean")
    gap = np.log((wide.home + wide.away) / wide["all"]).rename("gap_total")
    rows = rows.join(gap, on=["match_key", "stat", "observed"])
    rows["gap_total"] = rows.gap_total.fillna(0) * np.where(rows.scope == "all", 1, -1)
    rows["hours"], rows["tilt"] = np.log(rows.minutes_before / 60), cm.logit(rows.price)
    rows["closing"] = rows.minutes_before_c.between(*CLOSE)
    rows.to_parquet(path)
    return rows


def with_history(rows):
    control = s1.CONTROL + ["since_first", "since_previous"]
    out = rows.assign(model=np.nan, control=np.nan, weight=np.nan, day=rows["observed"] // DAY * DAY)
    for (stat, day), batch in out[out.closing].groupby(["stat", "day"]):
        train = out[(out.stat == stat) & (out.start < day)]
        if train.match_key.nunique() < 100:
            continue
        out.loc[batch.index, "control"], _ = s1.ridge(train, batch, control)
        out.loc[batch.index, "model"], beta = s1.ridge(train, batch, ["signal"] + control)
        out.loc[batch.index, "weight"] = beta["signal"]
    out = out.dropna(subset=["model"])
    out.to_parquet(s1.OUT / "capture_predictions.parquet")
    report = {}
    for s in STATS:
        for name, low, high in (("1-12h", 60, 720), ("12-72h", 720, 4320)):
            part = out[(out.stat == s) & out.minutes_before.between(low, high, inclusive="left")]
            if part.match_key.nunique() < 20:
                report[f"{s} {name}"] = dict(matches=int(part.match_key.nunique()))
                continue
            e = s1.errors(part)
            d = pd.DataFrame(dict(m=part.match_key, none=(part.move - part.model) ** 2 - part.move ** 2,
                                  control=(part.move - part.model) ** 2 - (part.move - part.control) ** 2)).groupby("m").mean()
            report[f"{s} {name}"] = dict(matches=e["matches"], none=e["mse"]["none"], correlation=e["correlation"], weight=e["weight"],
                                         **{f"minus_{k}": [d[k].mean(), *s1.interval(d[k], 1 - .05 / 6)] for k in d})
    return report


def show(value):
    return json.dumps(value, default=float) if not isinstance(value, dict) else {
        k: [round(float(x), 6) for x in v] if isinstance(v, list) else round(float(v), 6) if isinstance(v, (float, np.floating)) else v for k, v in value.items()}


def main():
    prices = pd.read_parquet(archive.SOURCE / "prices.parquet")
    for title, report in (("S2", all_lines(prices)), ("S3", with_history(every_capture(prices)))):
        for name, row in report.items():
            print(title, name, show(row))


if __name__ == "__main__":
    main()
