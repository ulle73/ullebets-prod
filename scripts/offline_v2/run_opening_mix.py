"""138. League and timing composition of 137 shot openings."""
import json

from run_opening_gap import ROOT, samples
from ullebets_v2.ev_model.opening_mix import fixtures, standardized


def main():
    earlier, first, _, old, recent, _ = samples()
    a, b = fixtures(earlier, old), fixtures(first, recent)
    result = {}
    for era, rows in (("old", a), ("new", b)):
        result[era] = dict(total=len(rows), eligible=int(rows.eligible.sum()), graded=int(rows.gain.count()),
                           eligible_graded=int(rows[rows.eligible].gain.count()),
                           windows=rows.groupby("window").gain.agg(["size", "count"]).to_dict("index"))
    for name in ("league", "window", "both"):
        result[name] = standardized(a, b, ["league", "window"] if name == "both" else [name])
    folder = ROOT / "data/v2/research_138"
    folder.mkdir(exist_ok=True)
    output = json.dumps(result, indent=2, allow_nan=False)
    (folder / "report.json").write_text(output, encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
