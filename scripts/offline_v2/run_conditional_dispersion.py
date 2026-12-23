"""130. Compare mean error and excess variation in two periods."""
import json

import pandas as pd

from run_closing_transfer import ROOT, TARGETS, archive_inputs, universes
from run_memory_challenge import pinned_predictions
from run_player_signal import with_labels
from run_price_coherence import evaluate_choices
from run_scope_replay import eligible
from ullebets_v2.ev_model.conditional_dispersion import replay
from ullebets_v2.ev_model.earlier_season import settle_history, summarize
from ullebets_v2.odds.market_evidence import excluded_snapshot_keys

FOLDER = ROOT / "data/v2/research_130"


def earlier_results(predictions, seed):
    picks = settle_history(predictions, seed, "candidate")
    result = summarize(predictions, {"selected": picks}, comparisons=len(TARGETS))
    losses, choices = result["brier"], result["selected"]
    result["screen_passed"] = bool(
        result["fixtures"] >= 150 and losses["candidate"] < min(losses["price"], losses["control"])
        and result["paired"][1] < 0 and choices["choices"] >= 100 and choices["roi_interval"][0] > 0)
    return result


def run(folder, forecast, *, support=None):
    folder.mkdir(exist_ok=True)
    prices, counts = archive_inputs()
    report = {}
    for stat, period, data, history, quotes, labels in universes(prices):
        group = f"{stat}_{period}"
        old = counts[(counts.stat == stat) & (counts.period == period)]
        older, current, seed = forecast(history, with_labels(eligible(quotes), labels), old, labels)
        expected = eligible(pinned_predictions(group))
        cols = ["price", "y", "available", "decision", "v6"]
        pd.testing.assert_frame_equal(current.set_index("key")[cols].sort_index(),
                                      expected.set_index("key")[cols].sort_index())
        clean = dict(data, closes=[c for c in data["closes"]
                                   if f"{c['match_key']}|{c['offer']}|T_MINUS_10M" not in excluded_snapshot_keys()])
        priced, settled, summary = evaluate_choices(current, clean, [stat], comparisons=len(TARGETS))
        report[group] = dict(earlier=earlier_results(older, seed), v2=summary[stat])
        if support:
            for era, frame in (("earlier", older), ("v2", current)):
                report[group][era]["support"] = support(frame)
        for name, rows in (("earlier", older), ("v2", current), ("priced", priced), ("settled", settled)):
            rows.to_parquet(folder / f"{group}_{name}.parquet", index=False)
        print(group, len(older), len(current), report[group]["earlier"]["screen_passed"],
              summary[stat]["screen_passed"], flush=True)
    (folder / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")


def main():
    run(FOLDER, lambda history, quotes, old, labels: replay(history, quotes))


if __name__ == "__main__":
    main()
