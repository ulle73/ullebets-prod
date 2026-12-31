"""136. Rules shared by the job, the grading and the read API. Standard library only."""
from __future__ import annotations

VERSION = "count_model_v1"
AVERAGE = "average_218"  # candidate 218, plays beside the count model
MODELS = (VERSION, AVERAGE)
LAST = (5, 30.5)
# Time before kickoff in minutes. Same limits as the odds checkpoints.
WINDOWS = (("3d", 60 * 60), ("2d", 36 * 60), ("1d", 18 * 60), ("12h", 6 * 60), ("2h", 60), ("30m", LAST[1]))
STAGES = ("first", *(name for name, _ in WINDOWS), "last")


def window(minutes: float) -> str:
    return next((name for name, low in WINDOWS if minutes > low), "last")


def repeated(tip: dict) -> bool:
    """A first price inside the last window is the same capture as the last price. Count the match once."""
    return tip["stage"] == "first" and window((tip["match_start_time"] - tip["observed_at"]).total_seconds() / 60) == "last"


def weights(stage: str) -> str:
    """The model learns one correction for early prices and one for the last price."""
    return "last" if stage == "last" else "first"


def final_decisions(tips: list[dict]) -> list[dict]:
    """One decision per model, match, statistic and stage. Only the last window can have several captures.
    A model that bets on several markets of the same statistic says which with market, and each is a decision of its own.

    A bet that has been placed stands, whatever the odds do afterwards. Without a bet the latest capture counts.
    """
    chosen = {}
    for tip in sorted(tips, key=lambda t: t["observed_at"]):
        key = tip["version"], tip["match_key"], tip["stat_key"], tip["stage"], tip.get("market")
        if key not in chosen or not chosen[key].get("bet"):
            chosen[key] = tip
    return list(chosen.values())


def closing_odds(tip: dict, snapshots: list[dict], excluded, field: str = "bet", within: tuple = LAST) -> float | None:
    """The last price of the same bet in the final window. For every bet placed earlier."""
    bet = tip.get(field)
    if tip["stage"] == "last" or not bet:
        return None
    chosen = None
    for row in snapshots:
        # The captures call the whole match "total", the bets call it "all".
        scope = "all" if row["scope"] == "total" else row["scope"]
        same = (row["match_key"], row["stat_key"], row["period"], scope, row["line"]) == (
            tip["match_key"], tip["stat_key"], "ALL", bet["scope"], bet["line"])
        if not same or row.get("invalid_for_model") or excluded(row):
            continue
        minutes = (tip["match_start_time"] - row["snapshot_time"]).total_seconds() / 60
        odds = row.get(f"{bet['side']}_odds")
        if within[0] <= minutes <= within[1] and odds and odds > 1 and (chosen is None or row["snapshot_time"] > chosen[0]):
            chosen = row["snapshot_time"], float(odds)
    return chosen[1] if chosen else None


def grade(bet: dict, actual: float) -> dict:
    """Half lines only, so a bet wins or loses one unit."""
    if bet["line"] % 1 != .5:
        raise ValueError("Expected a half line")
    won = (actual > bet["line"]) == (bet["side"] == "over")
    return dict(actual=actual, won=won, profit=round(bet["odds"] - 1, 4) if won else -1.0)
