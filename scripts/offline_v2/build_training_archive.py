"""Build data/v2/training from read-only `app` and `ullebets_v2`. Safe to rerun."""
from __future__ import annotations

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from ullebets_v2.config import V2Config
from ullebets_v2.ev_model import training_archive as archive
from ullebets_v2.ev_model.team_strength import STATS
from ullebets_v2.odds.market_evidence import excluded_market
from ullebets_v2.storage.mongo import get_database

FOLDER = ROOT / "data/v2/training"
TEAM = {f"full.{k}": 1 for k in ("matchId", "timestamp", "homeTeamId", "awayTeamId", "savedAt",
                                 "matchDetails.statistics.period", "odds.markets.marketName",
                                 "odds.markets.marketPeriod", "odds.markets.isLive", "odds.markets.choiceGroup",
                                 "odds.markets.choices.name", "odds.markets.choices.initialFractionalValue",
                                 "odds.markets.choices.fractionalValue")}
TEAM.update({f"full.matchDetails.statistics.groups.statisticsItems.{k}": 1
             for k in ("key", "home", "away", "homeValue", "awayValue")})
ODDS = {"matchId": 1, "eventId": 1, "snapshots.type": 1, "snapshots.fetchedAt": 1,
        **{f"snapshots.lines.{k}": 1 for k in ("statKey", "line", "condition", "period", "scope", "odds")}}


def chunks(collection, projection, size):
    """Read by exact ids in parallel, so concurrent inserts cannot shift pages."""
    ids = [row["_id"] for row in collection.find({}, {"_id": 1})]
    parts = [ids[i:i + size] for i in range(0, len(ids), size)]
    with ThreadPoolExecutor(6) as pool:
        for rows in pool.map(lambda part: list(collection.find({"_id": {"$in": part}}, projection)), parts):
            yield from rows


def load(db):
    app = db.client["app"]
    fields = {k: 1 for k in ("match_key", "event_id", "snapshot_key", "stat_key", "period", "scope", "line",
                             "over_odds", "under_odds", "snapshot_time", "invalid_for_model")}
    jobs = {
        "team": lambda: [r for d in chunks(app["teamstats"], TEAM, 25) for r in d.get("full") or [] if isinstance(r, dict)],
        "legacy": lambda: list(chunks(app["unibet-backtest"], ODDS, 60)),
        "results": lambda: list(db["match_results_canonical"].find({})),
        "teams": lambda: list(db["support_teams"].find({}, {"team_id": 1, "league_key": 1})),
        **{f"stats:{s}": lambda s=s: list(db["match_stats_canonical"].find({"stat_key": s})) for s in STATS},
        **{f"odds:{s}": lambda s=s: list(db["market_snapshots"].find({"stat_key": s}, fields, batch_size=5000)) for s in STATS},
    }
    with ThreadPoolExecutor(4) as pool:
        futures = {name: pool.submit(job) for name, job in jobs.items()}
        return {name: future.result() for name, future in futures.items()}


def build(data):
    legacy, legacy_audit = archive.legacy_matches(data["team"])
    live, live_audit = archive.v2_matches(data["results"], [r for s in STATS for r in data[f"stats:{s}"]])
    matches, conflicts = archive.combine_matches(legacy, live)
    leagues = defaultdict(set)
    for row in data["teams"]:
        leagues[str(row["team_id"])].add(row["league_key"])
    old, old_audit = archive.legacy_prices(data["legacy"])
    new, new_audit = archive.v2_prices([r for s in STATS for r in data[f"odds:{s}"]], excluded_market)
    prices, price_audit = archive.price_frame(old + new, matches)
    tables = {"counts": archive.count_frame(matches, leagues), "prices": prices,
              "reference_corners": archive.reference_corners(data["team"], matches)}
    audit = dict(app_matches=legacy_audit, v2_matches=live_audit, source_conflicts=conflicts,
                 app_prices=old_audit, v2_prices=new_audit, prices=price_audit)
    return tables, audit


def save(tables, audit):
    FOLDER.mkdir(parents=True, exist_ok=True)
    report = dict(built_at=datetime.now(UTC).isoformat(), audit=audit, files={},
                  summary=archive.summary(tables["counts"], tables["prices"]))
    for name, table in tables.items():
        temporary = FOLDER / f"{name}.tmp"
        table.to_parquet(temporary, index=False)
        report["files"][name] = dict(rows=len(table), sha256=sha256(temporary.read_bytes()).hexdigest())
    for name in tables:
        os.replace(FOLDER / f"{name}.tmp", FOLDER / f"{name}.parquet")
    (FOLDER / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    return report


def main():
    db = get_database(V2Config.from_env(ROOT))
    try:
        data = load(db)
    finally:
        db.client.close()
    print(json.dumps(save(*build(data)), indent=2))


if __name__ == "__main__":
    main()
