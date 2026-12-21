"""Read-only, point-in-time inputs for experiment 080."""
from collections import Counter, defaultdict
from datetime import datetime, UTC, timedelta
from hashlib import sha256
import json
import math
from pathlib import Path

import duckdb
import joblib

from ullebets_v2.ev_model.adaptive import BASE
from ullebets_v2.ev_model.domain import extract_categorical_training_domain
from ullebets_v2.ev_model.forward_scores import audit_forward_score_docs
from ullebets_v2.ev_model.market import fair_over_probability
from ullebets_v2.ev_model.team_strength import STATS
from ullebets_v2.formula_journal.materialize import annotate_score_domain
from ullebets_v2.settlement.common import normalize_scope, result_is_finished

START = datetime(2026, 7, 1, tzinfo=UTC)
ARCHIVE = {
    "matches": "25db65cfcac0b199297bd5543dc229e02df57fb1977fc8fd6dd30f06b8f5ab6f",
    "team_stats_long": "64f6cf8c7113897486f1f120f7a25050fc474f049258f9422d2afb8096fc61e9",
}


def archive_counts(root: Path, *, include_halves=False, all_periods=False):
    # Reject rebuilt files. A newer archive cannot inherit this availability date.
    with duckdb.connect() as conn:
        for name, digest in ARCHIVE.items():
            path = root / "data/derived/offline_v1/normalized" / f"{name}.parquet"
            if sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Unverified historical input: {name}")
            conn.read_parquet(str(path)).create_view(name)
        return conn.sql("""
            WITH teams AS (
              SELECT DISTINCT match_id, kickoff_ts, home_team_id, away_team_id
              FROM matches WHERE has_statistics AND home_team_id IS NOT NULL
              AND away_team_id IS NOT NULL AND home_team_id <> away_team_id
            )
            SELECT 'sofascore:' || s.match_id AS match_key, s.kickoff_ts AS start,
                   t.home_team_id AS home, t.away_team_id AS away,
                   CASE WHEN stat_item_key = 'totalShotsOnGoal' THEN 'totalShots'
                        ELSE stat_item_key END AS stat,
                   team_value AS h, opponent_value AS a, period
            FROM team_stats_long s JOIN teams t USING (match_id, kickoff_ts)
            WHERE (period='ALL' OR (period IN ('1ST','2ND') AND
                  ($2 OR ($1 AND stat_item_key='cornerKicks'))))
              AND team_role = 'home'
              AND stat_item_key IN ('cornerKicks', 'shotsOnGoal', 'totalShotsOnGoal')
              AND NOT EXISTS (SELECT 1 FROM team_stats_long e
                              WHERE e.match_id=s.match_id AND e.period LIKE 'ET%')
            ORDER BY match_key, stat, period
        """, params=[include_halves, all_periods]).df().drop(
            columns=[] if include_halves or all_periods else ["period"]
        ).assign(available=START.timestamp())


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


def quote(row, fixture):
    if row["match_key"] != fixture["match_key"] or row["match_start_time"] != fixture["start_time"]:
        raise ValueError("Mismatched fixture")
    features = row["feature_values"]
    odds, under = row["offered_odds"], features["under_odds"]
    two_sided = row["stat_key"] == "cornerKicks"
    if (under is not None) != two_sided or (two_sided and not math.isfinite(under)):
        return None
    price = fair_over_probability(over_odds=odds, under_odds=under)
    if features["over_odds"] != odds or not math.isclose(price, row["market_side_probability"]):
        raise ValueError("Price mismatch")
    home, away = teams(fixture)
    return dict(match_key=row["match_key"], home=home, away=away,
                observed=row["odds_snapshot_time"].timestamp(),
                start=row["match_start_time"].timestamp(),
                scope=normalize_scope(row["scope"]), stat=row["stat_key"],
                price=price, odds=odds, line=row["line_value"],
                v6=row["predicted_win_probability"], key=row["score_key"])


def read_live(db, root: Path, until: datetime, *, include_offer_details=False,
              corner_halves=False):
    stat_filter = "cornerKicks" if corner_halves else {"$in": list(STATS)}
    periods = ("ALL", "1ST", "2ND") if corner_halves else ("ALL",)
    folder = root / "models/ev" / BASE
    manifest = json.loads((folder / "model_manifest.json").read_text(encoding="utf-8"))
    path = folder / manifest["artifact"]
    digest = sha256(path.read_bytes()).hexdigest()
    if digest != manifest["artifact_sha256"] or manifest["model_id"] != BASE:
        raise ValueError("V6 manifest mismatch")
    domain = extract_categorical_training_domain(joblib.load(path))
    if not domain:
        raise ValueError("Missing domain")
    scores = list(db.ev_model_scores.find({
        "model_id": BASE, "stat_key": stat_filter, "direction": "over",
        "period": {"$in": list(periods)}, "odds_snapshot_time": {"$gte": START},
        "score_created_at": {"$lt": until},
    }, {"_id": 0}))
    audit = audit_forward_score_docs(scores, model_id=BASE)
    if not scores or audit["invalid_scores"]:
        raise ValueError(audit)
    fixture_map = {r["match_key"]: r for r in db.fixtures_canonical.find(
        {"match_key": {"$in": sorted({r["match_key"] for r in scores})}})}
    excluded = Counter()
    prices = []
    for row in scores:
        fixture = fixture_map.get(row["match_key"])
        if row["artifact_sha256"] != digest or row.get("invalid_for_model") is not False:
            raise ValueError("Unexpected V6 score")
        if annotate_score_domain(row, domain)["formula_domain_status"] != "in_domain":
            excluded["domain"] += 1
        elif row["line_value"] <= 0 or row["line_value"] % 1 != 0.5:
            excluded["line"] += 1
        elif not fixture or row["match_start_time"] != fixture["start_time"]:
            excluded["fixture"] += 1
        elif (item := quote(row, fixture)) is not None:
            if corner_halves:
                item["period"] = row["period"]
            if include_offer_details:
                item.update(under=row["feature_values"]["under_odds"], offer=row["offer_key"],
                            created=row["score_created_at"].timestamp())
            prices.append(item)
        else:
            excluded["price_type"] += 1

    results = list(db.match_results_canonical.find({
        "start_time": {"$gte": START}, "fetched_at": {"$lt": until}}))
    stats = list(db.match_stats_canonical.find({
        "match_key": {"$in": [r["match_key"] for r in results]},
        "period": {"$in": list(periods)}, "stat_key": stat_filter}))
    counts = []
    for period in periods:
        rows = (r for r in stats if r["period"] == period)
        for item in live_counts(results, rows):
            if corner_halves:
                item["period"] = period
            counts.append(item)
    return dict(audit=audit, excluded=dict(excluded), prices=prices,
                counts=counts, until=until.timestamp())
