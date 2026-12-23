"""131. Compare repeat attempts with a matched volume control."""
import argparse
import json

import pandas as pd

from capture_shot_pairs import FILE, FOLDER, archive, audited
from run_closing_transfer import TARGETS, universes
from run_half_pressure import read_pinned
from run_player_signal import with_labels
from run_price_coherence import evaluate_choices
from run_scope_replay import eligible
from ullebets_v2.ev_model.shot_pairs import features, history, replay
from ullebets_v2.odds.market_evidence import excluded_snapshot_keys

CLOCKS = "20138a0905ba7c836ae8e76fbc4a2bc92e79cae1bcb348571e92c084d6a8223d"


def load_history():
    data, status = audited()
    labels = [r for r in data["counts"] if status[r["match_key"]] == "verified"]
    return history(read_pinned(FILE, CLOCKS), archive().to_dict("records") + labels)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--coverage-only", action="store_true")
    args = parser.parse_args()
    games, audit = load_history()
    print(audit, flush=True)
    results = {}
    unused = pd.DataFrame(columns=["stat", "period"])
    for stat, period, data, _, quotes, labels in universes(unused):
        name = f"{stat}_{period}"
        rows = features(eligible(quotes), games, period)
        print(name, len(rows), rows.match_key.nunique(), flush=True)
        if args.coverage_only:
            continue
        forecasts = replay(with_labels(rows, labels))
        clean = dict(data, closes=[c for c in data["closes"]
                                   if f"{c['match_key']}|{c['offer']}|T_MINUS_10M" not in excluded_snapshot_keys()])
        priced, settled, summary = evaluate_choices(forecasts, clean, [stat], comparisons=len(TARGETS))
        results[name] = summary[stat]
        print(name, results[name]["screen_passed"], flush=True)
        for tag, frame in (("predictions", forecasts), ("priced", priced), ("settled", settled)):
            frame.to_parquet(FOLDER / f"{name}_{tag}.parquet", index=False)
    if not args.coverage_only:
        report = dict(clocks=CLOCKS, audit=audit, results=results)
        (FOLDER / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
