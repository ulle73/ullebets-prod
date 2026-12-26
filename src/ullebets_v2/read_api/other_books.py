"""What other bookmakers say about a match: bet365 on the lines Unibet has, and the chances in the odds on the winner and the goals."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from ullebets_v2.read_api import service
from ullebets_v2.storage.collections import OTHER_BOOK_PRICES

# Bet365 is open to Swedish players. The other two are not, so they are shown as chances only and never as odds to take.
LINES = "bet365"
RESULT = ("pinnacle", "betfair")
FIELDS = {"_id": 0, "book": 1, "moment": 1, "fetched_at": 1, "three": 1, "totals": 1, "ladders": 1, "money.usable": 1}


def _chances(odds: list[Any]) -> list[float] | None:
    """The odds as chances with the margin taken off evenly."""
    if any(not isinstance(o, (int, float)) or o <= 1 for o in odds):
        return None
    total = sum(1 / o for o in odds)
    return [round(1 / o / total, 3) for o in odds]


def _result(row: dict[str, Any]) -> dict[str, Any] | None:
    three = row.get("three") or {}
    winner = _chances([three.get(k) for k in ("1", "X", "2")])
    if winner is None or (row["book"] == "betfair" and not (row.get("money") or {}).get("usable")):
        return None
    goals = next((_chances([over, under]) for line, over, under in row.get("totals") or [] if line == 2.5), None)
    return {"at": service._iso(row["fetched_at"]), **dict(zip(("home", "draw", "away"), winner, strict=True)), "over25": goals and goals[0]}


def _lines(row: dict[str, Any]) -> dict[str, Any] | None:
    rows = [{"statKey": stat, "scope": "total" if q["scope"] == "all" else q["scope"], "line": q["line"], "over": q.get("over"), "under": q.get("under")}
            for stat, ladder in (row.get("ladders") or {}).items() for q in ladder]
    return {"at": service._iso(row["fetched_at"]), "rows": rows} if rows else None


def read_other_books(database: Any, match_key: str, kickoff: datetime | None) -> dict[str, Any]:
    """The newest reading before kickoff that holds what is asked for."""
    # An opening or closing price is fetched after the match and has no time of its own.
    rows = [row for row in service._find_rows(database, OTHER_BOOK_PRICES, {"match_key": match_key}, projection=FIELDS)
            if row.get("moment") in ("now", "late") and service._as_utc(row.get("fetched_at")) and kickoff and service._as_utc(row["fetched_at"]) < kickoff]
    rows.sort(key=lambda row: service._as_utc(row["fetched_at"]), reverse=True)
    pick = lambda book, shape: next((found for row in rows if row.get("book") == book and (found := shape(row))), None)  # noqa: E731
    return {"lines": pick(LINES, _lines), "result": next((found for book in RESULT if (found := pick(book, _result))), None)}
