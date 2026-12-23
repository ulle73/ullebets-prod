"""Read-only projections for the broader CLV study. Never write to a database."""

from datetime import datetime, timezone
import json
import os
import sys

from pymongo import MongoClient

from clv_broad import BASE

CUTOFF = datetime(2026, 12, 23, tzinfo=timezone.utc)


def export(collection, query, fields, path):
    if path.exists():
        raise FileExistsError(path)
    projection = dict.fromkeys(fields.split(), 1)
    projection["_id"] = 0
    temp = path.with_suffix(".partial")
    n = 0
    with temp.open("x", encoding="utf8") as out:
        out.write("[")
        for r in collection.find(query, projection, batch_size=500):
            if n:
                out.write(",")
            json.dump(
                r, out, default=lambda t: t.isoformat(), separators=(",", ":"), allow_nan=False
            )
            n += 1
        out.write("]")
    if not n:
        raise ValueError("No matching rows")
    temp.rename(path)
    print(path.name, n, flush=True)


def capture_v2(client):
    db = client["ullebets_v2"]
    BASE.mkdir(parents=True, exist_ok=True)
    from run_price_coherence import inputs

    for num in (81, 82):
        folder = BASE / f"rebuilt_{num}"
        if not (folder / "input.json").exists():
            inputs(None, folder=folder, corner_halves=num == 82)
    if not (BASE / "closing_lines.json").exists():
        export(
            db.closing_lines,
            {
                "closing_is_official": True,
                "closing_quality": "t10",
                "closing_snapshot_time": {"$lt": CUTOFF},
            },
            "match_key event_id offer_key match_start_time closing_snapshot_time closing_is_official "
            "closing_quality closing_snapshot_label closing_over_odds closing_under_odds "
            "eligible_for_promotion_clv",
            BASE / "closing_lines.json",
        )
    query = {
        "match_start_time": {"$lt": CUTOFF},
        "snapshot_time": {"$lt": CUTOFF},
        "source_provider": "kambi",
        "invalid_for_model": False,
    }
    name = "all-v2.json"
    if "--three-checkpoints" in sys.argv:
        query["snapshot_label"] = {"$in": ["T_MINUS_2H", "T_MINUS_30M", "T_MINUS_10M"]}
        name = "market_snapshots.json"
    export(
        db.market_snapshots,
        query,
        "snapshot_key match_key offer_key event_id league_key stat_key scope period line "
        "over_odds under_odds source_provider snapshot_label snapshot_time match_start_time "
        "invalid_for_model raw_payload_hash",
        BASE / name,
    )


if __name__ == "__main__":
    with MongoClient(os.environ["MONGODB_URI"], tz_aware=True) as db_client:
        capture_v2(db_client)
