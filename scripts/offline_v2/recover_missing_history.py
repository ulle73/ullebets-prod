"""107. Verify captured missing fixtures. Insert absent history only with a pinned digest."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, UTC
from hashlib import sha256
import os

from bson import BSON
from pymongo import UpdateOne

from capture_missing_history import (
    DATES, FOLDER, LEAGUE, ROOT, STATS, TOURNAMENT, FixtureSourceConfig, V2Config,
    ensure_v2_database, extract_event_league_id, load_dotenv_map, read, scheduled, statistics,
)
from ullebets_v2.enrichment.missing_history import build, final_identity, validate
from ullebets_v2.storage.mongo import get_database
from ullebets_v2.support.loaders import load_support_documents

# Publish the final result only after the raw records, fixture and statistics.
KEYS = {
    "raw_fixtures": ("payload_hash",),
    "raw_results": ("raw_key",),
    "raw_match_statistics": ("raw_key",),
    "fixture_source_links": ("link_key",),
    "fixtures_canonical": ("match_key",),
    "match_stats_canonical": ("match_key", "stat_key", "period", "scope"),
    "match_results_canonical": ("match_key",),
}


def prepare(config):
    support = load_support_documents(leagues_path=config.default_leagues_path(),
                                    league_urls_path=config.default_league_urls_path())
    source = FixtureSourceConfig.from_env({**load_dotenv_map(config.env_file), **os.environ})
    copies = defaultdict(list)
    for day in DATES:
        raw = read(FOLDER / f"{day}.json.gz")
        if raw["url"] != scheduled(day, source):
            raise ValueError("Unexpected schedule URL")
        for event in raw["payload"]["events"]:
            if extract_event_league_id(event) == LEAGUE:
                copies[event["id"]].append((event, dict(raw, name=TOURNAMENT, source_date=day, category_id=34)))
    rows = {name: [] for name in KEYS}
    audit = Counter()
    identities = set()
    for key, group in sorted(copies.items()):
        if not all(event["status"]["type"] == "finished" for event, _ in group):
            audit["not_final"] += 1
            continue
        if len({final_identity(event) for event, _ in group}) != 1:
            raise ValueError(f"Different event copies for {key}")
        event, batch = min(group, key=lambda pair: pair[1]["fetched"])
        day = datetime.fromtimestamp(event["startTimestamp"], UTC).date().isoformat()
        if not DATES[-1] <= day <= "2026-12-19":
            audit["outside"] += 1
            continue
        stats = read(FOLDER / f"{key}.json.gz")
        if stats["url"] != statistics(key, source):
            raise ValueError("Unexpected statistics URL")
        docs = build(event, batch, dict(stats, name=STATS), support)
        fixture, = docs["fixtures_canonical"]
        if fixture["league_id"] != LEAGUE or fixture["identity_key"] in identities:
            raise ValueError("Unexpected league or duplicate fixture")
        identities.add(fixture["identity_key"])
        status = validate(docs)
        audit[status] += 1
        if status != "verified":
            print(key, status)
            continue
        docs["match_results_canonical"] = docs.pop("match_results")
        for name in rows:
            rows[name].extend(docs[name])
    print("Schedule events", sum(map(len, copies.values())), "unique", len(copies), dict(audit))
    if not rows["match_results_canonical"]:
        raise ValueError("No verified results")
    return rows


def identity(name, row):
    return tuple(row[k] for k in KEYS[name])


def missing(db, rows):
    """Allow a retry of an identical partial import, never replace an existing field."""
    matches = [r["match_key"] for r in rows["fixtures_canonical"]]
    pending = {}
    for name, docs in rows.items():
        expected = {identity(name, row): row for row in docs}
        if len(expected) != len(docs):
            raise ValueError(f"Duplicate candidates in {name}")
        query = {"match_key": {"$in": matches}}
        if name == "raw_fixtures":
            query = {"payload_hash": {"$in": [r["payload_hash"] for r in docs]}}
        if name == "fixtures_canonical":
            query = {"$or": [query, {"identity_key": {"$in": [r["identity_key"] for r in docs]}}]}
        for existing in db[name].find(query, {"_id": 0}):
            candidate = expected.pop(identity(name, existing), None)
            if candidate is None or existing != candidate:
                raise ValueError(f"Unexpected historical record in {name}")
        pending[name] = list(expected.values())
    return pending


def insert_missing(config, db, pending):
    explicit = os.environ.get("MONGODB_DB", load_dotenv_map(config.env_file).get("MONGODB_DB"))
    if db.name != ensure_v2_database(config) or explicit != db.name:
        raise ValueError("Wrong target")
    for name, fields in KEYS.items():
        docs = pending[name]
        for offset in range(0, len(docs), 200):
            operations = [UpdateOne({k: r[k] for k in fields}, {"$setOnInsert": r}, upsert=True)
                          for r in docs[offset:offset + 200]]
            db[name].bulk_write(operations, ordered=False)
        print(name, "processed", len(docs), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--insert-digest")
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    rows = prepare(config)
    digest = sha256(BSON.encode(rows)).hexdigest()
    print("Document digest", digest, flush=True)
    if args.insert_digest and args.insert_digest != digest:
        raise ValueError("Unexpected import digest")
    db = get_database(config)
    try:
        pending = missing(db, rows)
        print("Absent", {name: len(docs) for name, docs in pending.items()}, flush=True)
        if args.insert_digest:
            insert_missing(config, db, pending)
            if any(missing(db, rows).values()):
                raise ValueError("Incomplete history write")
            print("Verified", sum(map(len, rows.values())), "documents")
    finally:
        db.client.close()


if __name__ == "__main__":
    main()
