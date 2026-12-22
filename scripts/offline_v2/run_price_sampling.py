"""116. Compare observation timing while preserving every 115 choice."""
from hashlib import sha256
import json

import pandas as pd

from run_outcome_evidence import SOURCE, inputs
from run_price_coherence import ROOT
from ullebets_v2.ev_model.price_coherence import compare_closes, select
from ullebets_v2.ev_model.price_sampling import attribution, classify, opening_summary

PRIOR = ROOT / "data/v2/research_115"
FOLDER = ROOT / "data/v2/research_116"
LATER = "3c5e3f9985b236f873bbcb05f95b810b960b4b766cf2e4c309f1b7e2b3a9549a"
EARLIER = "90e505f6eb5d3215719870fdcf8a9f5a81639bef938cfa76c0f535243b07992e"


def read(folder, digest):
    path = folder / "predictions.parquet"
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Unverified predictions")
    return pd.read_parquet(path)


def main():
    data, _ = inputs(SOURCE)
    previous = read(PRIOR / "early", EARLIER)
    previous = classify(previous, previous)
    if not previous["sample"].eq("opening").all():
        raise ValueError("Unexpected later decision in 113 archive")
    frame = read(PRIOR, LATER)
    fixed = compare_closes(select(frame), pd.DataFrame(data["closes"]), data["until"])
    tagged = classify(frame, pd.DataFrame(data["prices"]))
    choices = fixed.merge(tagged[["key", "sample"]], on="key", validate="one_to_one", how="left")
    if choices["sample"].isna().any():
        raise ValueError("Lost selection")
    metrics = {stat: dict(earlier=opening_summary(previous[previous.stat == stat]),
                          later=opening_summary(group), choices=attribution(choices[choices.stat == stat]))
               for stat, group in tagged.groupby("stat")}
    report = json.dumps(dict(universe=SOURCE, earlier=EARLIER, later=LATER, results=metrics),
                        indent=2, allow_nan=False)
    FOLDER.mkdir(exist_ok=True)
    (FOLDER / "report.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
