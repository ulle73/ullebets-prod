"""Fill missing finished matches in every followed league, with the same checks as 107.

Without --insert-digest nothing is written. Matches that already have a result are never touched.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
import gzip
from hashlib import sha256
import json
import os
import threading
import time

from bson import BSON
from pymongo import UpdateOne

from capture_missing_history import (
    ROOT, STATS, TOURNAMENT, FixtureSourceConfig, V2Config, append_query_params, build_scheduled_match_endpoints,
    canonical_json_hash, default_transport, ensure_v2_database, extract_event_league_id, extract_host,
    load_dotenv_map, read, statistics,
)
from recover_missing_history import KEYS
from ullebets_v2.enrichment.missing_history import build, final_identity, validate
from ullebets_v2.fixtures.live import build_category_plan
from ullebets_v2.jobs.job_runs import build_job_run_finished_update, build_job_run_started_doc
from ullebets_v2.storage.mongo import get_database
from ullebets_v2.support.loaders import load_support_documents

FOLDER = ROOT / "data/v2/history_gap"
RESERVE = 150
PAUSE = .7
WORKERS = 6


class Source:
    """Every key waits its turn and keeps a reserve for the daily jobs."""

    def __init__(self, keys):
        self.lock = threading.Lock()
        self.keys = [dict(value=k, next=0.0, left=None) for k in keys]
        self.calls = 0

    def _take(self):
        with self.lock:
            usable = [k for k in self.keys if k["left"] is None or k["left"] > RESERVE]
            if not usable:
                raise RuntimeError("No request quota left above the reserve")
            key = min(usable, key=lambda k: k["next"])
            wait = max(0.0, key["next"] - time.monotonic())
            key["next"] = max(key["next"], time.monotonic()) + PAUSE
            self.calls += 1
        time.sleep(wait)
        return key

    def capture(self, name, url, field):
        path = FOLDER / f"{name}.json.gz"
        if path.exists():
            record = read(path)
            if record["url"] != url:
                raise ValueError("Source changed")
            return record
        for _ in range(len(self.keys) + 2):
            key = self._take()
            response = default_transport(url, {"x-rapidapi-key": key["value"], "x-rapidapi-host": extract_host(url)}, 15)
            fetched = datetime.now(UTC).isoformat(timespec="milliseconds")
            limits = {k.lower(): v for k, v in response.headers.items()}
            left = str(limits.get("x-ratelimit-requests-remaining", ""))
            if response.status in (401, 403):
                key["left"] = 0
            elif left.isdigit():
                key["left"] = int(left)
            if response.status in (204, 404):
                return None
            if response.status != 200:
                continue
            data = response.data
            if not isinstance(data, dict) or not isinstance(data.get(field), list):
                return None
            record = dict(url=url, fetched=fetched, payload=data, digest=canonical_json_hash(data))
            path.write_bytes(gzip.compress(json.dumps(record, allow_nan=False).encode(), mtime=0))
            return record
        raise RuntimeError(f"No answer for {name}")


def schedule_url(day, category, source):
    endpoint = next(e for e in build_scheduled_match_endpoints(day, category, source) if e["name"] == TOURNAMENT)
    return append_query_params(endpoint["url"], endpoint["query"])


def captured_matches(source, config, support, days, leagues):
    """One schedule per country and day, then statistics for every finished match without a result."""
    plan = [(p["category_id"], set(p["league_ids"]) & leagues) for p in build_category_plan(support)]
    jobs = [(day, category, ids) for day in days for category, ids in plan if ids]
    copies = defaultdict(list)

    def schedule(job):
        day, category, _ = job
        return source.capture(f"schedule-{category}-{day}", schedule_url(day, category, config), "events")

    with ThreadPoolExecutor(WORKERS) as pool:
        for (day, category, ids), record in zip(jobs, pool.map(schedule, jobs)):
            for event in (record or {"payload": {"events": []}})["payload"]["events"]:
                if extract_event_league_id(event) in ids:
                    copies[event["id"]].append((event, dict(record, name=TOURNAMENT, source_date=day, category_id=category)))
    return copies


def prepare(copies, done, source, config, support, limit):
    audit, rejected, documents, wanted = Counter(), [], [], []
    for match, group in sorted(copies.items()):
        status = {(e.get("status") or {}).get("type") for e, _ in group}
        if f"sofascore:{match}" in done:
            audit["already_complete"] += 1
        elif status != {"finished"}:
            audit["not_finished"] += 1
        else:
            wanted.append((match, *min(group, key=lambda pair: pair[1]["fetched"])))
    wanted = wanted[:limit]
    with ThreadPoolExecutor(WORKERS) as pool:
        receipts = list(pool.map(lambda w: source.capture(str(w[0]), statistics(w[0], config), "statistics"), wanted))
    for (match, event, batch), stats in zip(wanted, receipts):
        try:
            if stats is None:
                raise ValueError("no statistics at the source")
            if len({final_identity(e) for e, _ in copies[match]}) != 1:
                raise ValueError("different copies")
            docs = build(event, batch, dict(stats, name=STATS), support)
            status = validate(docs)
            if status != "verified":
                raise ValueError(status)
        except (ValueError, KeyError, TypeError) as error:
            audit["rejected"] += 1
            rejected.append((match, event["homeTeam"]["name"], event["awayTeam"]["name"], repr(error)))
            continue
        audit["verified"] += 1
        docs["match_results_canonical"] = docs.pop("match_results")
        documents.append({name: docs[name] for name in KEYS})
    return documents, audit, rejected


def check_target(db, documents):
    """The match may exist as a planned fixture. It must be the same teams, and have no earlier receipt."""
    rows = {d["fixtures_canonical"][0]["match_key"]: d["fixtures_canonical"][0] for d in documents}
    where = {"match_key": {"$in": list(rows)}}
    planned, moved = 0, 0
    for old in db["fixtures_canonical"].find({"$or": [where, {"identity_key": {"$in": [r["identity_key"] for r in rows.values()]}}]}):
        new = rows.get(old["match_key"])
        if new is None or any(old[k] != new[k] for k in ("home_team_key", "away_team_key", "league_key")):
            raise ValueError(f"Conflicting fixture {old['match_key']}")
        planned += 1
        moved += old["start_time"].timestamp() != new["start_time"].timestamp()
    for name in ("raw_results", "raw_match_statistics", "match_results_canonical", "match_stats_canonical"):
        if db[name].count_documents(where, limit=1):
            raise ValueError(f"Earlier record in {name}")
    return dict(new=len(rows) - planned, planned_before=planned, new_kickoff_time=moved)


def insert(db, documents):
    # The result is published last, so a stopped run never looks complete.
    for name, fields in KEYS.items():
        docs = [row for d in documents for row in d[name]]
        operator = "$set" if name in ("fixtures_canonical", "fixture_source_links") else "$setOnInsert"
        for offset in range(0, len(docs), 500):
            db[name].bulk_write([UpdateOne({k: r[k] for k in fields}, {operator: r}, upsert=True)
                                 for r in docs[offset:offset + 500]], ordered=False)
        keys = [d["fixtures_canonical"][0]["match_key"] for d in documents]
        if name != "raw_fixtures" and len(db[name].distinct("match_key", {"match_key": {"$in": keys}})) != len(keys):
            raise ValueError(f"Incomplete write in {name}")
        print(name, len(docs), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-date", type=date.fromisoformat, required=True)
    parser.add_argument("--end-date", type=date.fromisoformat, required=True)
    parser.add_argument("--league", type=int, action="append")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--insert-digest")
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    support = load_support_documents(leagues_path=config.default_leagues_path(), league_urls_path=config.default_league_urls_path())
    fixture_source = FixtureSourceConfig.from_env({**load_dotenv_map(config.env_file), **os.environ})
    FOLDER.mkdir(parents=True, exist_ok=True)
    source = Source(fixture_source.rapidapi_keys)
    days = [(args.start_date + timedelta(days=i)).isoformat() for i in range((args.end_date - args.start_date).days + 1)]
    leagues = set(args.league or [l["league_id"] for l in support["leagues"]])
    db = get_database(config)
    try:
        copies = captured_matches(source, fixture_source, support, days, leagues)
        done = set(db["match_results_canonical"].distinct("match_key", {"match_key": {"$in": [f"sofascore:{m}" for m in copies]}}))
        documents, audit, rejected = prepare(copies, done, source, fixture_source, support, args.limit)
        print("Requests", source.calls, dict(audit), flush=True)
        for row in rejected:
            print("Rejected", *row)
        if not documents:
            return
        by_league = Counter(d["fixtures_canonical"][0]["league_name"] for d in documents)
        print(dict(by_league), check_target(db, documents))
        digest = sha256(b"".join(BSON.encode(d) for d in documents)).hexdigest()
        print("Document digest", digest, flush=True)
        if not args.insert_digest:
            return
        if args.insert_digest != digest:
            raise ValueError("Unexpected import digest")
        run = build_job_run_started_doc(job_name="fill_history_gap", source_workflow="manual",
                                        target_window={"start": days[0], "end": days[-1]})
        insert(db, documents)
        run.update(build_job_run_finished_update(status="succeeded", metrics=dict(matches=len(documents), rejected=len(rejected)))["$set"])
        db["job_runs"].insert_one(run)
        print("Stored matches", len(documents))
    finally:
        db.client.close()


if __name__ == "__main__":
    main()
