"""136. Refit the count model on every result released before today (UTC).

Reads the archive written by scripts/offline_v2/build_training_archive.py. One
immutable model per day.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts/offline_v2")]

import run_count_model as archive
from ullebets_v2.config import V2Config
from ullebets_v2.ev_model import closing_move, count_model as cm, steady_fit
from ullebets_v2.ev_model.count_bet_rules import VERSION
from ullebets_v2.ev_model.team_strength import DAY, STATS
from ullebets_v2.jobs.job_runs import build_job_run_finished_update, build_job_run_started_doc
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.collections import COUNT_MODELS, JOB_RUNS, SUPPORT_TEAMS
from ullebets_v2.storage.mongo import get_database

steady_fit.install()  # at import, so that the worker processes get it too

SETTINGS = ROOT / "models/ev/count_model_v1/settings.json"
SETTINGS_SHA = "02c2ba72e48aea86f65e26fdfad8673de6a28ec1e99618fba0883281265c6e3f"
MINIMUM = 100


def load_settings():
    data = SETTINGS.read_bytes().replace(b"\r\n", b"\n")
    if sha256(data).hexdigest() != SETTINGS_SHA:
        raise ValueError("Frozen count settings changed")
    return json.loads(data)


def released(rows, cutoff):
    return rows[rows.start + cm.RELEASE < cutoff].reset_index(drop=True)


def fit(pool, counts, stages, support, settings, cutoff):
    """Everything a forecast needs, as plain values."""
    counts = released(counts, cutoff)
    stages = {name: released(rows[rows["observed"] < cutoff], cutoff) for name, rows in stages.items()}
    levels = archive.weekly_levels(pool, counts, settings)
    past = archive.corrected(archive.price_forecasts(pool, counts, pd.concat(stages.values()), settings), levels)
    learned = {name: archive.attach(rows, past, settings) for name, rows in stages.items()}
    named = counts[~counts.league.isin(["cup", "other"])]
    model = dict(version=VERSION, cutoff=cutoff, settings_sha256=SETTINGS_SHA, support=support,
                 known=sorted(set(named.home) | set(named.away)), stats={}, closing={})
    moves = closing_move.pairs(learned["first"], learned["last"])
    for s in STATS:
        data = counts[counts.stat == s]
        part = cm.fit(data, cutoff, settings[s]["half_life"], settings[s]["games"])
        weights = {}
        for name, rows in learned.items():
            train = rows[rows.stat == s]
            matches = int(train.match_key.nunique())
            if matches < MINIMUM:
                raise ValueError(f"Only {matches} priced matches for {s} {name}")
            weights[name] = {k: [float(x) for x in v] for k, v in cm.learn_counts(train).items()} | dict(matches=matches)
        model["stats"][s] = dict(
            base=part["base"].tolist(), leagues={k: list(map(float, v)) for k, v in zip(part["league"].index, part["league"].to_numpy())},
            teams={k: list(map(float, v)) for k, v in zip(part["teams"].index, part["teams"].to_numpy())},
            beta=settings[s]["beta"], level=cm.level(levels[s]["model"], cutoff), team_spread=settings[s]["team_spread"],
            total_spread=settings[s]["total_spread"], matches=len(data), stages=weights)
        # The tips against the closing price are a separate track and must never stop the bets.
        part = moves[moves.stat == s]
        if part.match_key.nunique() >= closing_move.MINIMUM:
            model["closing"][s] = closing_move.learn(part)
    return model


def team_leagues(db):
    support = defaultdict(set)
    for row in db[SUPPORT_TEAMS].find({}, {"team_id": 1, "league_key": 1}):
        support[str(row["team_id"])].add(row["league_key"])
    return {k: sorted(v) for k, v in support.items()}


def summary(model):
    return {s: dict(matches=v["matches"], level=round(v["level"], 4),
                    weight={name: round(w["blend"][3], 4) for name, w in v["stages"].items()},
                    priced={name: w["matches"] for name, w in v["stages"].items()},
                    closing=model["closing"].get(s, {}).get("matches", 0)) for s, v in model["stats"].items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    db = get_database(config)
    now = datetime.now(UTC)
    cutoff = now.timestamp() // DAY * DAY
    run = build_job_run_started_doc(job_name="train_count_model", source_workflow="train-count-model.yml", target_window={}, now=now)
    settings = load_settings()
    counts = archive.load_counts()
    if counts.start.max() < cutoff - 14 * DAY:
        raise RuntimeError("Training archive holds no recent matches")
    stages = dict(first=archive.load_prices(first=True), last=archive.load_prices())
    with ProcessPoolExecutor(min(10, os.cpu_count() or 1)) as pool:
        model = fit(pool, counts, stages, team_leagues(db), settings, cutoff)
    model["_id"] = f"{VERSION}:{datetime.fromtimestamp(cutoff, UTC):%Y-%m-%d}"
    model["fitted_at"] = datetime.now(UTC)
    inserted = 0
    if not args.dry_run:
        inserted = int(db[COUNT_MODELS].update_one({"_id": model["_id"]}, {"$setOnInsert": {k: v for k, v in model.items() if k != "_id"}},
                                                   upsert=True).upserted_id is not None)
        run.update(build_job_run_finished_update(status="succeeded", metrics={"inserted": inserted, **summary(model)})["$set"])
        db[JOB_RUNS].insert_one(run)
    print(json.dumps(dict(model=model["_id"], inserted=inserted, dry_run=args.dry_run, stats=summary(model)), indent=2))


if __name__ == "__main__":
    main()
