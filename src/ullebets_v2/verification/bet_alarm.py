"""The part of the data alarm that follows the paper bets: are they graded, and with last odds? Read-only, standard library only.

  ungraded   a bet that has waited longer than GRACE for its result. Measured on 29 December 2026: half of 357 decisions were graded within 3.9 hours of
             kickoff and all within 9.4. The leagues that only some models follow are counted a few matches a run and asked for again after six hours, so they get longer
  last odds  one bet without them is normal, since bookmakers take bets down: about one in five at Unibet. So it takes more than half of at least ENOUGH
             bets at a bookmaker. A bet on a line that was worked out counts as having them. More than half is also where Topplistan stops judging
  parts      steps of the job for bet365 that failed in each of its RUNS latest runs. The job counts as succeeded when only they fail
"""
from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from ullebets_v2.ev_model.count_bet_rules import final_decisions
from ullebets_v2.odds.other_books import NOT_PLAYED
from ullebets_v2.storage import collections as c

# decisions -> results and the bookmaker of bets that do not name one
TABLES = {
    c.COUNT_TIPS: (c.COUNT_RESULTS, "unibet"), c.BET365_TIPS: (c.BET365_RESULTS, "bet365"), c.LINEUP_TIPS: (c.LINEUP_RESULTS, "unibet"),
    c.DISAGREEMENT_TIPS: (c.DISAGREEMENT_RESULTS, None), c.PINNACLE_TIPS: (c.PINNACLE_RESULTS, None), c.BEST_PRICE_TIPS: (c.BEST_PRICE_RESULTS, None),
    c.CONDITIONS_TIPS: (c.CONDITIONS_RESULTS, None), c.LOCK_TIPS: (c.LOCK_RESULTS, None), c.STANDING_TIPS: (c.STANDING_RESULTS, "bet365"),
    c.STYLE_TIPS: (c.STYLE_RESULTS, "unibet"), c.GOAL_TIPS: (c.GOAL_RESULTS, "bet365"),
    c.ASIAN_CORNER_TIPS: (c.ASIAN_CORNER_RESULTS, "bet365"), c.CORNER_LINE_TIPS: (c.CORNER_LINE_RESULTS, "bet365"),
    c.FRESH_GOAL_TIPS: (c.FRESH_GOAL_RESULTS, "bet365"), c.FRESH_CORNER_TIPS: (c.FRESH_CORNER_RESULTS, "bet365"),
    c.TEAM_CORNER_TIPS: (c.TEAM_CORNER_RESULTS, "bet365"), c.CORNER_HALF_TIPS: (c.CORNER_HALF_RESULTS, "bet365"), c.TEAM_SHOT_TIPS: (c.TEAM_SHOT_RESULTS, "bet365"), c.TEAM_TARGET_TIPS: (c.TEAM_TARGET_RESULTS, "bet365"),
    c.DAILY_TIPS: (c.DAILY_RESULTS, None),
    c.TIPSTER_TIPS: (c.TIPSTER_RESULTS, None),
    c.ADAPTIVE_CORNER_TIPS: (c.ADAPTIVE_CORNER_RESULTS, "bet365"),
}
WINDOW = timedelta(days=3)
GRACE, GRACE_CORNERS = timedelta(hours=12), timedelta(hours=18)
ENOUGH = 10
# Not judged by the last odds of the bookmaker they bet at, or on lines that the source of the last odds often lacks (fresh_corners_model.py)
NO_LAST = (c.LOCK_TIPS, c.STANDING_TIPS, c.FRESH_GOAL_TIPS, c.FRESH_CORNER_TIPS, c.TEAM_CORNER_TIPS, c.CORNER_HALF_TIPS, c.DAILY_TIPS)
PARTS, RUNS = ("corner_leagues", "bet365_track", "style_leagues", "goal_watch", "bet365_builder"), 3
TIP = dict.fromkeys(("version", "match_key", "stat_key", "market", "stage", "observed_at", "match_start_time", "bet"), 1)


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _parts(database: Any) -> list[str]:
    runs = list(database[c.JOB_RUNS].find({"job_name": "collect_other_books", "status": "succeeded"}, {"_id": 0, "metrics": 1}, sort=[("started_at", -1)], limit=RUNS))
    return [part for part in PARTS if len(runs) == RUNS and all("failed" in ((run.get("metrics") or {}).get(part) or {}) for run in runs)]


def read_bet_alarm(database: Any, now: datetime) -> dict[str, Any]:
    waiting, graded = defaultdict(list), []
    for source, (target, book) in TABLES.items():
        tips = list(database[source].find({"match_start_time": {"$gte": now - WINDOW, "$lte": now}}, TIP))
        # The grading takes the same ones. The lock model's bets are all graded.
        tips = [t for t in (tips if source == c.LOCK_TIPS else final_decisions(tips)) if t.get("bet")]
        results = {r["_id"]: r for r in database[target].find({"_id": {"$in": [t["_id"] for t in tips]}}, {"closing_odds": 1, "closing_moved": 1})} if tips else {}
        for tip in tips:
            if tip["_id"] not in results:
                waiting[tip["match_key"]].append(tip)
            elif source not in NO_LAST and tip["stage"] != "last":  # a bet in the last half hour was itself at the last odds
                graded.append((tip, tip["bet"].get("book") or book, results[tip["_id"]], source == c.STYLE_TIPS))

    keys = sorted({*waiting, *(tip["match_key"] for tip, *_ in graded)})
    asked = ({"match_key": {"$in": keys}}, {"_id": 0, "match_key": 1, "start_time": 1, "status_type": 1, "home_team_name": 1, "away_team_name": 1})
    corners = {m["match_key"]: m for name in (c.STYLE_MATCHES, c.CORNER_MATCHES) for m in database[name].find(*asked)} if keys else {}
    matches = {**corners, **({m["match_key"]: m for m in database[c.FIXTURES_CANONICAL].find(*asked)} if keys else {})}

    ungraded = []
    for key, tips in waiting.items():
        match = matches.get(key) or {}
        start = _utc(match.get("start_time") or tips[0]["match_start_time"])  # a moved match waits from its new kickoff
        if match.get("status_type") not in NOT_PLAYED and now - start > (GRACE_CORNERS if key in corners else GRACE):
            ungraded.append(dict(match_key=key, start=start.isoformat(), match=f"{match.get('home_team_name')} - {match.get('away_team_name')}", bets=len(tips)))

    groups: dict = defaultdict(dict)
    for tip, book, result, style in graded:
        bet, known = tip["bet"], result.get("closing_odds") is not None or bool(result.get("closing_moved"))
        same = groups[book, not style and tip["match_key"] in corners, style]  # several models can have made the same bet
        name = tip["match_key"], tip["stat_key"], bet["scope"], bet["line"], bet["side"]
        same[name] = same.get(name, False) or known
    last = [dict(book=book, corner_leagues=corner, bets=len(found), missing=len(found) - sum(found.values()), **({"style_leagues": True} if style else {})) for (book, corner, style), found in sorted(groups.items())]
    return dict(ungraded=sorted(ungraded, key=lambda r: (r["start"], r["match_key"])), last_odds=[r for r in last if r["bets"] >= ENOUGH and 2 * r["missing"] > r["bets"]],
                failed_parts=_parts(database), checked=sum(map(len, waiting.values())) + len(graded))
