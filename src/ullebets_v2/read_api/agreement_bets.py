"""The bets our forecast and the bookmakers agree on. Worked out from decisions already stored, by the rule in ev_model/agreement_model.py."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ullebets_v2.ev_model.agreement_model import BOOKS, OURS, VERSION, agreed
from ullebets_v2.ev_model.count_bet_rules import AVERAGE
from ullebets_v2.ev_model.leaderboard_rules import LOOKS
from ullebets_v2.read_api.count_bets import MAX_LIMIT, _bet, _curve, _iso, _summary, staked
from ullebets_v2.storage import collections as c
from ullebets_v2.support.corner_leagues import CORNER_LEAGUES

# decisions -> what they are, results, the bookmaker of bets that do not name one, and the name on the page
SOURCES = {
    c.COUNT_TIPS: (OURS, c.COUNT_RESULTS, "unibet", "average_218"), c.BET365_TIPS: (OURS, c.BET365_RESULTS, "bet365", "bet365"),
    c.BEST_PRICE_TIPS: (OURS, c.BEST_PRICE_RESULTS, None, "bestPrice"), c.LINEUP_TIPS: (OURS, c.LINEUP_RESULTS, "unibet", "lineups"),
    c.CONDITIONS_TIPS: (OURS, c.CONDITIONS_RESULTS, None, "conditions"), c.DISAGREEMENT_TIPS: (BOOKS, c.DISAGREEMENT_RESULTS, None, "disagreement"),
    c.PINNACLE_TIPS: (BOOKS, c.PINNACLE_RESULTS, None, "pinnacle"),
}
UNUSED = {"quotes": 0, "base": 0, "lines": 0, "options": 0}


def find_agreement(database: Any) -> list[tuple[dict, dict, dict | None]]:
    """(decision, the earlier one it agrees with, result). Both decisions carry the bookmaker and the model they came from."""
    tips = []
    for source, (kind, target, book, name) in SOURCES.items():
        for tip in database[source].find({}, UNUSED):
            if tip.get("bet") and (source != c.COUNT_TIPS or tip["version"] == AVERAGE):
                tips.append((kind, {**tip, "bet": {**tip["bet"], "book": tip["bet"].get("book") or book}, "from": name, "results": target}))
    pairs = agreed(tips)
    results = {}
    for target in {tip["results"] for tip, _ in pairs}:
        ids = [tip["_id"] for tip, _ in pairs if tip["results"] == target]
        results.update({(target, r["_id"]): r for r in database[target].find({"_id": {"$in": ids}}, {"counts": 0})})
    return [(tip, other, results.get((tip["results"], tip["_id"]))) for tip, other in pairs]


def _row(tip: dict, other: dict, result: dict | None, now: datetime) -> dict:
    bet = tip["bet"]
    row = _bet({**tip, "bet": {**bet, "expected": bet.get("expected"), "market_expected": bet.get("market_expected"), "safe_ev": None}}, result, now)
    # Two models can have made the very same bet, so the name of the match and statistic makes the id.
    row = {k: v for k, v in row.items() if k != "model"}
    return {**row, "id": f"{VERSION}:{row['id']}", "book": bet["book"], "from": tip["from"], "cornerLeague": tip.get("league_key") in CORNER_LEAGUES,
            "agrees": {"from": other["from"], "book": other["bet"]["book"], "line": other["bet"]["line"], "odds": other["bet"]["odds"]}}


def read_agreement_bets(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, stakes: str | None = None, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    bets = [_row(*found, now) for found in find_agreement(database) if stat is None or found[0]["stat_key"] == stat]
    bets, staking = staked(bets, stakes)
    order = lambda b: (b["startTime"], b["matchKey"], b["stat"])  # noqa: E731
    settled = sorted((b for b in bets if b["profit"] is not None), key=order, reverse=True)
    pending = sorted((b for b in bets if b["profit"] is None), key=order)
    rows = settled if status == "settled" else pending if status == "pending" else pending + settled
    limit = max(1, min(limit, MAX_LIMIT))
    shown = rows[:limit]
    fixtures = {f["match_key"]: f for f in database[c.FIXTURES_CANONICAL].find({"match_key": {"$in": sorted({b["matchKey"] for b in shown})}})} if shown else {}
    for bet in shown:
        fixture = fixtures.get(bet["matchKey"], {})
        bet.update(homeTeamKey=fixture.get("home_team_key"), awayTeamKey=fixture.get("away_team_key"), leagueName=fixture.get("league_name") or bet["leagueName"])
    return {"generatedAt": _iso(now), "needed": LOOKS[0], "summary": _summary(bets), "books": {name: _summary([b for b in bets if b["book"] == name]) for name in ("unibet", "bet365")},
            "curve": _curve(settled), "counts": {"pending": len(pending), "settled": len(settled)}, "bets": shown, "hasMore": len(rows) > limit, **staking}
