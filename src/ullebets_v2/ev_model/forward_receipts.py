"""Independent recent-grade provenance diagnostic. Never changes the selection population."""
from collections import Counter, defaultdict
from datetime import timedelta

from ullebets_v2.ev_model.archive_integrity import _read_copy
from ullebets_v2.ev_model.outcome_evidence import verify
from ullebets_v2.ev_model.training_receipts import STATS, capture, live_counts
from ullebets_v2.settlement.common import normalize_scope


def check_grade(row, record, shown):
    if row["match_start_time"].timestamp() != record["start"]:
        return "kickoff_mismatch"
    pair = shown.get((row["stat_key"], row["period"]))
    scope = normalize_scope(row.get("scope"))
    line = row.get("line_value")
    if (not pair or not row.get("scope") or scope not in ("all", "home", "away")
            or row.get("direction") not in ("over", "under")
            or type(line) not in (int, float) or line <= 0 or line % 1 != .5):
        return "invalid_market"
    home, away = pair
    actual = {"all": home + away, "home": home, "away": away}[scope]
    if (row.get("home_value"), row.get("away_value"), row.get("actual_value")) != (home, away, actual):
        return "count_mismatch"
    won = (actual > line) == (row["direction"] == "over")
    if row["settlement_result"] != ("win" if won else "loss") or row.get("win") is not won:
        return "outcome_mismatch"
    return "verified"


class RecentReceipts:
    """Collect only rows admitted to the paired Brier sample, bounded by kickoff."""
    def __init__(self, now):
        self.now = now
        self.since = now - timedelta(days=14)
        self.groups = defaultdict(list)

    def add(self, row):
        if self.since <= row["match_start_time"] < self.now:
            self.groups[row["match_key"]].append(row)

    def audit(self, db):
        keys = sorted(self.groups)
        labels = defaultdict(list)
        receipts = {}
        for i in range(0, len(keys), 50):
            batch = keys[i:i + 50]
            query = {"match_key": {"$in": batch}}
            results = db.match_results_canonical.find({**query, "fetched_at": {"$lt": self.now}})
            stats = db.match_stats_canonical.find({**query, "period": "ALL", "stat_key": {"$in": list(STATS)}})
            for row in live_counts(results, stats):
                labels[row["match_key"]].append(row)
            receipts.update(capture(db, [{"match_key": key} for key in batch], cutoff=self.now, verbose=False))
        return self.report(labels, receipts)

    def report(self, labels, receipts):
        matches = Counter()
        grades = defaultdict(Counter)
        problems = {}
        for key, group in sorted(self.groups.items()):
            record = receipts.get(key)
            status = verify(key, labels.get(key, []), record)
            shown = {}
            if status == "verified":
                shown, _ = _read_copy(record["evidence"]["raw_match_statistics"][0]["data"])
            issues = set()
            for row in group:
                reason = check_grade(row, record, shown) if status == "verified" else status
                grades[row["formula_id"]][reason] += 1
                if reason != "verified":
                    issues.add(reason)
            if issues:
                problems[key] = sorted(issues)
            matches["incomplete" if issues else "verified"] += 1
        status = "incomplete" if problems else ("verified" if self.groups else "no_grades")
        return dict(status=status, since=self.since, until=self.now, matches=dict(matches),
                    grades={k: dict(v) for k, v in grades.items()}, problems=problems)
