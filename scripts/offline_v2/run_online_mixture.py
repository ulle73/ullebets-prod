"""127. Compare online and fixed weighting on two disjoint periods."""
from hashlib import sha256
import json

import pandas as pd

from run_closing_transfer import CORNERS, QUOTES, ROOT, SOURCE, TARGETS, inputs
from run_memory_challenge import pinned_predictions
from run_price_coherence import evaluate_choices
from run_scope_replay import eligible
from ullebets_v2.ev_model.online_mixture import EXPERTS, WEIGHTS, combine
from ullebets_v2.ev_model.price_coherence import interval, select
from ullebets_v2.odds.market_evidence import excluded_snapshot_keys

FOLDER = ROOT / "data/v2/research_127"
PINS = {
    "cornerKicks_1ST": "c285409772195feec354cf373b7f4f2374284263d6e3d57c0172f8041c7df1da",
    "cornerKicks_2ND": "e2642a9c7e0797d1fe97cd7f4d519fecca12211c2421ea8b969a28cc3c5df52b",
    "cornerKicks_ALL": "8f3818066f96fe9a6e9b6e4ce1214b494fa6d209f943ff1c98edad2fba223d82",
    "shotsOnGoal_ALL": "d8993229585c4ab2f086392e4b9b69ab2416784f8297cf4094c31b6d02258752",
    "totalShots_ALL": "10d3864322a12555eaf4728798c0a1af861095db607c0811b6d47dbeb60d56a0",
}
CLEAN = {
    "cornerKicks_ALL": "9e14854dfc2f656ab9d1a7d325eeed207fa9703f50dea9be95f1d5051dadd539",
    "shotsOnGoal_ALL": "fcddef2589c97168ab05b8767beba83468e843d4123d7118f7cbd75d505ebd5c",
}


def pinned(study, file, digest):
    path = ROOT / f"data/v2/research_{study}/{file}_predictions.parquet"
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Unverified predictions for {file}")
    return pd.read_parquet(path)


def assess(frame, source=None):
    columns = ["candidate", "control", *EXPERTS]
    if source is not None:
        columns.append("v6")
    graded = frame[frame.available.notna()]
    losses = graded[columns].sub(graded.y, axis=0).pow(2).groupby(graded.match_key).mean()
    mean = losses.mean()
    diff = interval(losses.candidate - losses.control, .05 / len(TARGETS))
    if source is None:
        if len(graded) != len(frame):
            raise ValueError("Missing historical outcome")
        picks = select(frame)
        win = picks.y.where(picks.side == "over", 1 - picks.y)
        settled = picks.assign(profit=picks.taken * win - 1)
        closes = {}
    else:
        stat = frame.stat.iloc[0]
        clean = dict(source, closes=[c for c in source["closes"]
                                     if f"{c['match_key']}|{c['offer']}|T_MINUS_10M" not in excluded_snapshot_keys()])
        picks, settled, summary = evaluate_choices(frame, clean, [stat], comparisons=len(TARGETS))
        closes = {k: summary[stat][k] for k in ("official_closes", "mean_clv", "price_only")}
    roi = interval(settled.profit)
    passed = (len(losses) >= 150 and mean.candidate < mean.drop("candidate").min()
              and diff[1] < 0 and len(settled) >= 100 and roi[0] > 0)
    return dict(prices=len(frame), graded=len(graded), matches=len(losses), brier=mean.to_dict(),
                adjusted=diff, bets=len(settled), roi=settled.profit.mean() if len(settled) else None,
                roi_interval=roi, weights=frame[WEIGHTS].mean().to_dict(), passed=bool(passed), **closes)


def main():
    FOLDER.mkdir(exist_ok=True)
    full, _ = inputs(SOURCE)
    halves, _ = inputs(QUOTES, folder=CORNERS, corner_halves=True)
    report = {}
    for stat, period in TARGETS:
        group = f"{stat}_{period}"
        old = pinned(121, group, PINS[group])
        current = pinned(125, group + "_120", CLEAN[group]) if group in CLEAN else pinned_predictions(group)
        if (len(eligible(current)) != len(current) or set(old.match_key) & set(current.match_key)
                or old.available.max() >= current.day.min()):
            raise ValueError("Ineligible prices or overlapping eras")
        report[group] = {}
        for era, rows, data in (("earlier", old, None), ("v2", current, full if period == "ALL" else halves)):
            predictions = combine(rows)
            result = assess(predictions, data)
            report[group][era] = result
            predictions.to_parquet(FOLDER / f"{group}_{era}.parquet", index=False)
            print(group, era, result["matches"], result["bets"], result["roi"], result["passed"])
    (FOLDER / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
