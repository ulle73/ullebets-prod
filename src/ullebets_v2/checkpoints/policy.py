from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any


MINUTES_PER_DAY = 24 * 60


@dataclass(frozen=True)
class V2OddsCheckpoint:
    key: str
    label: str
    snapshot_type: str
    target_days: int
    min_minutes_to_kickoff: int
    max_minutes_to_kickoff: int


V2_ODDS_CHECKPOINTS = [
    V2OddsCheckpoint(
        key="T_MINUS_3D",
        label="3 dagar fore matchstart",
        snapshot_type="forward",
        target_days=3,
        min_minutes_to_kickoff=60 * 60,
        max_minutes_to_kickoff=84 * 60,
    ),
    V2OddsCheckpoint(
        key="T_MINUS_2D",
        label="2 dagar fore matchstart",
        snapshot_type="forward",
        target_days=2,
        min_minutes_to_kickoff=36 * 60,
        max_minutes_to_kickoff=60 * 60,
    ),
    V2OddsCheckpoint(
        key="T_MINUS_1D",
        label="1 dag fore matchstart",
        snapshot_type="forward",
        target_days=1,
        min_minutes_to_kickoff=18 * 60,
        max_minutes_to_kickoff=36 * 60,
    ),
    V2OddsCheckpoint(
        key="T_MINUS_12H",
        label="12 timmar fore matchstart",
        snapshot_type="research",
        target_days=0,
        min_minutes_to_kickoff=6 * 60,
        max_minutes_to_kickoff=18 * 60,
    ),
    V2OddsCheckpoint(
        key="T_MINUS_2H",
        label="2 timmar fore matchstart",
        snapshot_type="research",
        target_days=0,
        min_minutes_to_kickoff=60,
        max_minutes_to_kickoff=6 * 60,
    ),
    V2OddsCheckpoint(
        key="T_MINUS_30M",
        label="30 minuter fore matchstart",
        snapshot_type="near_closing",
        target_days=0,
        min_minutes_to_kickoff=15,
        max_minutes_to_kickoff=50,
    ),
    V2OddsCheckpoint(
        key="T_MINUS_10M",
        label="10 minuter fore matchstart",
        snapshot_type="closing",
        target_days=0,
        min_minutes_to_kickoff=5,
        max_minutes_to_kickoff=15,
    ),
]


# Unibet opens the shot lines of a whole round at once (experiment 285, UTC): the weekend and Monday on Thursday morning,
# Tuesday to Thursday on Monday morning, Friday on Tuesday afternoon. A capture just before that misses them for a day.
# Weekday of kickoff -> (weekday it opens, hour the reading starts, hour we stop waiting).
SHOT_LINES_OPEN = {
    **dict.fromkeys((5, 6, 0), (3, 7, 11)),
    **dict.fromkeys((1, 2, 3), (0, 7, 11)),
    4: (1, 11, 16),
}
SHOT_STAT = "totalShots"
_ROOM = timedelta(hours=2)  # left of the checkpoint after the wait, so a round without shot lines is still captured


def shot_lines_wait(*, match_start: Any, now: Any, checkpoint: V2OddsCheckpoint) -> str | None:
    """"closed" before the lines open: capture later. "opening": capture only if the shot lines are there. None: capture as usual."""
    start, clock = _to_datetime(match_start), _to_datetime(now)
    if start is None or clock is None or checkpoint.target_days < 1:
        return None
    start, clock = start.astimezone(UTC), clock.astimezone(UTC)
    weekday, begin, end = SHOT_LINES_OPEN[start.weekday()]
    day = (start - timedelta(days=(start.weekday() - weekday) % 7)).replace(hour=0, minute=0, second=0, microsecond=0)
    if clock >= day + timedelta(hours=end) or clock.date() < day.date() - timedelta(days=1):
        return None
    if start - timedelta(minutes=checkpoint.min_minutes_to_kickoff) < day + timedelta(hours=end) + _ROOM:
        return None
    return "opening" if clock >= day + timedelta(hours=begin) else "closed"


def _to_datetime(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(float(value), tz=UTC)
        except (OverflowError, OSError, ValueError):
            return None
    if isinstance(value, str) and value.strip():
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
        return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)
    return None


def get_captured_checkpoint_keys(snapshot_docs: list[dict[str, Any]] | None = None) -> list[str]:
    captured: list[str] = []
    for snapshot in snapshot_docs or []:
        if snapshot.get("invalid_for_model") is True:
            continue
        key = snapshot.get("snapshot_label")
        if isinstance(key, str):
            key = key.strip()
        else:
            key = ""
        if key and key not in captured:
            captured.append(key)
    return captured


def classify_checkpoint_by_minutes(
    *,
    minutes_to_kickoff: int | None,
    checkpoint_filter: str | None = None,
) -> V2OddsCheckpoint | None:
    if minutes_to_kickoff is None or minutes_to_kickoff <= 0:
        return None
    for checkpoint in V2_ODDS_CHECKPOINTS:
        if checkpoint_filter and checkpoint.key != checkpoint_filter:
            continue
        if checkpoint.min_minutes_to_kickoff <= minutes_to_kickoff < checkpoint.max_minutes_to_kickoff:
            return checkpoint
    return None


def pick_due_checkpoint(
    *,
    match_start: Any,
    now: Any | None = None,
    snapshots: list[dict[str, Any]] | None = None,
    checkpoint_filter: str | None = None,
) -> V2OddsCheckpoint | None:
    match_start_dt = _to_datetime(match_start)
    now_dt = _to_datetime(now) or datetime.now(tz=UTC)
    if match_start_dt is None:
        return None

    minutes_to_kickoff = round((match_start_dt - now_dt).total_seconds() / 60)
    if minutes_to_kickoff <= 0:
        return None

    captured = set(get_captured_checkpoint_keys(snapshots))
    checkpoint = classify_checkpoint_by_minutes(
        minutes_to_kickoff=minutes_to_kickoff,
        checkpoint_filter=checkpoint_filter,
    )
    if checkpoint is None or checkpoint.key in captured:
        return None
    return checkpoint


def build_snapshot_timing_fields(
    *,
    match_start: Any,
    snapshot_time: Any,
    checkpoint_key: str | None = None,
    minutes_to_kickoff: int | None = None,
) -> dict[str, Any]:
    snapshot_dt = _to_datetime(snapshot_time) or datetime.now(tz=UTC)
    match_start_dt = _to_datetime(match_start)
    computed_minutes = minutes_to_kickoff
    if computed_minutes is None and match_start_dt is not None:
        computed_minutes = round((match_start_dt - snapshot_dt).total_seconds() / 60)

    checkpoint = next((item for item in V2_ODDS_CHECKPOINTS if item.key == checkpoint_key), None)
    horizon_days = checkpoint.target_days if checkpoint is not None else None
    if horizon_days is None and computed_minutes is not None:
        horizon_days = max(0, round(computed_minutes / MINUTES_PER_DAY))

    invalid_for_model = bool(match_start_dt is not None and snapshot_dt >= match_start_dt)
    return {
        "snapshot_time": snapshot_dt,
        "match_start_time": match_start_dt,
        "minutes_to_kickoff": computed_minutes,
        "horizon_days": horizon_days,
        "invalid_for_model": invalid_for_model,
    }
