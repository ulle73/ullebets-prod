"""101. Reprice the original choices at December 2026 corner overround."""
from hashlib import sha256
import json

import pandas as pd

from run_price_coherence import ROOT, CUTOFF
from ullebets_v2.ev_model.margin_stress import stress

DIGESTS = {
    "ALL": "0cae6c5df4e866df6dee78520929aab398e4ea1e23cabf85ca10eba0254829b1",
    "1ST": "5e975e2761d75b3d7d00cb9b7df8328c0991106862db9ce8bdeefee8c22ba2c9",
    "2ND": "7cd9ef30e5c33f929d4bda9c6385c6d2bdbe04f8cc5176e8a83721081c62a6a6",
}
FOLDER = ROOT / "data/v2/research_101"


def main():
    FOLDER.mkdir(parents=True, exist_ok=True)
    results = {}
    for period, digest in DIGESTS.items():
        path = ROOT / f"data/v2/research_100/cornerKicks_{period}_predictions.parquet"
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Unverified predictions")
        frame = pd.read_parquet(path)
        if not (frame.y.notna() == (frame.available < CUTOFF.timestamp())).all():
            raise ValueError("Unreleased labels")
        picks, metrics = stress(frame, "2026-12")
        picks.to_parquet(FOLDER / f"{period}_scenario.parquet", index=False)
        results[period] = metrics
        print(period, {k: v for k, v in metrics.items() if k != "monthly"})
        print([r for r in metrics["monthly"] if r["scope"] == "all"])
    content = json.dumps(dict(input=DIGESTS, results=results), indent=2, allow_nan=False)
    (FOLDER / "report.json").write_text(content, encoding="utf-8")


if __name__ == "__main__":
    main()
