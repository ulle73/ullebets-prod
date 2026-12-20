"""Lossless per-fixture projections for the formula comparison read API."""
from __future__ import annotations

from collections import defaultdict, namedtuple
from dataclasses import dataclass, field
import math
from typing import Any
import json
import zlib

from ullebets_v2.storage.collections import FORMULA_PERFORMANCE, FORMULA_RESULTS


@dataclass
class _Accumulator:
    formula_id: str | None = None
    formula_label: str | None = None
    formula_family: str | None = None
    observations: int = 0
    shadow_bets: int = 0
    settled: int = 0
    settled_bets: int = 0
    wins: int = 0
    losses: int = 0
    pushes: int = 0
    stake_units: float = 0.0
    pnl_units: float = 0.0
    matches: set[str] = field(default_factory=set)
    settled_bet_matches: set[str] = field(default_factory=set)
    probability_sum: float = 0.0
    probability_count: int = 0
    ev_sum: float = 0.0
    ev_count: int = 0
    brier_sum: float = 0.0
    log_loss_sum: float = 0.0
    calibration_count: int = 0
    official_clv_count: int = 0
    clv_sum: float = 0.0
    beat_closing_count: int = 0

    def add(self, row: _Row) -> None:
        self.observations += 1
        match_key = str(row.match_key or "")
        if match_key:
            self.matches.add(match_key)
        stake = _number(row.stake_units) or 0.0
        pnl = _number(row.pnl_units) or 0.0
        if stake > 0.0:
            self.shadow_bets += 1

        settlement_status = row.settlement_status
        settlement_result = row.settlement_result
        if settlement_status == "settled":
            self.settled += 1
            if stake > 0.0:
                self.settled_bets += 1
                self.stake_units += stake
                self.pnl_units += pnl
                if match_key:
                    self.settled_bet_matches.add(match_key)
                if settlement_result == "win":
                    self.wins += 1
                elif settlement_result == "loss":
                    self.losses += 1
                elif settlement_result == "push":
                    self.pushes += 1

        probability = _number(row.predicted_win_probability)
        if probability is not None and 0.0 <= probability <= 1.0:
            self.probability_sum += probability
            self.probability_count += 1
        expected_roi = _number(row.expected_roi_units)
        if expected_roi is not None:
            self.ev_sum += expected_roi
            self.ev_count += 1
        if (
            row.settlement_valid_for_calibration is True
            and probability is not None
            and settlement_result in {"win", "loss"}
        ):
            outcome = 1.0 if settlement_result == "win" else 0.0
            self.brier_sum += (probability - outcome) ** 2
            clipped = min(max(probability, 1e-12), 1.0 - 1e-12)
            self.log_loss_sum += -(
                outcome * math.log(clipped)
                + (1.0 - outcome) * math.log(1.0 - clipped)
            )
            self.calibration_count += 1
        clv = _number(row.clv_pct)
        if row.official_clv is True and clv is not None:
            self.official_clv_count += 1
            self.clv_sum += clv
            if row.beat_closing_line is True:
                self.beat_closing_count += 1


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


PROJECTION = {
    "valid_for_performance": 1,
    "_id": 0,
    "formula_id": 1,
    "formula_label": 1,
    "formula_family": 1,
    "match_key": 1,
    "league_key": 1,
    "league_name": 1,
    "stat_key": 1,
    "scope": 1,
    "period": 1,
    "direction": 1,
    "snapshot_label": 1,
    "settlement_status": 1,
    "settlement_result": 1,
    "settlement_valid_for_calibration": 1,
    "predicted_win_probability": 1,
    "expected_roi_units": 1,
    "stake_units": 1,
    "pnl_units": 1,
    "official_clv": 1,
    "clv_pct": 1,
    "beat_closing_line": 1,
}

FIELDS = tuple(key for key in PROJECTION if key != "_id")
VERSION = "comparison_v1"


# Decode the fixed-width projection directly. Avoid building a dictionary
# per score and computing each calibration loss a second time for totals.
_Row = namedtuple("_Row", FIELDS)


def accumulate(rows):
    return _aggregate(_Row._make(row.get(k) for k in FIELDS) for row in rows)


def _aggregate(rows):
    groups: dict[str, _Accumulator] = {}
    formulas, leagues = defaultdict(int), defaultdict(int)
    families, stats, scopes = defaultdict(int), defaultdict(int), defaultdict(int)
    periods, directions, checkpoints = defaultdict(int), defaultdict(int), defaultdict(int)
    for row in rows:
        ident = row.formula_id or "unknown"
        label = row.formula_label or ident
        group = groups.get(ident)
        if group is None:
            group = groups[ident] = _Accumulator(ident, label, row.formula_family or "unknown")
        group.add(row)
        formulas[ident, label] += 1
        leagues[row.league_key or "", row.league_name or row.league_key or ""] += 1
        families[row.formula_family or ""] += 1
        stats[row.stat_key or ""] += 1
        scopes[row.scope or ""] += 1
        periods[row.period or ""] += 1
        directions[row.direction or ""] += 1
        checkpoints[row.snapshot_label or ""] += 1

    overall = _Accumulator()
    for group in groups.values():
        for name in COUNTERS:
            setattr(overall, name, getattr(overall, name) + getattr(group, name))
        overall.matches.update(group.matches)
        overall.settled_bet_matches.update(group.settled_bet_matches)

    def labels(counts):
        return {(value, value): count for value, count in counts.items()}

    return overall, groups, {
        "formulas": dict(formulas), "leagues": dict(leagues),
        "families": labels(families), "stats": labels(stats), "scopes": labels(scopes),
        "periods": labels(periods), "directions": labels(directions), "checkpoints": labels(checkpoints),
    }


# Only unrounded, additive fields can be merged across disjoint matches.
COUNTERS = tuple(key for key, value in vars(_Accumulator()).items()
                 if isinstance(value, (int, float)))


def _summarize(rows):
    _, groups, facets = accumulate(rows)
    return {
        "groups": [[g.formula_id, g.formula_label, g.formula_family,
                    *[getattr(g, k) for k in COUNTERS]] for g in groups.values()],
        "facets": {k: [[*pair, n] for pair, n in values.items()] for k, values in facets.items()},
    }


def _pack(value):
    return zlib.compress(json.dumps(value, separators=(",", ":"), allow_nan=False).encode())


def build_projection(key, rows):
    if not key or any(r["match_key"] != key for r in rows):
        raise ValueError("Formula projection must contain exactly one fixture")
    # Keep one self-contained document per match. A failed refresh never
    # publishes a mixture of old metrics and new filtered results.
    return {
        "_id": f"{VERSION}:{key}", "match_key": key, "version": VERSION,
        "count": len(rows),
        "positive": _pack(_summarize(r for r in rows if r.get("valid_for_performance") is True)),
        "all": _pack(_summarize(rows)),
        "detail": _pack([[row.get(k) for k in FIELDS] for row in rows]),
    }


def publish_projection(database, doc, *, started_at):
    # Never overwrite a fresher settlement with an older rebuild. A racing
    # upsert loses on the unique _id, so the operator can safely resume.
    doc["published_at"] = started_at
    database[FORMULA_PERFORMANCE].replace_one(
        {"_id": doc["_id"], "published_at": {"$lte": started_at}}, doc, upsert=True,
    )
    return len(doc["detail"])


def _totals(documents, mode):
    overall, groups, facets = accumulate(())
    for doc in documents:
        key = doc["match_key"]
        data = json.loads(zlib.decompress(doc[mode]))
        for ident, label, family, *metrics in data["groups"]:
            group = groups.setdefault(ident, _Accumulator(ident, label, family))
            for name, value in zip(COUNTERS, metrics, strict=True):
                setattr(group, name, getattr(group, name) + value)
                setattr(overall, name, getattr(overall, name) + value)
            group.matches.add(key)
            overall.matches.add(key)
            if metrics[COUNTERS.index("settled_bets")]:
                group.settled_bet_matches.add(key)
                overall.settled_bet_matches.add(key)
        for dimension, pairs in data["facets"].items():
            counts = facets[dimension]
            for value, label, count in pairs:
                counts[value, label] = counts.get((value, label), 0) + count
    return overall, groups, facets


def _filtered(documents, query):
    for row in _matching_rows(documents, query):
        yield row._asdict()


def _matching_rows(documents, query):
    checks = [
        (FIELDS.index(k), set(v["$in"]) if isinstance(v, dict) else {v})
        for k, v in query.items()
    ]
    for document in documents:
        rows = json.loads(zlib.decompress(document["detail"]))
        if len(rows) != document["count"]:
            raise ValueError("Incomplete formula projection")
        for row in rows:
            for index, values in checks:
                if row[index] not in values:
                    break
            else:
                yield _Row._make(row)


def load_performance(database, query):
    collection = database[FORMULA_PERFORMANCE]
    if not any(collection.find({"_id": VERSION, "complete": True}, projection={"_id": 1})):
        # Fresh installations and migration in progress use the original journal.
        return accumulate(database[FORMULA_RESULTS].find(query, projection=PROJECTION))
    scope = {"version": VERSION}
    if not query or query == {"valid_for_performance": True}:
        mode = "positive" if query else "all"
        return _totals(collection.find(scope, projection={"match_key": 1, mode: 1}), mode)
    docs = collection.find(scope, projection={"detail": 1, "count": 1})
    return _aggregate(_matching_rows(docs, query))
