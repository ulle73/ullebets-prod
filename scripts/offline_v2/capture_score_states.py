"""Capture historic shot timing and score changes without player data."""
from collections import defaultdict
import gzip
from hashlib import sha256
import json

from run_price_coherence import CUTOFF, ROOT
from strength_data import START, teams
from ullebets_v2.config import V2Config
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database

FOLDER = ROOT / "data/v2/research_086"
SHOT = ("isHome", "shotType", "time", "addedTime", "timeSeconds", "goalType")
EVENT = ("incidentType", "incidentClass", "text", "time", "homeScore", "awayScore", "isHome")


def strip(rows, fields):
    if isinstance(rows, dict):
        rows = rows["shotmap" if fields == SHOT else "incidents"]
    if not isinstance(rows, list):
        raise ValueError("Unexpected event layout")
    return [{k: r.get(k) for k in fields} for r in rows if isinstance(r, dict)
            and (fields == SHOT or r.get("incidentType") in ("goal", "period", "card"))]


def local():
    for path in sorted((ROOT / "data/teamstats").glob("*match_stats.json")):
        if path.stat().st_mtime >= START.timestamp():
            raise ValueError(f"Unknown availability for {path.name}")
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
        rows = raw.get("full", []) if isinstance(raw, dict) else raw
        for r in rows:
            if not isinstance(r, dict) or not r.get("shotmap") or not r.get("incidents"):
                continue
            if not r.get("homeTeamId") or not r.get("awayTeamId"):
                continue
            yield dict(match_key=f"sofascore:{r['matchId']}", home=str(r['homeTeamId']),
                       away=str(r['awayTeamId']), start=int(r['timestamp']),
                       available=START.timestamp(), source="local",
                       score=[r.get("homeScore"), r.get("awayScore")],
                       shots=strip(r["shotmap"], SHOT), events=strip(r["incidents"], EVENT))


def live(db):
    query = {"fetched_at": {"$lt": CUTOFF}}
    eligible = []
    skipped = 0
    for r in db.match_results_canonical.find(query):
        if not r.get("start_time") or r["fetched_at"] < r["start_time"]:
            skipped += 1
            continue
        eligible.append(r)
    print("Results with missing kickoff or premature receipt", skipped, flush=True)
    raw = defaultdict(dict)
    for name, fields, key in [("raw_incidents", EVENT, "events"), ("raw_shotmaps", SHOT, "shots")]:
        projection = {"match_key": 1, "fetched_at": 1, "payload": 1, "_id": 0}
        for row in db[name].find(query, projection):
            if isinstance(row.get("payload"), list) and row["payload"]:
                group = raw[row["match_key"], row["fetched_at"]]
                projected = strip(row["payload"], fields)
                if group.setdefault(key, projected) != projected:
                    group["conflict"] = True
    for r in eligible:
        match = r["match_key"]
        payload = raw.get((match, r["fetched_at"]), {})
        if payload.get("conflict") or not payload.get("events") or not payload.get("shots"):
            continue
        home, away = teams(r)
        start = r["start_time"].timestamp()
        yield dict(match_key=match, start=start, home=home, away=away,
                   available=max(start + 10800, r["fetched_at"].timestamp(), START.timestamp()),
                   source="v2", score=[r.get("home_score"), r.get("away_score")], **payload)


def main():
    FOLDER.mkdir(parents=True, exist_ok=True)
    file = FOLDER / "events-v2.json.gz"
    if file.exists():
        raise FileExistsError("Use the existing pinned event capture")
    rows = list(local())
    print("Local", len(rows), flush=True)
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    try:
        rows.extend(live(db))
    finally:
        db.client.close()
    content = json.dumps(rows, sort_keys=True, allow_nan=False).encode()
    temp = file.with_suffix(".partial")
    temp.write_bytes(gzip.compress(content, mtime=0))
    temp.rename(file)
    print("Total", len(rows), "content digest", sha256(content).hexdigest())


if __name__ == "__main__":
    main()
