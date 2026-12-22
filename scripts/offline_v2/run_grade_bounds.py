"""114. Identification bounds for 112, independent of unknown outcomes."""
from hashlib import sha256
import json

import pandas as pd

from run_outcome_evidence import audited
from run_price_coherence import ROOT
from ullebets_v2.ev_model.grade_bounds import summarize
from ullebets_v2.ev_model.price_coherence import compare_closes, select

SOURCE = ROOT / "data/v2/research_112"
PIN = "376e4c0f3667972633a0d6eb83c88678ffc42754be4fc331e726b0c99bfdaf9a"
FOLDER = SOURCE.parent / "research_114"


def main():
    path = SOURCE / "predictions.parquet"
    if sha256(path.read_bytes()).hexdigest() != PIN:
        raise ValueError("Unverified 112 input")
    frame = pd.read_parquet(path)
    data, status = audited()
    picks = compare_closes(select(frame), pd.DataFrame(data["closes"]), data["until"])
    metrics = {stat: summarize(batch, picks[picks.stat == stat], status) for stat, batch in frame.groupby("stat")}
    report = json.dumps(dict(input=PIN, results=metrics), indent=2, allow_nan=False)
    FOLDER.mkdir(exist_ok=True)
    (FOLDER / "report.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
