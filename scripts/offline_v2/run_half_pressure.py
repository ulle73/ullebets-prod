"""093. Learn two separate pre-match half-corner distributions."""
import gzip
from hashlib import sha256
import json

import pandas as pd

from capture_archive_counts import FILE as RAW
from capture_outcome_evidence import FILE as EVIDENCE, ROOT
from run_half_corners import FOLDER as CORNERS, inputs
from run_outcome_evidence import CAPTURE, audited
from run_player_signal import with_labels
from run_pressure import archive_details, live_details
from strength_data import archive_counts
from ullebets_v2.ev_model.archive_integrity import _read_copy, from_sources
from ullebets_v2.ev_model.half_corners import HALVES, simultaneous
from ullebets_v2.ev_model.pressure import features, half_profiles, replay, trees
from ullebets_v2.ev_model.price_coherence import compare_closes, evaluate, select, settle

FOLDER = ROOT / "data/v2/research_093"
QUOTES = "f52fc12426fbc5d7a317c011e7b57f0ecabac5693710671efee89f2a2fe2abbb"
ARCHIVE = "61301da6442b76e3c658203f1df78a73c76f71251b2b64a4a931bd35c3b14394"


def read_pinned(file, digest):
    content = gzip.decompress(file.read_bytes())
    if sha256(content).hexdigest() != digest:
        raise ValueError("Unexpected source capture")
    return json.loads(content)


def verified_half_counts(counts):
    _, status = audited()
    records = read_pinned(EVIDENCE, CAPTURE)["records"]
    rows = []
    for key, result in status.items():
        if result != "verified":
            continue
        r = records[key]
        items = r["evidence"]["raw_match_statistics"][0]["data"]
        values, _ = _read_copy(items)
        for (stat, period), (h, a) in values.items():
            rows.append(dict(match_key=key, start=r["start"], home=r["home"], away=r["away"],
                             available=max(r["start"] + 10800, r["fetched"]), stat=stat, period=period,
                             h=h, a=a))
    frame = pd.DataFrame(rows)
    checked = frame[frame.stat == "cornerKicks"]
    reported = pd.DataFrame([r for r in counts if status.get(r["match_key"]) == "verified"])
    paired = checked.merge(reported, how="outer", indicator=True, validate="one_to_one")
    if len(checked) != len(reported) or not paired._merge.eq("both").all():
        raise ValueError("Unverified half grades")
    return frame, checked


def live_inputs(counts):
    frame, checked = verified_half_counts(counts)
    return half_profiles(frame, live_details()), checked


def main():
    data, _ = inputs(QUOTES, folder=CORNERS, corner_halves=True)
    raw = archive_counts(ROOT, all_periods=True)
    history, _ = from_sources(raw, read_pinned(RAW, ARCHIVE), all_periods=True)
    old = half_profiles(history, archive_details(history))
    recent, labels = live_inputs(data["counts"])
    quotes = simultaneous(pd.DataFrame(data["prices"]))
    closes = pd.DataFrame(data["closes"])
    FOLDER.mkdir(parents=True, exist_ok=True)
    metrics = {}
    for period in HALVES:
        batch = quotes[quotes.period == period].copy()
        scores, n = trees(old[period], recent[period], batch, targets=("cornerKicks",))
        frame = features(batch, scores)
        grades = labels[labels.period == period].drop(columns="period")
        predictions = replay(with_labels(frame, grades.to_dict("records")))
        picks = select(predictions)
        settled = settle(picks, closes, data["until"])
        priced = compare_closes(picks, closes, data["until"])
        early = priced[priced.decision <= priced.start - 900]
        result = evaluate(predictions, settled, data["until"])
        result.update(history=len(old[period]), live=len(recent[period]), training_teams=n,
                      supported=len(frame), picks=len(picks), early=len(early),
                      early_closes=int(early.clv.count()), price_only_closes=int(priced.clv.count()),
                      price_only_clv=priced.clv.mean() if priced.clv.count() else None)
        metrics[period] = result
        for name, rows in (("predictions", predictions), ("settled", settled), ("priced", priced)):
            rows.to_parquet(FOLDER / f"{period}_{name}.parquet", index=False)
    report = json.dumps(dict(input_digest=QUOTES, evidence=CAPTURE, archive=ARCHIVE, results=metrics),
                        indent=2, allow_nan=False)
    (FOLDER / "report.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
