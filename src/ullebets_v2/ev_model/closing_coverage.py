"""124. Reconcile pre-match price, same-line closing and final evidence."""
from collections import Counter
import math

from ullebets_v2.checkpoints.policy import classify_checkpoint_by_minutes


class ClosingCoverage:
    def __init__(self, closes, until):
        self.until = until
        self.offers = {}
        self.prefixes = set()
        for row in closes:
            key = row["offer"]
            match, stat, scope, period, line = key.split("|")
            if (key in self.offers or match != row["match_key"] or stat != row["stat"]
                    or ("all" if scope == "total" else scope) != row["scope"]
                    or float(line) != row["line"] or not row["close_time"] < until):
                raise ValueError("Invalid official offer")
            self.offers[key] = row
            prefix = (match, row["start"], stat, period, row["scope"], row["line"])
            self.prefixes.update(prefix[:i] for i in range(1, len(prefix) + 1))

    def status(self, row, side):
        if not (row.observed <= row.decision < row.start - 900 and row.decision < self.until
                and side in ("over", "under")):
            raise ValueError("Invalid earlier decision")
        prefix = (row.match_key, row.start, row.stat, row.period, row.scope, row.line)
        for i, reason in enumerate(("no_capture", "kickoff", "stat", "period", "scope", "line"), 1):
            if prefix[:i] not in self.prefixes:
                if i == 1 and row.start > self.until:
                    return "upcoming"
                return reason
        close = self.offers.get(row.offer)
        if not close:
            return "offer"
        if (row.match_key, row.start, row.stat, row.period, row.scope, row.line) != (
                close["match_key"], close["start"], close["stat"], row.offer.split("|")[3],
                close["scope"], close["line"]):
            raise ValueError("Inconsistent offer identity")
        minutes = round((row.start - close["close_time"]) / 60)
        if (not row.decision < close["close_time"] < row.start
                or not classify_checkpoint_by_minutes(minutes_to_kickoff=minutes, checkpoint_filter="T_MINUS_10M")):
            return "timing"
        price = close["close_" + side]
        if price is None or not math.isfinite(price) or price <= 1:
            return "side"
        return "exact"

    def summarize(self, frame, *, selections=False):
        reasons = Counter()
        graded = Counter()
        fixtures = set()
        captured = set()
        exact = set()
        for row in frame.itertuples(index=False):
            fixtures.add(row.match_key)
            sides = [row.side] if selections else (["over", "under"] if row.under > 1 else ["over"])
            for side in sides:
                reason = self.status(row, side)
                reasons[reason] += 1
                if reason not in ("no_capture", "upcoming", "kickoff"):
                    captured.add(row.match_key)
                if reason == "exact":
                    exact.add(row.match_key)
                if math.isfinite(row.y):
                    graded[reason] += 1
        total = sum(reasons.values())
        n = total - reasons["no_capture"] - reasons["upcoming"] - reasons["kickoff"]
        return dict(fixtures=len(fixtures), captured=len(captured), exact_fixtures=len(exact),
                    earlier=total, captured_rows=n, graded=sum(graded.values()),
                    reasons=reasons, graded_reasons=graded,
                    coverage=reasons["exact"] / total if total else None,
                    conditional=reasons["exact"] / n if n else None)
