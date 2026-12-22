"""099. Export candidate historical prices without settlement or promotion fields."""
from hashlib import sha256
import json

import duckdb

from run_price_coherence import ROOT, ARCHIVE_HASH
from run_pressure import OLD
from ullebets_v2.ev_model.archive_prices import recover

SNAPSHOTS = "25b21f8e0eeae1ae1bf9395bf44baaa33b20a96e813935fde6f3c03ad619daa7"
FOLDER = ROOT / "data/v2/research_099"


def main():
    source = ROOT / "data/derived/offline_v1/normalized"
    paths = dict(archive=(ROOT / "data/v2/research_089/verified_counts.parquet", OLD),
                 snapshots=(source / "market_snapshots.parquet", SNAPSHOTS),
                 lines=(source / "market_lines.parquet", ARCHIVE_HASH))
    with duckdb.connect() as db:
        for name, (path, digest) in paths.items():
            if sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Unverified {name}")
            db.read_parquet(str(path)).create_view(name)
        prices, audit = recover(db)
    if prices.empty or not (prices.observed < prices.start - 900).all():
        raise ValueError("Missing or late prices")
    FOLDER.mkdir(parents=True, exist_ok=True)
    file = FOLDER / "historical_prices.parquet"
    prices.to_parquet(file, index=False)
    report = dict(audit=audit, digest=sha256(file.read_bytes()).hexdigest(),
                  inputs={k: v[1] for k, v in paths.items()})
    for name, rows in (("all", prices), ("missing_blocks", prices[prices.missing_block])):
        metrics = []
        for (stat, period), group in rows.groupby(["stat_key", "period"]):
            linked = group[group.closing_time.notna()]
            metrics.append(dict(stat=stat, period=period, prices=len(group),
                                matches=group.match_key.nunique(), paired=len(linked),
                                paired_matches=linked.match_key.nunique()))
        report[name] = dict(matches=rows.match_key.nunique(), rows=len(rows), metrics=metrics)
    content = json.dumps(report, indent=2, allow_nan=False)
    (FOLDER / "report.json").write_text(content, encoding="utf-8")
    print(content)


if __name__ == "__main__":
    main()
