"""121. Bound missing grades and replay 120 only on earlier fixtures."""
from hashlib import sha256
import json

import pandas as pd

from run_closing_transfer import ROOT, TARGETS, archive_inputs, universes
from run_outcome_evidence import audited
from ullebets_v2.ev_model.earlier_season import settle_history, summarize
from ullebets_v2.ev_model.grade_bounds import summarize as bounds
from ullebets_v2.ev_model.price_coherence import compare_closes, select, settle
from ullebets_v2.ev_model.team_memory import earlier

SOURCE = ROOT / "data/v2/research_120"
FOLDER = ROOT / "data/v2/research_121"
PINS = {
    "cornerKicks_1ST": "940e86425e971901d47ffd64492005b664da7c0a47108c263eb1eb26822f32fd",
    "cornerKicks_2ND": "3bb0073e0c18cdab1cdf526823ddd3caa7f921cb2b262c3d93858f3fb19e4cef",
    "cornerKicks_ALL": "46c3b6942cb447ba4c14cf7f0a1d4783f0f61e538129380761adcc085e77d668",
    "shotsOnGoal_ALL": "00dc08308b1ce78b64933d3f76fbafaa1afd45d9860622e41876332d9af83114",
    "totalShots_ALL": "d667bfa1cb62cfe338a3adb976ecbb00785ca9a8a4103755eea70d8a94145d99",
}


def pinned_predictions(name):
    path = SOURCE / f"{name}_predictions.parquet"
    if sha256(path.read_bytes()).hexdigest() != PINS[name]:
        raise ValueError("Unverified 120 predictions")
    return pd.read_parquet(path)


def sensitivity(name, source, status):
    frame = pinned_predictions(name)
    closes = pd.DataFrame(source["closes"])
    choices = compare_closes(select(frame), closes, source["until"])
    result = bounds(frame, choices, status)
    control = select(frame.assign(candidate=frame.control))
    graded = settle(control, closes, source["until"])
    result["control"] = dict(choices=len(control), graded=len(graded), roi=graded.profit.mean(),
                             shared=len(set(control.key) & set(choices.key)))
    return result


def main():
    FOLDER.mkdir(exist_ok=True)
    full, status = audited()
    excluded = {p["match_key"] for p in full["prices"]}
    prices, counts = archive_inputs()
    results = {}
    for stat, period, source, history, quotes, _ in universes(prices):
        name = f"{stat}_{period}"
        live = sensitivity(name, source, status)
        old = counts[(counts.stat == stat) & (counts.period == period)]
        scored, seed = earlier(history, old, excluded | set(quotes.match_key))
        picks = {model: settle_history(scored, seed, model) for model in ("control", "candidate")}
        archive = summarize(scored, picks, comparisons=len(TARGETS))
        results[name] = dict(bounds=live, earlier=archive, seed=len(seed))
        for label, rows in (("predictions", scored), *picks.items()):
            rows.to_parquet(FOLDER / f"{name}_{label}.parquet", index=False)
        print(name, len(scored), archive["candidate"]["roi"], live["roi_bounds"], flush=True)
    report = json.dumps(dict(inputs=PINS, results=results), indent=2, allow_nan=False)
    (FOLDER / "report.json").write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
