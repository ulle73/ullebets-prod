"""Capture audited price triples and run the offline 081 comparison."""
from datetime import datetime, UTC
from hashlib import sha256
import argparse
import json
from pathlib import Path
import sys

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from strength_data import START, STATS, read_live
from ullebets_v2.ev_model.price_coherence import compare_closes, evaluate, replay, select, settle, triples
from ullebets_v2.config import V2Config
from ullebets_v2.odds.interval_evidence import excluded_snapshot_keys
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database

CUTOFF = datetime(2026, 12, 21, 20, 10, tzinfo=UTC)
FOLDER = ROOT / "data/v2/research_081"
ARCHIVE_HASH = "0ff45e71f61625996c7f463b2c67af616f8eabae82cda5753a71559327775e07"


def evaluate_choices(predictions, data, targets, *, comparisons=len(STATS)):
    """Keep grade-independent CLV coverage separate from settled performance."""
    picks = select(predictions)
    closes = pd.DataFrame(data["closes"])
    settled = settle(picks, closes, data["until"])
    priced = compare_closes(picks, closes, data["until"])
    metrics = {stat: evaluate(predictions[predictions.stat == stat], settled[settled.stat == stat],
                              data["until"], comparisons=comparisons) for stat in targets}
    for stat, group in priced.groupby("stat"):
        early = group[group.start - group.decision >= 900]
        metrics[stat]["price_only"] = dict(
            picks=len(group), official=int(group.clv.count()), early=len(early),
            early_official=int(early.clv.count()),
            mean_clv=group.clv.mean() if group.clv.count() else None)
    return priced, settled, metrics


def capture(*, corner_halves=False):
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    try:
        data = read_live(db, ROOT, CUTOFF, include_offer_details=True, corner_halves=corner_halves)
        keys = sorted({row["match_key"] for row in data["prices"]})
        closes = db.closing_lines.find({
            "match_key": {"$in": keys},
            "stat_key": "cornerKicks" if corner_halves else {"$in": list(STATS)},
            "period": {"$in": ["1ST", "2ND"]} if corner_halves else "ALL",
            "closing_is_official": True, "closing_quality": "t10",
            "closing_snapshot_label": "T_MINUS_10M", "closing_snapshot_time": {"$lt": CUTOFF},
        }, {"_id": 0, "price_history": 0})
        data["closes"] = [
            dict(offer=c["offer_key"], match_key=c["match_key"], stat=c["stat_key"],
                 line=float(c["line"]), scope="all" if c["scope"] == "total" else c["scope"],
                 start=c["match_start_time"].timestamp(), close_time=c["closing_snapshot_time"].timestamp(),
                 close_over=c.get("closing_over_odds"), close_under=c.get("closing_under_odds"))
            for c in closes if c.get("eligible_for_promotion_clv", True) is True
            and f"{c['match_key']}|{c['offer_key']}|T_MINUS_10M" not in excluded_snapshot_keys()
        ]
        return data
    finally:
        db.client.close()


def inputs(reuse, *, folder=FOLDER, corner_halves=False):
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / "input.json"
    if reuse:
        content = file.read_bytes()
        if sha256(content).hexdigest() != reuse:
            raise ValueError("Snapshot hash mismatch")
        data = json.loads(content)
    else:
        if file.exists():
            raise FileExistsError("Use --reuse-sha256 to verify existing capture")
        data = capture(corner_halves=corner_halves)
        content = json.dumps(data, sort_keys=True, allow_nan=False).encode()
        with file.open("xb") as out:
            out.write(content)
    if (data["until"] != CUTOFF.timestamp() or data["audit"]["invalid_scores"]
            or data["audit"]["scores"] != len(data["prices"]) + sum(data["excluded"].values())):
        raise ValueError("Invalid cached audit")
    return data, sha256(content).hexdigest()


def archive_lines():
    path = ROOT / "data/derived/offline_v1/normalized/market_lines.parquet"
    if sha256(path.read_bytes()).hexdigest() != ARCHIVE_HASH:
        raise ValueError("Unverified archive")
    with duckdb.connect() as db:
        db.read_parquet(str(path)).create_view("lines")
        # Collapse exact duplicates. Require the price pair from the same
        # event and timestamp. Remove ambiguous lines before balancing.
        old = db.sql("""
            SELECT 'sofascore:' || resolved_teamstats_match_id AS match_key,
                   stat_key AS stat, kickoff_ts AS start,
                   epoch(cast(latest_snapshot_fetched_at AS TIMESTAMP)) AS observed,
                   CASE scope WHEN 'total' THEN 'all' ELSE scope END AS scope,
                   line_value AS line, min(teamstats_actual_value) AS actual,
                   min(latest_snapshot_odds_decimal) FILTER (WHERE direction='over') AS odds,
                   min(latest_snapshot_odds_decimal) FILTER (WHERE direction='under') AS under
            FROM lines
            WHERE period='ALL' AND is_primary_target AND has_latest_prematch_snapshot
              AND has_authoritative_teamstats_outcome AND match_mapping_method='exact_match_id'
              AND stat_key IN ('cornerKicks', 'shotsOnGoal', 'totalShots')
              AND league_name IN ('A-League', 'A-League Men', 'Ligue 1', 'Bundesliga',
                                  'Serie A', 'Premier League', 'LaLiga', 'La Liga')
              AND line_value>0 AND line_value % 1=0.5
            GROUP BY 1,2,3,4,5,6
            HAVING count(DISTINCT event_id)=1 AND count(DISTINCT teamstats_actual_value)=1
              AND count(DISTINCT latest_snapshot_odds_decimal) FILTER (WHERE direction='over')=1
              AND count(DISTINCT latest_snapshot_odds_decimal) FILTER (WHERE direction='under')
                = CASE stat_key WHEN 'cornerKicks' THEN 1 ELSE 0 END
        """).df()
    if not (old.start + 10800 < START.timestamp()).all():
        raise ValueError("Archive availability mismatch")
    return old.assign(y=(old.actual > old.line).astype(int), available=START.timestamp())


def training_archive():
    frame = triples(archive_lines())
    totals = frame.pivot(index=["match_key", "stat", "observed"], columns="scope", values="actual")
    if not (totals.home + totals.away == totals["all"]).all():
        raise ValueError("Inconsistent historical total")
    return frame


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse-sha256")
    args = parser.parse_args()
    data, digest = inputs(args.reuse_sha256)
    print("Capture", digest, flush=True)
    archive = training_archive()
    quotes = pd.DataFrame(data["prices"])
    frame = replay(archive, quotes, pd.DataFrame(data["counts"]))
    selections = select(frame)
    settled = settle(selections, pd.DataFrame(data["closes"]), data["until"])
    report = dict(input_digest=digest, cutoff=CUTOFF.isoformat(), audit=data["audit"],
                  excluded=data["excluded"], eligible=len(quotes), statistics={})
    for stat in STATS:
        old = archive[archive.stat == stat]
        result = evaluate(frame[frame.stat == stat], settled[settled.stat == stat], data["until"])
        report["statistics"][stat] = dict(archive_matches=old.match_key.nunique(),
                                           archive_prices=len(old), **result)
    output = json.dumps(report, indent=2, allow_nan=False)
    frame.to_parquet(FOLDER / "predictions.parquet", index=False)
    settled.to_parquet(FOLDER / "settled.parquet", index=False)
    (FOLDER / "report.json").write_text(output, encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
