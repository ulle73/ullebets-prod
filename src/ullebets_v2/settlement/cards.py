"""Count cards the way Unibet settles its "Total Cards" market.

Unibet Sweden's rules 2.2a, football paragraphs 5, 12 and 21: yellow is 1, red
is 2, yellow plus red is 3, two yellows plus red is 3, at most 3 per player, and
only cards to players on the pitch count. The yellow card statistic is kept
unchanged; the bookmaker count is stored beside it as ``booked_cards``.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Iterable

CARD_STAT = "yellowCards"
# Settlement regrades every stored bet on each run. Matches before this date
# keep the old yellow card count until a regrade is decided separately.
CARD_RULE_FROM = "2026-12-26"


def uses_card_rule(row: dict[str, Any]) -> bool:
    return row.get("stat_key") == CARD_STAT and str(row.get("source_date") or "") >= CARD_RULE_FROM


def _minute(incident: dict[str, Any]) -> tuple[int, int]:
    added = incident.get("addedTime") or 0
    return incident.get("time") or 0, added if added < 900 else 0  # 999 means no added time.


def count_cards(payload: Any) -> dict[str, dict[str, int | None]] | None:
    """Return the bookmaker count and the raw player yellows per side.

    The source gives a negative minute to cards shown outside play. Whether the
    player was on the pitch is then unknown, and so is the count for that side.
    """
    incidents = payload.get("incidents") if isinstance(payload, dict) else payload
    if not isinstance(incidents, list):
        return None
    came_on, went_off = {}, {}
    for item in incidents:
        if item.get("incidentType") == "substitution":
            came_on[(item.get("playerIn") or {}).get("id")] = _minute(item)
            went_off[(item.get("playerOut") or {}).get("id")] = _minute(item)
    booked, yellows = {"home": 0, "away": 0}, {"home": 0, "away": 0}
    players: dict[tuple[str, Any], list[str]] = defaultdict(list)
    unknown = set()
    for item in incidents:
        player = (item.get("player") or {}).get("id")
        if item.get("incidentType") != "card" or player is None or item.get("rescinded"):
            continue  # Cards without a player belong to managers.
        side, kind, minute = "home" if item.get("isHome") else "away", item.get("incidentClass"), _minute(item)
        yellows[side] += kind in ("yellow", "yellowRed")
        if minute[0] < 0:
            unknown.add(side)
        if (player in came_on and minute < came_on[player]) or (player in went_off and minute > went_off[player]):
            continue
        players[side, player].append(kind)
    for (side, _), kinds in players.items():
        booked[side] += 3 if "yellowRed" in kinds else min(3, sum(2 if kind == "red" else 1 for kind in kinds))
    return {"booked": {side: None if side in unknown else value for side, value in booked.items()},
            "yellows": yellows}


def _latest_incidents(raw_incidents: list[dict[str, Any]], wanted: set[Any]) -> dict[Any, Any]:
    rows = [raw for raw in raw_incidents if raw["match_key"] in wanted]
    return {raw["match_key"]: raw.get("payload") for raw in sorted(rows, key=lambda raw: str(raw.get("fetched_at") or ""))}


def add_zero_stats(stat_rows: list[dict[str, Any]], raw_incidents: list[dict[str, Any]]) -> None:
    """Add the zeros the source leaves out when neither team had a yellow card or an offside.

    Without them a bet on such a match is never settled, and those are nearly always unders that won. The rest of the
    statistics must be there, and for cards the incidents must agree that no player got a yellow.
    """
    found: dict[Any, dict[Any, dict[str, Any]]] = defaultdict(dict)
    named: dict[Any, set[Any]] = defaultdict(set)
    for row in stat_rows:
        if str(row.get("source_date") or "") >= CARD_RULE_FROM:
            named[row["match_key"]].add(row["stat_key"])
            if row["period"] == "ALL":
                found[row["match_key"]][row["stat_key"], row["scope"]] = row
    complete = {key for key, rows in found.items() if all((stat, scope) in rows for stat in ("cornerKicks", "fouls") for scope in ("home", "away", "all"))}
    payloads = _latest_incidents(raw_incidents, {key for key in complete if CARD_STAT not in named[key]})
    for key in complete:
        for stat in (CARD_STAT, "offsides"):
            if stat in named[key]:
                continue
            if stat == CARD_STAT:
                cards = count_cards(payloads.get(key))
                if not payloads.get(key) or cards is None or any(cards["yellows"].values()):
                    continue
            stat_rows.extend({**found[key]["cornerKicks", scope], "stat_key": stat, "actual_value": 0, "zero_from_absence": True}
                             for scope in ("home", "away", "all"))


def attach_booked_cards(stat_rows: Iterable[dict[str, Any]], raw_incidents: list[dict[str, Any]]) -> None:
    """Add ``booked_cards`` where the incidents explain the yellow card statistic."""
    rows = [row for row in stat_rows if uses_card_rule(row) and row.get("period") == "ALL"]
    payloads = _latest_incidents(raw_incidents, {row["match_key"] for row in rows})
    counts = {key: count_cards(payload) for key, payload in payloads.items()}
    for row in rows:
        count = counts.get(row["match_key"])
        if count is None:
            continue
        sides = ("home", "away") if row["scope"] == "all" else (row["scope"],)
        booked = [count["booked"][side] for side in sides]
        yellows = sum(count["yellows"][side] for side in sides)
        # Fewer yellows than the statistic means that incidents are missing.
        if None not in booked and yellows >= row["actual_value"]:
            row["booked_cards"] = sum(booked)


def bookmaker_stats(stat_rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Statistics as the bookmaker settles them. An unknown card count stays unsettled."""
    return [{**row, "actual_value": row.get("booked_cards")} if uses_card_rule(row) else row for row in stat_rows]
