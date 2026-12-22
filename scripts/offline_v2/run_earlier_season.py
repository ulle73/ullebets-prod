"""113. Replay the fixed methods on earlier, disjoint V1 fixtures."""
import json

from run_closing_transfer import HISTORY, ROOT, archive
from run_outcome_evidence import SOURCE, inputs
from run_pressure import OLD, archive as statistics
from ullebets_v2.ev_model.earlier_season import predict_history, settle_history, summarize
from ullebets_v2.ev_model.style_matchup import ADDITIONAL

FOLDER = ROOT / "data/v2/research_113"


def main():
    previously_used, _ = inputs(SOURCE)
    excluded = {p["match_key"] for p in previously_used["prices"]}
    history = statistics(extra_fields=ADDITIONAL)
    scored, seed, audit = predict_history(history, archive(), excluded)
    picks = {name: settle_history(scored, seed, name) for name in ("control", "candidate")}
    results = {stat: summarize(batch, picks) for stat, batch in scored.groupby("stat")}
    report = json.dumps(dict(prices=HISTORY, archive=OLD, excluded=SOURCE, audit=audit, results=results),
                        indent=2, allow_nan=False)
    FOLDER.mkdir(exist_ok=True)
    scored.to_parquet(FOLDER / "predictions.parquet", index=False)
    for name, rows in picks.items():
        rows.to_parquet(FOLDER / f"{name}.parquet", index=False)
    (FOLDER / "report.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
