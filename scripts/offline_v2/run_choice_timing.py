"""122. Reconcile first observations and later decisions against 120."""
from hashlib import sha256
import json
from pathlib import Path

import duckdb

from run_memory_challenge import PINS, SOURCE


def main():
    for name, pin in PINS.items():
        path = SOURCE / f"{name}_predictions.parquet"
        if sha256(path.read_bytes()).hexdigest() != pin:
            raise ValueError(f"Unverified predictions for {name}")
    results = json.loads((SOURCE / "report.json").read_text())["results"]
    sql = Path(__file__).with_name("choice_timing.sql").read_text()
    rows = duckdb.sql(sql).df()
    groups = rows.groupby(["stat", "period"])
    if {f"{stat}_{period}" for stat, period in groups.groups} != set(PINS):
        raise ValueError("Incomplete market coverage")
    for (stat, period), part in groups:
        metrics = results[f"{stat}_{period}"]
        if (part.choices.sum() != metrics["price_only"]["picks"]
                or (part.choices - part.unknown).sum() != metrics["bets"]
                or part.graded_prices.sum() != metrics["graded"]
                or abs(part.profit.sum() - metrics["roi"] * metrics["bets"]) > 1e-10
                or part.closes.sum() != metrics["price_only"]["official"]
                or part.graded_closes.sum() != metrics["official_closes"]):
            raise ValueError(f"Reconciliation failed for {stat} {period}")
    print(rows.to_string(index=False))


if __name__ == "__main__":
    main()
