from __future__ import annotations

import re
from typing import Any

from ullebets_v2.odds.aliases import get_team_aliases


STAT_PREFIX = "(?:Totala|Totalt antal|Antal)"
# Kambi's criterion identifies the side in bookmaker event order. Display
# labels can contain a shortened club name or a substring of both teams.
REGULATION_CRITERIA = {
    str(identifier): (stat, period, scope)
    for stat, period, ids in (
        ("totalShots", "ALL", (1004544389, 1004544390, 1004544391)),
        ("shotsOnGoal", "ALL", (1002035667, 1002035672, 1002035671)),
        ("cornerKicks", "ALL", (1001159897, 1001159598, 1001159697)),
        ("cornerKicks", "1ST", (1001159820, 2100044966, 2100044968)),
        ("cornerKicks", "2ND", (1001159951, 2100044967, 2100044969)),
    )
    for scope, identifier in zip(("total", "home", "away"), ids, strict=True)
}
# These criteria use minute ranges. The canonical periods have no such
# dimension, so different intervals could otherwise share one offer key.
INTERVAL_CRITERIA = frozenset({"2100095462", "2100128725", "2100128726", "2100121908"})
INTERVAL_LABEL = re.compile(r"\b(?:interval(?:l)?|\d{1,3}:\d{2}\s*[-–—]\s*\d{1,3}:\d{2})\b", re.I)
STAT_PATTERNS: list[tuple[str, str]] = [
    ("shotsOnGoal", rf"{STAT_PREFIX} skott på mål"),
    ("totalShots", rf"{STAT_PREFIX} skott(?! på mål)"),
    ("cornerKicks", rf"{STAT_PREFIX} hörnor"),
    ("yellowCards", rf"{STAT_PREFIX} kort"),
    ("freeKicks", rf"{STAT_PREFIX} frisparkar"),
    ("fouls", rf"(?:Totala utförda|{STAT_PREFIX}) fouls"),
    ("totalTackle", rf"{STAT_PREFIX} tacklingar"),
    ("offsides", rf"{STAT_PREFIX} offside"),
    ("goalKicks", rf"{STAT_PREFIX} insparkar"),
    ("throwIns", rf"{STAT_PREFIX} inkast"),
]


def _matches_pattern(label: str, pattern: str) -> bool:
    return re.search(pattern, label, flags=re.IGNORECASE) is not None


def parse_line(raw_value: Any) -> float | None:
    if raw_value is None:
        return None
    try:
        numeric = float(raw_value)
    except (TypeError, ValueError):
        return None
    if abs(numeric) >= 100:
        return round(numeric / 1000, 1)
    return round(numeric, 2)


def parse_decimal_odds(outcome: dict[str, Any] | None) -> float | None:
    if not outcome:
        return None
    decimal_value = outcome.get("oddsDecimal")
    if isinstance(decimal_value, (int, float)):
        return round(float(decimal_value), 2)
    numeric_odds = outcome.get("odds")
    if isinstance(numeric_odds, (int, float)):
        return round(float(numeric_odds) / 1000, 2)
    fractional = outcome.get("oddsFractional")
    if isinstance(fractional, str) and "/" in fractional:
        try:
            numerator, denominator = fractional.split("/", 1)
            return round(float(numerator) / float(denominator) + 1, 2)
        except (TypeError, ValueError, ZeroDivisionError):
            return None
    return None


def determine_scope(label: str | None, home_team: str | None, away_team: str | None) -> str:
    if not label:
        return "total"
    lowered = label.lower()
    if any(alias.lower() in lowered for alias in get_team_aliases(home_team)):
        return "home"
    if any(alias.lower() in lowered for alias in get_team_aliases(away_team)):
        return "away"
    return "total"


def determine_period(label: str | None) -> str:
    if not label:
        return "ALL"
    lowered = label.lower()
    if "första halvlek" in lowered or "1st" in lowered:
        return "1ST"
    if "andra halvlek" in lowered or "2nd" in lowered:
        return "2ND"
    return "ALL"


def is_player_specific_market(label: str | None) -> bool:
    if not label:
        return False
    return re.search(r"\bspelar(?:en|ens|e|are)\b", label, flags=re.IGNORECASE) is not None


def is_interval_market(label: str, market: dict[str, Any]) -> bool:
    """Keep subperiods out of every full-time and half-time consumer."""
    criterion = market.get("criterion") or (market.get("betOffer") or {}).get("criterion") or {}
    order = criterion.get("order")
    return (
        str(criterion.get("id")) in INTERVAL_CRITERIA
        or (isinstance(order, (list, tuple)) and len(order) == 2)
        or any(INTERVAL_LABEL.search(str(value)) for value in
               (label, criterion.get("label"), criterion.get("englishLabel")))
    )


def normalize_offer_entries(unibet_odds: Any) -> list[tuple[str, dict[str, Any]]]:
    if not unibet_odds:
        return []
    if isinstance(unibet_odds, list):
        entries: list[tuple[str, dict[str, Any]]] = []
        for offer in unibet_odds:
            if not isinstance(offer, dict):
                continue
            label = (
                offer.get("criterion", {}).get("label")
                or offer.get("betOffer", {}).get("criterion", {}).get("label")
                or ""
            )
            entries.append((str(label), offer))
        return entries
    if isinstance(unibet_odds, dict):
        return [(str(label), offer) for label, offer in unibet_odds.items() if isinstance(offer, dict)]
    return []


def map_unibet_odds(unibet_odds: Any, home_team: str | None = None, away_team: str | None = None,
                    *, source_reversed: bool = False) -> list[dict[str, Any]]:
    tuples: list[dict[str, Any]] = []
    for label, market in normalize_offer_entries(unibet_odds):
        if is_player_specific_market(label) or is_interval_market(label, market):
            continue

        stat_key = None
        for candidate_key, pattern in STAT_PATTERNS:
            if _matches_pattern(label, pattern):
                stat_key = candidate_key
                break
        if stat_key is None:
            continue

        outcomes = []
        if isinstance(market.get("outcomes"), list):
            outcomes = market["outcomes"]
        elif isinstance(market.get("betOffer", {}).get("outcomes"), list):
            outcomes = market["betOffer"]["outcomes"]
        if not outcomes:
            continue

        period = determine_period(label)
        criterion = market.get("criterion") or (market.get("betOffer") or {}).get("criterion") or {}
        identity = REGULATION_CRITERIA.get(str(criterion.get("id")))
        if identity:
            if identity[:2] != (stat_key, period):
                continue
            scope = identity[2]
            if source_reversed and scope != "total":
                scope = "away" if scope == "home" else "home"
        elif criterion.get("id") is not None and stat_key in {"totalShots", "shotsOnGoal", "cornerKicks"}:
            # A new team or duration cannot safely default to a match total.
            continue
        else:
            scope = determine_scope(label, home_team, away_team)
        lines_by_value: dict[float, dict[str, float | None]] = {}
        for outcome in outcomes:
            if not isinstance(outcome, dict):
                continue
            line_value = parse_line(outcome.get("line", outcome.get("handicap")))
            if line_value is None:
                continue
            odds_value = parse_decimal_odds(outcome)
            if odds_value is None:
                continue
            direction_label = str(
                outcome.get("englishLabel") or outcome.get("label") or ""
            ).lower()
            direction = "under" if "under" in direction_label else "over"
            line_bucket = lines_by_value.setdefault(line_value, {"over": None, "under": None})
            line_bucket[direction] = odds_value

        for line_value, odds in lines_by_value.items():
            tuples.append(
                {
                    "statKey": stat_key,
                    "scope": scope,
                    "period": period,
                    "line": line_value,
                    "odds": odds,
                }
            )
    return tuples
