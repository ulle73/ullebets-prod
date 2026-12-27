"""Fouls, fouls won, tackles, offsides, passes to a shot and assists per player, from the matches the player took part in. What has happened.

It lasts from match to match, see scripts/offline_v2/test_player_fouls.py, test_player_kinds.py and test_assists.py."""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from typing import Any, Iterable

from ullebets_v2.storage.collections import RAW_PLAYER_STATS

COUNTS = {"fouls": "fouls", "fouled": "wasFouled", "tackles": "totalTackle", "keyPasses": "keyPass", "assists": "goalAssist", "offsides": "totalOffside"}
# Of the team's last ten matches eight must be fetched, or the numbers are older than they look.
RECENT, COVERED = 10, 8
SEEN, SHOWN, LEAST, CURRENT, LISTED = 20, 10, 5, 3, 8
BATCH = 50
REST = timedelta(days=21)  # a longer break is a new squad, not a change in the team


def load_player_stats(database: Any, match_keys: Iterable[str]) -> list[dict[str, Any]]:
    """Only the fields that are used: a whole document is 57 kB."""
    fields = ("player_id", "name", "position", "substitute", "statistics.minutesPlayed", *(f"statistics.{field}" for field in COUNTS.values()))
    projection = {"_id": 0, "match_key": 1, "home_team_key": 1, "away_team_key": 1, **{f"{side}.{field}": 1 for side in ("home", "away") for field in fields}}
    keys = sorted(match_keys)
    return [row for start in range(0, len(keys), BATCH)
            for row in database[RAW_PLAYER_STATS].find({"match_key": {"$in": keys[start:start + BATCH]}}, projection=projection)]


def player_counts(results: list[dict[str, Any]], documents: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """results: finished matches, oldest first. One list for each team: the players with most of any of the counts, among those who still play."""
    stored = {str(row["match_key"]): row for row in documents}
    matches: dict[str, list[list[dict[str, Any]] | None]] = defaultdict(list)
    for result in results:
        document = stored.get(str(result.get("match_key"))) or {}
        for side in ("home", "away"):
            if team := str(result.get(f"{side}_team_key") or ""):
                matches[team].append(document.get(side))
    teams = {}
    for team, played in matches.items():
        if sum(players is not None for players in played[-RECENT:]) < min(COVERED, len(played[-RECENT:])):
            continue
        known = [players for players in played[-SEEN:] if players]
        here = {player["player_id"] for players in known[-CURRENT:] for player in players}
        seen: dict[Any, list[dict[str, Any]]] = defaultdict(list)
        for players in known:
            for player in players:
                if player["player_id"] in here:
                    seen[player["player_id"]].append(player)
        rows = []
        for pid, games in seen.items():
            games = games[-SHOWN:]
            if len(games) < LEAST:
                continue
            # The source leaves out a count of zero.
            count = lambda field: [int(game["statistics"].get(field) or 0) for game in games]  # noqa: B023, E731
            rows.append({"playerId": pid, "name": games[-1].get("name"), "position": games[-1].get("position"), "matches": len(games),
                         "minutes": count("minutesPlayed"), **{name: count(field) for name, field in COUNTS.items()}})
        most = {row["playerId"] for name in COUNTS
                for row in sorted(rows, key=lambda row: (-sum(row[name]) / row["matches"], str(row["name"])))[:LISTED] if sum(row[name])}
        teams[team] = sorted((row for row in rows if row["playerId"] in most), key=lambda row: str(row["name"]))
    return teams


def new_starters(results: list[dict[str, Any]], documents: list[dict[str, Any]]) -> dict[str, list[tuple[float, float, str]]]:
    """results: finished matches, oldest first. Per team and match: players in the eleven who did not start the match before, 1, and the venue."""
    stored = {str(row["match_key"]): row for row in documents}
    before: dict[str, tuple[Any, set[Any]] | None] = {}
    rows: dict[str, list[tuple[float, float, str]]] = defaultdict(list)
    for result in results:
        document, start = stored.get(str(result.get("match_key"))) or {}, result.get("start_time")
        for side in ("home", "away"):
            if not (team := str(result.get(f"{side}_team_key") or "")):
                continue
            eleven = {player["player_id"] for player in document.get(side) or [] if player.get("substitute") is False}
            last = before.get(team)
            before[team] = (start, eleven) if start and len(eleven) == 11 else None
            if last and before[team] and start - last[0] <= REST:
                rows[team].append((float(len(eleven - last[1])), 1.0, side))
    return rows
