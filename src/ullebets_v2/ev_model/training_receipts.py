"""Exact raw receipts and sample membership for prospective training audits."""
from collections import defaultdict
from datetime import timedelta
import json

from ullebets_v2.enrichment.replay import normalize_stat_key
from ullebets_v2.ev_model import adaptive
from ullebets_v2.ev_model.outcome_evidence import verify_training_match
from ullebets_v2.ev_model.team_strength import STATS
from ullebets_v2.fixtures.replay import canonical_json_hash
from ullebets_v2.settlement.common import normalize_scope, result_is_finished


def stat_items(payload):
    items = []
    blocks = (payload or {}).get("statistics") or []
    for period in blocks:
        for group in period.get("groups", []):
            for item in group.get("statisticsItems", []):
                key = normalize_stat_key(item.get("key"))
                if key in STATS:
                    items.append([key, period.get("period"), item.get("home"), item.get("away"),
                                  item.get("homeValue"), item.get("awayValue")])
    return sorted(items, key=json.dumps)


def teams(row):
    ids = []
    for side in ("home", "away"):
        league, _, team = row[f"{side}_team_key"].partition(":")
        if league != row["league_key"] or not team.isdigit() or int(team) <= 0:
            raise ValueError("Invalid team key")
        ids.append(team)
    if ids[0] == ids[1] or row["match_key"] != f"sofascore:{row['source_match_id']}":
        raise ValueError("Inconsistent match identity")
    return tuple(ids)


def live_counts(results, stats):
    pairs = defaultdict(dict)
    for row in stats:
        key = (row["match_key"], row["stat_key"], *teams(row))
        scope = normalize_scope(row["scope"])
        value = row.get("actual_value")
        if value is not None and pairs[key].setdefault(scope, value) != value:
            raise ValueError("Conflicting final count")
    for result in results:
        start, fetched = result["start_time"], result.get("fetched_at")
        if not result_is_finished(result) or not fetched or fetched < start:
            continue
        home, away = teams(result)
        for stat in STATS:
            counts = pairs[result["match_key"], stat, home, away]
            if not {"home", "away"} <= counts.keys():
                continue
            h, a = counts["home"], counts["away"]
            if counts.get("all", h + a) != h + a:
                raise ValueError("Conflicting match total")
            yield dict(match_key=result["match_key"], start=start.timestamp(),
                       available=max(fetched, start + timedelta(hours=3)).timestamp(),
                       home=home, away=away, stat=stat, h=h, a=a)


SOURCES = ("raw_results", "raw_match_statistics", "raw_incidents")


def extract(kind, payload):
    if kind == "raw_match_statistics":
        return stat_items(payload)
    if kind == "raw_incidents":
        return [{k: item.get(k) for k in ("text", "time", "homeScore", "awayScore", "isLive")}
                for item in payload if isinstance(item, dict) and item.get("incidentType") == "period"]
    event = payload.get("event", payload)
    record = {k: event.get(k) for k in ("id", "status", "homeScore", "awayScore", "startTimestamp")}
    for side in ("home", "away"):
        record[side] = (event.get(side + "Team") or {}).get("id")
    return record


def capture(db, counts, *, cutoff, verbose=True):
    query = {"match_key": {"$in": sorted({row["match_key"] for row in counts})},
             "fetched_at": {"$lt": cutoff}}
    matches = {}
    for result in db.match_results_canonical.find(query):
        home, away = teams(result)
        key = result["match_key"]
        if key in matches:
            raise ValueError("Duplicate canonical result")
        matches[key] = dict(home=home, away=away, start=result["start_time"].timestamp(),
                            fetched=result["fetched_at"].timestamp(),
                            score=[result.get("home_score"), result.get("away_score")],
                            evidence={kind: [] for kind in SOURCES})
    projection = {k: 1 for k in ("match_key", "source_match_id", "payload", "payload_hash", "fetched_at")}
    for kind in SOURCES:
        linked = 0
        for row in db[kind].find(query, projection, batch_size=100):
            key = row["match_key"]
            record = matches.get(key)
            if record is None or record["fetched"] != row["fetched_at"].timestamp():
                continue
            payload = row["payload"]
            record["evidence"][kind].append(dict(
                id=str(row["source_match_id"]), digest=row["payload_hash"],
                valid=canonical_json_hash(payload) == row["payload_hash"],
                data=extract(kind, payload)))
            linked += 1
        if verbose:
            print(kind, linked, flush=True)
    return matches


def verified_inputs(db, model, inputs):
    status, report = classify_inputs(db, model, inputs)
    return {key for key, reason in status.items() if reason == "verified"}, report


def classify_inputs(db, model, inputs):
    """Keep the per-fixture reasons separate from the persisted fit report."""
    cutoff, version = model["cutoff"], model["version"]
    scores, results, stats, digest, checks = inputs
    groups, evidence = adaptive.training_samples(scores, results, stats, version=version,
                                                  cutoff=cutoff, artifact_sha=digest)
    if (digest != model["artifact_sha256"] or len(groups) != model["matches"]
            or len(evidence) != model["rows"] or adaptive.training_digest(evidence) != model["training_digest"]):
        raise ValueError("Current inputs cannot reproduce frozen training digest")
    labels = defaultdict(list)
    keys = sorted(groups)
    for i in range(0, len(keys), 50):
        batch = set(keys[i:i + 50])
        full = db.match_stats_canonical.find({"match_key": {"$in": sorted(batch)}, "period": "ALL",
                                              "stat_key": {"$in": list(STATS)}})
        for row in live_counts([r for r in results if r["match_key"] in batch], full):
            labels[row["match_key"]].append(row)
    receipts = capture(db, [{"match_key": key} for key in keys], cutoff=cutoff)
    report = defaultdict(lambda: dict(matches=0, rows=0))
    membership = {}
    for key, samples in groups.items():
        status = verify_training_match(key, labels[key], receipts.get(key), samples, evidence)
        membership[key] = status
        report[status]["matches"] += 1
        report[status]["rows"] += len(samples)
    return membership, dict(
        version=version, cutoff=cutoff.isoformat(), digest=model["training_digest"],
        scores=checks["scores"], matches=len(groups), rows=len(evidence), receipts=report,
    )
