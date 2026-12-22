"""124. Audit the official coverage of 120 without changing any forecasts."""
import json

from run_closing_transfer import CORNERS, QUOTES, ROOT, inputs
from run_memory_challenge import PINS, SOURCE, pinned_predictions
from run_outcome_evidence import audited
from ullebets_v2.ev_model.closing_coverage import ClosingCoverage
from ullebets_v2.ev_model.price_coherence import select
from ullebets_v2.odds.interval_evidence import excluded_snapshot_keys


def main():
    full, status = audited()
    halves, _ = inputs(QUOTES, folder=CORNERS, corner_halves=True)
    if full["until"] != halves["until"]:
        raise ValueError("Different capture times")
    closes = full["closes"] + halves["closes"]
    coverage = ClosingCoverage(closes, full["until"])
    exclusions = excluded_snapshot_keys()
    clean_closes = [c for c in closes
                    if f"{c['match_key']}|{c['offer']}|T_MINUS_10M" not in exclusions]
    corrected = ClosingCoverage(clean_closes, full["until"])
    print("Source intervals in closing sample", len(closes) - len(clean_closes))
    metrics = json.loads((SOURCE / "report.json").read_text())["results"]
    report = {}
    for name in PINS:
        batch = pinned_predictions(name)
        if not batch.match_key.map(status).eq("verified").equals(batch.y.notna()):
            raise ValueError("Unexpected grade evidence")
        all_prices = coverage.summarize(batch)
        picks = select(batch)
        actions = coverage.summarize(picks, selections=True)
        reference = metrics[name]
        if (actions["earlier"] != reference["price_only"]["picks"]
                or actions["graded"] != reference["bets"]
                or actions["reasons"]["exact"] != reference["price_only"]["official"]
                or actions["graded_reasons"]["exact"] != reference["official_closes"]):
            raise ValueError(f"Unreconciled price links for {name}")
        # Reconcile the original choices first. Never substitute the next bet.
        eligible = ~batch.key.str.split("|", n=1, regex=False).str[1].str.rsplit("|", n=1).str[0].isin(exclusions)
        if batch.loc[~eligible, "y"].notna().any():
            raise ValueError("Graded sample includes interval market")
        report[name] = dict(prices=all_prices, selections=actions,
                            clean_prices=corrected.summarize(batch[eligible]),
                            clean_selections=corrected.summarize(picks.loc[eligible.loc[picks.index]],
                                                                 selections=True))
    folder = ROOT / "data/v2/research_124"
    folder.mkdir(exist_ok=True)
    content = json.dumps(report, indent=2, allow_nan=False)
    (folder / "report.json").write_text(content, encoding="utf-8")
    print(content)


if __name__ == "__main__":
    main()
