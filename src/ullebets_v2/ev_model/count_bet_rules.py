"""136. Rules shared by the job, the grading and the read API. Standard library only."""
from __future__ import annotations

VERSION = "count_model_v1"
STAGES = ("first", "last")
LAST = (5, 30.5)


def final_decisions(tips: list[dict]) -> list[dict]:
    """Every first decision, and only the latest of the last ones per match and statistic."""
    latest = {}
    for tip in tips:
        key = tip["match_key"], tip["stat_key"], tip["stage"]
        if key not in latest or tip["observed_at"] > latest[key]["observed_at"]:
            latest[key] = tip
    return list(latest.values())


def closing_odds(tip: dict, snapshots: list[dict], excluded) -> float | None:
    """The last price of the same bet in the final window. Only for bets on the first price."""
    bet = tip.get("bet")
    if tip["stage"] != "first" or not bet:
        return None
    chosen = None
    for row in snapshots:
        same = (row["match_key"], row["stat_key"], row["period"], row["scope"], row["line"]) == (
            tip["match_key"], tip["stat_key"], "ALL", bet["scope"], bet["line"])
        if not same or row.get("invalid_for_model") or excluded(row):
            continue
        minutes = (tip["match_start_time"] - row["snapshot_time"]).total_seconds() / 60
        odds = row.get(f"{bet['side']}_odds")
        if LAST[0] <= minutes <= LAST[1] and odds and odds > 1 and (chosen is None or row["snapshot_time"] > chosen[0]):
            chosen = row["snapshot_time"], float(odds)
    return chosen[1] if chosen else None


def grade(bet: dict, actual: float) -> dict:
    """Half lines only, so a bet wins or loses one unit."""
    if bet["line"] % 1 != .5:
        raise ValueError("Expected a half line")
    won = (actual > bet["line"]) == (bet["side"] == "over")
    return dict(actual=actual, won=won, profit=round(bet["odds"] - 1, 4) if won else -1.0)
