"""Unibet and bet365 beside each other on the same line. Standard library only. No bets are decided here.

Written on 28 December 2026, before any match had both prices and a result:
  same time  a reading of bet365 is set against the reading of Unibet nearest to it, at most 90 minutes away. Otherwise the pair does not count
  same line  the same statistic, team and line. A side that only one of them sells is shown but never counted
  once       a match counts once in the table: the reading the day before, else the late one
  closest    whose count lay nearest the result, home and away together. Only where both were read the day before.
             Unibet sells shots without an under, so its fee, and with it its count, is an estimate there
A model that learns who is best at what is not tried before 300 matches have both prices and a result.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

STATS = ("totalShots", "shotsOnGoal", "cornerKicks")
SIDES = ("over", "under")
BOOKS = ("unibet", "bet365")
NEAR = timedelta(minutes=90)
MOMENTS = ("now", "late")  # the order a match is counted in


def utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _price(value) -> float | None:
    return float(value) if value and value > 1 else None


def unibet_readings(tips: list[dict], snapshots: list[dict], excluded=lambda row: False) -> dict:
    """(match, stat) -> readings of Unibet. tips: other_book_tips, read in the same run as bet365. snapshots: the ordinary captures."""
    out, captures = {}, {}
    for t in tips:
        rows = {(q["scope"], float(q["line"])): dict(over=_price(q.get("over")), under=_price(q.get("under"))) for q in t["base"]["quotes"]}
        counts = {scope: {b: m[b] for b in BOOKS} for scope, m in (t.get("markets") or {}).items() if all(m.get(b) for b in BOOKS)}
        if rows:
            out.setdefault((t["match_key"], t["stat_key"]), []).append(dict(at=utc(t["observed_at"]), rows=rows, counts=counts))
    for s in snapshots:
        if s["period"] == "ALL" and s["stat_key"] in STATS and not s.get("invalid_for_model") and not excluded(s):
            rows = captures.setdefault((s["match_key"], s["stat_key"], utc(s["snapshot_time"])), {})
            # The captures call the whole match "total", everything else here calls it "all".
            rows["all" if s["scope"] == "total" else s["scope"], float(s["line"])] = dict(over=_price(s.get("over_odds")), under=_price(s.get("under_odds")))
    for (match, stat, at), rows in captures.items():
        out.setdefault((match, stat), []).append(dict(at=at, rows=rows, counts={}))
    return out


def pairs(readings: list[dict], unibet: dict) -> list[dict]:
    """One row per reading of bet365 and statistic, with every line both of them had."""
    out = []
    for r in readings:
        at = utc(r["fetched_at"])
        for stat in STATS:
            theirs = [u for u in unibet.get((r["match_key"], stat), []) if abs(u["at"] - at) <= NEAR]
            if not theirs or not r["ladders"].get(stat):
                continue
            mine = min(theirs, key=lambda u: (abs(u["at"] - at), u["at"]))
            lines = [dict(scope=q["scope"], line=float(q["line"]), **{side: dict(unibet=mine["rows"][q["scope"], float(q["line"])][side], bet365=_price(q.get(side))) for side in SIDES})
                     for q in sorted(r["ladders"][stat], key=lambda q: (("all", "home", "away").index(q["scope"]), q["line"])) if (q["scope"], float(q["line"])) in mine["rows"]]
            if lines:
                out.append(dict(_id=f"{r['match_key']}:{stat}:{r['moment']}", match_key=r["match_key"], stat_key=stat, moment=r["moment"], at=at, unibet_at=mine["at"],
                                lines=lines, counts=mine["counts"] if r["moment"] == "now" else {}))
    return out


def once(rows: list[dict]) -> list[dict]:
    """One row per match and statistic: the day before, else the late one."""
    best = {}
    for row in sorted(rows, key=lambda r: (MOMENTS.index(r["moment"]), r["at"])):
        best.setdefault((row["match_key"], row["stat_key"]), row)
    return list(best.values())


def best(price: dict) -> str | None:
    """Who pays most. None when only one of them sells the side, or both pay the same."""
    if not all(price[b] for b in BOOKS) or price["unibet"] == price["bet365"]:
        return None
    return max(BOOKS, key=lambda b: price[b])


def miss(row: dict) -> dict | None:
    """How far each count lay from the result, home and away on average."""
    if not row.get("actual") or any(scope not in row["counts"] for scope in ("home", "away")):
        return None
    return {b: sum(abs(row["counts"][s][b] - row["actual"][s]) for s in ("home", "away")) / 2 for b in BOOKS}


def table(rows: list[dict]) -> list[dict]:
    """Per statistic and side: who had the highest odds, and whose count was nearest the result."""
    rows, out = once(rows), []
    for stat in STATS:
        mine = [r for r in rows if r["stat_key"] == stat]
        misses = [m for r in mine if (m := miss(r))]
        nearest = dict(matches=len(misses), **{b: sum(m[b] < min(m[o] for o in BOOKS if o != b) for m in misses) for b in BOOKS},
                       miss={b: sum(m[b] for m in misses) / len(misses) for b in BOOKS} if misses else None)
        sides = {}
        for side in SIDES:
            found = [(r["match_key"], line[side]) for r in mine for line in r["lines"] if all(line[side][b] for b in BOOKS)]
            sides[side] = dict(lines=len(found), matches=len({k for k, _ in found}), **{b: sum(best(p) == b for _, p in found) for b in BOOKS},
                               ratio=sum(p["bet365"] / p["unibet"] for _, p in found) / len(found) - 1 if found else None)
        out.append(dict(stat=stat, sides=sides, nearest=nearest))
    return out
