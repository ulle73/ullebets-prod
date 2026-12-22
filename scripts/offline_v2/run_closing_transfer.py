"""100. Five fixed movement models from earlier prices and verified history."""
import argparse
from hashlib import sha256
import json

import pandas as pd

from run_half_pressure import ARCHIVE, CORNERS, QUOTES, RAW, ROOT, archive_counts, from_sources, inputs, read_pinned
from run_half_pressure import verified_half_counts
from run_outcome_evidence import CAPTURE, SOURCE, audited
from run_player_signal import with_labels
from run_pressure import OLD
from ullebets_v2.ev_model.closing_transfer import TARGETS, archive_prices, assess, forecast

HISTORY = "a0c87be0f1daea2828d523bac4fb475fdce7535ef321bf0e5291bc7a3d040362"
FOLDER = ROOT / "data/v2/research_100"


def archive_inputs():
    path = ROOT / "data/v2/research_099/historical_prices.parquet"
    verified = ROOT / "data/v2/research_089/verified_counts.parquet"
    if sha256(path.read_bytes()).hexdigest() != HISTORY or sha256(verified.read_bytes()).hexdigest() != OLD:
        raise ValueError("Unexpected archive prices or labels")
    counts, _ = from_sources(archive_counts(ROOT, all_periods=True),
                             read_pinned(RAW, ARCHIVE), all_periods=True)
    full = counts[counts.period == "ALL"].drop(columns="period")
    paired = full.merge(pd.read_parquet(verified), how="outer", indicator=True, validate="one_to_one")
    if len(full) != len(paired) or not paired._merge.eq("both").all():
        raise ValueError("Archive reconstruction changed")
    return archive_prices(pd.read_parquet(path), counts), counts


def archive():
    return archive_inputs()[0]


def universes(history):
    full, status = audited()
    halves, _ = inputs(QUOTES, folder=CORNERS, corner_halves=True)
    verified_half_counts(halves["counts"])
    for stat, period in TARGETS:
        source = full if period == "ALL" else halves
        quotes = pd.DataFrame([dict(p, period=period) for p in source["prices"]
                               if p["stat"] == stat and p.get("period", "ALL") == period])
        train = history[(history.stat == stat) & (history.period == period)]
        labels = [{k: v for k, v in r.items() if k != "period"} for r in source["counts"]
                  if status.get(r["match_key"]) == "verified" and r["stat"] == stat
                  and r.get("period", "ALL") == period]
        yield stat, period, source, train, quotes, labels


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--coverage-only", action="store_true")
    args = parser.parse_args()
    history = archive()
    print(history.groupby(["stat", "period"]).agg({"match_key": "nunique", "line": "size"}))
    print(history.dropna(subset=["target"]).groupby(["stat", "period"]).agg(
        {"match_key": "nunique", "line": "size"}))
    if args.coverage_only:
        return
    FOLDER.mkdir(parents=True, exist_ok=True)
    metrics = {}
    for stat, period, source, train, quotes, labels in universes(history):
        group = f"{stat}_{period}"
        predictions = forecast(train, quotes)
        frame = with_labels(predictions, labels)
        result, rows, prices, grades = assess(frame, pd.DataFrame(source["closes"]), source["until"])
        metrics[group] = result
        for name, data in (("predictions", rows), ("priced", prices), ("settled", grades)):
            data.to_parquet(FOLDER / f"{group}_{name}.parquet", index=False)
    report = json.dumps(dict(archive=ARCHIVE, raw=HISTORY, labels=CAPTURE, prices=[SOURCE, QUOTES],
                             results=metrics), indent=2, allow_nan=False)
    (FOLDER / "report.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
