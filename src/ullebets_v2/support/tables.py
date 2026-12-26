"""The league tables of the source, one request for each league and day.

Our own results cannot make a correct table: matches before the first saved day and those with broken statistics are missing.
"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ullebets_v2.enrichment.live import EnrichmentSourceConfig, Transport, extract_host, join_url
from ullebets_v2.storage.collections import FIXTURES_CANONICAL, LEAGUE_TABLES, SUPPORT_LEAGUES

FIELDS = {"played": "matches", "won": "wins", "drawn": "draws", "lost": "losses", "scored": "scoresFor", "conceded": "scoresAgainst", "points": "points"}


def table_rows(payload: Any, league_key: str) -> list[dict[str, Any]]:
    """One row for each team in order. Raises ValueError when the numbers do not add up."""
    groups = [g for g in (payload or {}).get("standings") or [] if g.get("rows")]
    if len(groups) != 1:
        raise ValueError(f"{len(groups)} tables in the answer")
    rows = []
    for source in groups[0]["rows"]:
        row = {name: source[field] for name, field in FIELDS.items()}
        if any(type(value) is not int for value in row.values()) or row["played"] != row["won"] + row["drawn"] + row["lost"]:
            raise ValueError("Matches do not add up")
        if row["points"] > 3 * row["won"] + row["drawn"]:  # fewer is a deduction
            raise ValueError("More points than the results give")
        chances = source.get("expectedGoals"), source.get("expectedGoalsAgainst")
        rows.append({
            "position": source["position"], "team_key": f"{league_key}:{source['team']['id']}", "team_name": source["team"]["name"], **row,
            "expected_scored": chances[0] if None not in chances else None, "expected_conceded": chances[1] if None not in chances else None,
            "zone": (source.get("promotion") or {}).get("text"),
        })
    rows.sort(key=lambda row: row["position"])
    if [row["position"] for row in rows] != list(range(1, len(rows) + 1)):
        raise ValueError("Positions are not one to last")
    if sum(row["scored"] for row in rows) != sum(row["conceded"] for row in rows) or sum(r["won"] for r in rows) != sum(r["lost"] for r in rows):
        raise ValueError("Goals or wins do not add up")
    return rows


def _season(database: Any, league_key: str) -> Any:
    found = list(database[FIXTURES_CANONICAL].find({"league_key": league_key, "season_id": {"$ne": None}}, {"_id": 0, "season_id": 1})
                 .sort([("start_time", -1)]).limit(1))
    return found[0]["season_id"] if found else None


def refresh_league_tables(database: Any, *, source: EnrichmentSourceConfig, transport: Transport, now: datetime | None = None,
                          write: bool = False) -> dict[str, Any]:
    """Replace the table of each league. A league that fails keeps its old table, with the old date."""
    now = now or datetime.now(UTC)
    base = source.rapidapi_sofascore_base_url
    tables, failed = [], {}
    for league in database[SUPPORT_LEAGUES].find({}, {"_id": 0, "league_key": 1, "league_id": 1}):
        key, season = str(league["league_key"]), _season(database, str(league["league_key"]))
        if season is None:
            failed[key] = "no season"
            continue
        url = join_url(base, f"/tournaments/get-standings?tournamentId={league['league_id']}&seasonId={season}&type=total")
        answer = None
        for secret in source.rapidapi_keys:
            answer = transport(url, {"x-rapidapi-key": secret, "x-rapidapi-host": extract_host(base) or ""}, 15)
            if answer.status in {200, 204, 404}:
                break
        try:
            if answer is None or answer.status != 200:
                raise ValueError(f"status {answer.status if answer else None}")
            rows = table_rows(answer.data, key)
        except (ValueError, KeyError, TypeError) as error:
            failed[key] = str(error)
            continue
        tables.append({"league_key": key, "season_id": season, "fetched_at": now, "rows": rows})
    if write:
        for table in tables:
            database[LEAGUE_TABLES].update_one({"league_key": table["league_key"]}, {"$set": table}, upsert=True)
    return {"tables": tables, "failed": failed}


def read_league_table(database: Any, league_key: str) -> dict[str, Any] | None:
    table = database[LEAGUE_TABLES].find_one({"league_key": league_key}, projection={"_id": 0})
    if not table:
        return None
    return {"fetchedAt": table["fetched_at"], "rows": [{
        "position": row["position"], "teamKey": row["team_key"], "teamName": row["team_name"], "played": row["played"], "won": row["won"],
        "drawn": row["drawn"], "lost": row["lost"], "scored": row["scored"], "conceded": row["conceded"], "points": row["points"],
        "expectedScored": row["expected_scored"], "expectedConceded": row["expected_conceded"], "zone": row["zone"],
    } for row in table["rows"]]}
