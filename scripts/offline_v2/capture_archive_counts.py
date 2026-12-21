"""Capture three archived statistic pairs and source consistency evidence."""
from datetime import datetime
import gzip
from hashlib import sha256
import json

from run_team_strength import ROOT
from strength_data import START, archive_counts
from ullebets_v2.config import V2Config
from ullebets_v2.enrichment.replay import normalize_stat_key
from ullebets_v2.ev_model.team_strength import STATS
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database

FOLDER = ROOT / "data/v2/research_089"
FILE = FOLDER / "raw_counts.json.gz"


def compact(row, source):
    items = []
    blocks = (row.get("matchDetails") or {}).get("statistics") or []
    for period in blocks:
        for group in period.get("groups", []):
            for item in group.get("statisticsItems", []):
                key = normalize_stat_key(item.get("key"))
                if key in STATS:
                    items.append([key, period.get("period"), item.get("home"), item.get("away"),
                                  item.get("homeValue"), item.get("awayValue")])
    return dict(match_key=f"sofascore:{row['matchId']}", home=str(row.get("homeTeamId")),
                away=str(row.get("awayTeamId")), start=row.get("timestamp"), source=source,
                items=sorted(items, key=json.dumps))


def local(ids):
    for path in sorted((ROOT / "data/teamstats").glob("*match_stats.json")):
        if path.stat().st_mtime >= START.timestamp():
            raise ValueError(f"Unknown availability for {path.name}")
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
        rows = raw.get("full", raw.get("matches", [])) if isinstance(raw, dict) else raw
        for row in rows:
            if isinstance(row, dict) and str(row.get("matchId")) in ids:
                yield compact(row, path.name)


def reference(ids):
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    try:
        # The reference collection is read-only. Project only the primary counts.
        fields = ["matchId", "timestamp", "homeTeamId", "awayTeamId", "savedAt"]
        projection = {f"full.{k}": 1 for k in fields}
        projection.update({"_id": 0, "full.matchDetails.statistics.period": 1})
        for key in ["key", "home", "away", "homeValue", "awayValue"]:
            projection["full.matchDetails.statistics.groups.statisticsItems." + key] = 1
        query = {"full.timestamp": {"$lt": int(START.timestamp())}}
        cursor = db.client["app"]["teamstats"].find(query, projection, batch_size=25)
        for doc in cursor:
            for row in doc.get("full", []):
                if str(row.get("matchId")) not in ids or not row.get("savedAt"):
                    continue
                saved = datetime.fromisoformat(row["savedAt"])
                if saved.tzinfo and row["timestamp"] + 10800 <= saved.timestamp() < START.timestamp():
                    yield compact(row, "mongo")
    finally:
        db.client.close()


def main():
    FOLDER.mkdir(parents=True, exist_ok=True)
    if FILE.exists():
        raise FileExistsError("Use the existing pinned source capture")
    ids = {key.split(":")[1] for key in archive_counts(ROOT).match_key}
    rows = list(local(ids))
    print("Local records", len(rows), flush=True)
    rows.extend(reference(ids))
    data = json.dumps(sorted(rows, key=json.dumps), sort_keys=True, allow_nan=False).encode()
    with FILE.open("xb") as file:
        file.write(gzip.compress(data, mtime=0))
    print("Total records", len(rows), sha256(data).hexdigest())


if __name__ == "__main__":
    main()
