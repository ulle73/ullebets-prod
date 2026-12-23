"""125. Refit 120/123 on source-corrected historical V2 decisions only."""
from hashlib import sha256
import json

import pandas as pd
from threadpoolctl import threadpool_limits

from run_closing_transfer import ROOT, TARGETS, archive_inputs, universes
from run_memory_challenge import pinned_predictions
from run_price_coherence import evaluate_choices
from ullebets_v2.ev_model.price_coherence import DAY, select
from ullebets_v2.ev_model.team_memory import calibrate, features, first_balanced
from ullebets_v2.odds.market_evidence import excluded_snapshot_keys

FOLDER = ROOT / "data/v2/research_125"
OPENING = {
    "cornerKicks_ALL": "55d6ba2554d503671a602cd6867a2e59fa1f943dabd45c386155b3bf90fbd761",
    "shotsOnGoal_ALL": "05445f9b05505b884da811304a2552c2284fbb1cda19ede3417184594cf257d3",
}


def eligible(frame):
    snapshot = frame.key.str.split("|", n=1, regex=False).str[1].str.rsplit("|", n=1).str[0]
    if snapshot.isna().any() or not snapshot.str.startswith("sofascore:").all():
        raise ValueError("Invalid snapshot key")
    return frame[~snapshot.isin(excluded_snapshot_keys())].copy()


def changes(current, original):
    def choices(rows):
        return set(zip(rows.key, rows.side))
    before = choices(eligible(select(original)))
    after = choices(select(current))
    return dict(shared=len(before & after), removed=len(before - after), added=len(after - before))


def refit(group, history, old, quotes, source):
    batch = eligible(pinned_predictions(group))
    path = ROOT / f"data/v2/research_123/{group}_predictions.parquet"
    if sha256(path.read_bytes()).hexdigest() != OPENING[group]:
        raise ValueError("Unexpected 123 file")
    original = pd.read_parquet(path)
    expected = eligible(quotes[quotes.created < quotes.start - 900])
    if (set(batch.key) != set(expected.key) or set(old.match_key) & set(batch.match_key)
            or old.available.max() >= batch.day.min()):
        raise ValueError("Invalid archive or decisions")
    # 120's team profiles depend only on previous counts, never earlier
    # quotations. Retain them but discard all fitted probabilities.
    seed = first_balanced(history).reset_index(drop=True)
    prior = features(seed.assign(day=seed.observed // DAY * DAY, key=seed.match_key),
                     old.assign(available=old.start + 10800))
    full = calibrate(batch, prior=prior)
    opening = calibrate(batch, prior=prior, opening_only=True).assign(control=full.candidate)
    clean = dict(source, closes=[c for c in source["closes"]
                                if f"{c['match_key']}|{c['offer']}|T_MINUS_10M" not in excluded_snapshot_keys()])
    results = {}
    for study, rows, baseline in ((120, full, pinned_predictions(group)), (123, opening, original)):
        columns = ["key", "price", "y", "available", "decision", "v6"]
        pd.testing.assert_frame_equal(rows[columns], eligible(baseline)[columns])
        stat = rows.stat.iloc[0]
        priced, settled, summary = evaluate_choices(rows, clean, [stat], comparisons=len(TARGETS))
        results[study] = dict(summary[stat], choices=changes(rows, baseline))
        for name, frame in (("predictions", rows), ("priced", priced), ("settled", settled)):
            frame.to_parquet(FOLDER / f"{group}_{study}_{name}.parquet", index=False)
    return results


def main():
    FOLDER.mkdir(exist_ok=True)
    history, counts = archive_inputs()
    report = {}
    for stat, period, source, train, quotes, _ in universes(history):
        group = f"{stat}_{period}"
        if group not in OPENING:
            continue
        old = counts[(counts.stat == stat) & (counts.period == period)]
        with threadpool_limits(limits=1):
            report[group] = refit(group, train, old, quotes, source)
        print(group, json.dumps(report[group], allow_nan=False), flush=True)
    if set(report) != set(OPENING):
        raise ValueError("Missing comparisons")
    (FOLDER / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
