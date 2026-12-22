"""104. Measure persistence of team-level errors on five pre-match markets."""
import json

from run_closing_transfer import ARCHIVE, CAPTURE, HISTORY, QUOTES, ROOT, SOURCE, TARGETS, archive_inputs, universes
from run_player_signal import with_labels
from run_price_coherence import evaluate_choices
from ullebets_v2.ev_model.team_errors import forecast

FOLDER = ROOT / "data/v2/research_104"


def run(predict, folder, *, describe=None, with_counts=False):
    folder.mkdir(parents=True, exist_ok=True)
    results = {}
    prices, counts = archive_inputs()
    for stat, period, source, history, quotes, labels in universes(prices):
        group = f"{stat}_{period}"
        extra = {}
        if with_counts:
            extra = dict(old=counts[(counts.stat == stat) & (counts.period == period)], live=labels)
        rows = predict(history, with_labels(quotes, labels), **extra)
        priced, settled, metrics = evaluate_choices(rows, source, [stat], comparisons=len(TARGETS))
        results[group] = metrics[stat]
        if describe:
            results[group]["coverage"] = describe(source, history, rows)
        print(group, len(rows), int(rows.train_matches.min()), int(rows.train_matches.max()), flush=True)
        for name, data in (("predictions", rows), ("priced", priced), ("settled", settled)):
            data.to_parquet(folder / f"{group}_{name}.parquet", index=False)
    report = json.dumps(dict(archive=ARCHIVE, raw=HISTORY, labels=CAPTURE, prices=[SOURCE, QUOTES],
                             results=results), indent=2, allow_nan=False)
    (folder / "report.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    run(forecast, FOLDER)
