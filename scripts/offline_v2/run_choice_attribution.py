"""109. Verify and compare candidate and additive-control decisions."""
from hashlib import sha256
import json

import pandas as pd

from run_history_gap import ORIGINAL, PIN
from run_price_coherence import CUTOFF
from ullebets_v2.ev_model.choice_attribution import choices, summarize

FOLDER = ORIGINAL.parent / "research_109"
PINS = dict(predictions=PIN, priced="ba3fbe11ae59b7377d0060f0ca756596798db3c8bbe0ff3b26c3f64de418df8e",
            settled="8a69a8ade11bc27f66990e96a945f3894c89c85c7c6cd2f81eb70ec5ff9c1838")


def pinned(name):
    path = ORIGINAL / f"{name}.parquet"
    if sha256(path.read_bytes()).hexdigest() != PINS[name]:
        raise ValueError(f"Unverified {name}")
    return pd.read_parquet(path)


def main():
    panel = choices(pinned("predictions"), CUTOFF.timestamp())
    picks = panel[panel.candidate_key.notna()]
    for name in ("priced", "settled"):
        cols = ["key", "side", "taken"] + (["profit"] if name == "settled" else [])
        part = picks[picks.graded] if name == "settled" else picks
        actual = part[["candidate_" + k for k in cols]].set_axis(cols, axis=1)
        pd.testing.assert_frame_equal(actual.sort_values("key").reset_index(drop=True),
                                      pinned(name)[cols].sort_values("key").reset_index(drop=True),
                                      check_exact=True)
    results = {stat: summarize(g) for stat, g in panel.groupby("stat")}
    report = json.dumps(dict(pins=PINS, results=results), allow_nan=False, indent=2)
    FOLDER.mkdir(exist_ok=True)
    panel.to_parquet(FOLDER / "choices.parquet", index=False)
    (FOLDER / "report.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
