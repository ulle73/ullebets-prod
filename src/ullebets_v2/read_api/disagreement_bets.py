"""Paper bets of the two models that only compare bookmakers: Unibet against bet365, and both against Pinnacle. Never added to the bets of 218."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ullebets_v2.ev_model.disagreement_model import NEEDED
from ullebets_v2.read_api.count_bets import MAX_LIMIT, _bet, _curve, _iso, _summary, staked
from ullebets_v2.storage.collections import DISAGREEMENT_RESULTS, DISAGREEMENT_TIPS, FIXTURES_CANONICAL, PINNACLE_RESULTS, PINNACLE_TIPS
from ullebets_v2.support.corner_leagues import CORNER_LEAGUES

GROUPS = {
    "unibet": lambda b: b["book"] == "unibet", "bet365": lambda b: b["book"] == "bet365",
    "with218": lambda b: b["agrees218"] is True, "without218": lambda b: b["agrees218"] is False,
    "withPinnacle": lambda b: b["agreesPinnacle"] is True, "withoutPinnacle": lambda b: b["agreesPinnacle"] is False,
    "oldLeagues": lambda b: not b["cornerLeague"], "cornerLeagues": lambda b: b["cornerLeague"],
}


def _row(tip: dict, result: dict | None, now: datetime) -> dict:
    bet = tip["bet"]
    row = _bet({**tip, "bet": {**bet, "expected": None, "market_expected": None}}, result, now)
    row = {k: v for k, v in row.items() if k not in ("model", "expected", "marketExpected", "safeEv")}
    return {**row, "book": bet["book"], "against": bet["against"], "fairOdds": bet["fair_odds"], "otherOdds": bet["other_odds"],
            "agrees218": bet["agrees_218"], "agreesPinnacle": bet.get("agrees_pinnacle"),
            "cornerLeague": tip.get("league_key") in CORNER_LEAGUES, "leagueName": CORNER_LEAGUES[tip["league_key"]].name if tip.get("league_key") in CORNER_LEAGUES else None}


def read_disagreement_bets(database: Any, *, stat: str | None = None, status: str | None = None, limit: int = 50, stakes: str | None = None, now: datetime | None = None,
                           source: str = DISAGREEMENT_TIPS, target: str = DISAGREEMENT_RESULTS) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    results = {r["_id"]: r for r in database[target].find({}, {"counts": 0})}
    tips = [t for t in database[source].find({}, {"lines": 0, "options": 0}) if stat is None or t["stat_key"] == stat]
    bets = [_row(t, results.get(t["_id"]), now) for t in tips if t.get("bet")]
    bets, staking = staked(bets, stakes)
    order = lambda b: (b["startTime"], b["matchKey"], b["stat"])  # noqa: E731
    settled = sorted((b for b in bets if b["profit"] is not None), key=order, reverse=True)
    pending = sorted((b for b in bets if b["profit"] is None), key=order)
    rows = settled if status == "settled" else pending if status == "pending" else pending + settled
    limit = max(1, min(limit, MAX_LIMIT))
    shown = rows[:limit]
    fixtures = {f["match_key"]: f for f in database[FIXTURES_CANONICAL].find({"match_key": {"$in": sorted({b["matchKey"] for b in shown})}})} if shown else {}
    for bet in shown:
        fixture = fixtures.get(bet["matchKey"], {})
        bet.update(homeTeamKey=fixture.get("home_team_key"), awayTeamKey=fixture.get("away_team_key"), leagueName=fixture.get("league_name") or bet["leagueName"])
    return {"generatedAt": _iso(now), "needed": NEEDED, "judged": len({t["match_key"] for t in tips}), "summary": _summary(bets),
            "groups": {name: _summary([b for b in bets if test(b)]) for name, test in GROUPS.items()}, "curve": _curve(settled),
            "counts": {"pending": len(pending), "settled": len(settled)}, "bets": shown, "hasMore": len(rows) > limit, **staking}


def read_pinnacle_bets(database: Any, **query) -> dict[str, Any]:
    return read_disagreement_bets(database, source=PINNACLE_TIPS, target=PINNACLE_RESULTS, **query)
