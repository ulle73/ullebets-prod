"""What comes back of 100 kr on short and on long odds at Unibet? Read only.

Written before the numbers were seen. Corners and shots were looked at in research 168 (short odds lost least); the winner and goals were not.
  Odds     the last stored answer from Unibet before kickoff, at most 84 hours before. Every open side is taken once, blindly, with the same stake.
  Bets     winner: 1X2. goals: over and under in the match and per team, both teams to score. corners: over and under in the match and per team.
           shots: over on shots and shots on target, in the match and per team (Unibet sells no under). Whole lines are left out, they can be returned.
  Bands    below 1.50, 1.50-2, 2-3, 3-5, 5 and up.
  Return   mean over the bets of one match in the band, then mean over the matches, since bets in one match are not independent.
  Test     per kind of bet: return below 2.00 minus return at 3.00 and up, in the matches that have both.
             TRUE  z >= 3 and same sign in the earlier and the later half     FALSE  z <= -3 and same sign     OPEN  anything else
           All four kinds together (mean of the kinds a match has) by the same rule.
  Plus     a band may be called a profit only with 100 matches or more, z >= 3 and plus in both halves. 20 cells are looked at.
  Shown    only bands with 100 matches or more.
Left out: sofascore:16421065, stopped and saved with a wrong result.
A return in the past is not a forecast.
Usage: python scripts/offline_v2/test_odds_size.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

WRONG = {"sofascore:16421065"}
STATS = {"cornerKicks": "corners", "totalShots": "shots", "shotsOnGoal": "target"}
LABELS = {"Total Goals": ("goals", "goals"), "Total Corners": ("corners", "corners"), "Total Shots": ("shots", "shots"), "Total Shots on Target": ("shots", "target")}
BANDS = [("below 1.50", 1, 1.5), ("1.50-2", 1.5, 2), ("2-3", 2, 3), ("3-5", 3, 5), ("5 and up", 5, 1e9)]
KINDS = ("winner", "goals", "corners", "shots")
FIELDS = {"_id": 1, "match_key": 1, **{f"payload.events.{f}": 1 for f in ("homeName", "awayName")},
          **{f"payload.betOffers.{f}": 1 for f in ("criterion.englishLabel", "outcomes.odds", "outcomes.line", "outcomes.type", "outcomes.status", "outcomes.participantId")}}


def bets(row: dict, real: dict) -> list[tuple[str, float, float]]:
    """(kind, odds, returned per unit staked) for every open side we can settle."""
    payload = row.get("payload") or {}
    event = (payload.get("events") or [{}])[0]
    teams = {event.get("homeName"): "home", event.get("awayName"): "away"}
    home, away = real["goals", "home"], real["goals", "away"]
    out, seen = [], set()
    for offer in payload.get("betOffers") or []:
        label = ((offer.get("criterion") or {}).get("englishLabel") or "").replace(" (Settled using Opta data)", "")
        sides = {o.get("type"): o for o in offer.get("outcomes") or []}
        if len(sides) != len(offer.get("outcomes") or []) or any(o.get("status") != "OPEN" or (o.get("odds") or 0) <= 1000 for o in sides.values()):
            continue
        if label == "Full Time" and set(sides) == {"OT_ONE", "OT_CROSS", "OT_TWO"}:
            kind, line, won = "winner", None, {"OT_ONE": home > away, "OT_CROSS": home == away, "OT_TWO": home < away}
        elif label == "Both Teams To Score" and set(sides) == {"OT_YES", "OT_NO"}:
            kind, line, won = "goals", None, {"OT_YES": min(home, away) > 0, "OT_NO": min(home, away) == 0}
        else:
            name, _, team = label.partition(" by ")
            if name not in LABELS or (team and team not in teams) or not set(sides) <= {"OT_OVER", "OT_UNDER"} or "OT_OVER" not in sides:
                continue
            kind, stat = LABELS[name]
            line = sides["OT_OVER"].get("line")
            values = [real.get((stat, s)) for s in ([teams[team]] if team else ["home", "away"])]
            if line is None or line % 1000 != 500 or None in values:
                continue
            won = {"OT_OVER": sum(values) > line / 1000, "OT_UNDER": sum(values) < line / 1000}
        if (label, line) in seen:
            continue
        seen.add((label, line))
        out += [(kind, o["odds"] / 1000, o["odds"] / 1000 * won[t]) for t, o in sides.items()]
    return out


def summary(x: np.ndarray) -> tuple[float, float]:
    return float(x.mean()), float(x.std(ddof=1) / np.sqrt(len(x)))


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    real, start = {}, {}
    for r in database.match_results_canonical.find({"start_time": {"$type": "date"}}, {"_id": 0, "match_key": 1, "start_time": 1, "home_score": 1, "away_score": 1}):
        if r["match_key"] not in WRONG and None not in (r.get("home_score"), r.get("away_score")):
            real[r["match_key"]] = {("goals", "home"): r["home_score"], ("goals", "away"): r["away_score"]}
            start[r["match_key"]] = r["start_time"]
    for r in database.match_stats_canonical.find({"scope": {"$in": ["home", "away"]}, "period": "ALL", "stat_key": {"$in": [*STATS]}},
                                                 {"_id": 0, "match_key": 1, "stat_key": 1, "scope": 1, "actual_value": 1}):
        if r["match_key"] in real and isinstance(r["actual_value"], (int, float)):
            real[r["match_key"]][STATS[r["stat_key"]], r["scope"]] = r["actual_value"]
    last: dict[str, tuple] = {}
    keys = sorted(start)
    for i in range(0, len(keys), 100):
        for r in database.raw_odds_kambi.find({"match_key": {"$in": keys[i:i + 100]}, "payload_kind": "event_odds"}, {"_id": 1, "match_key": 1, "fetched_at": 1}):
            hours = (start[r["match_key"]] - r["fetched_at"]).total_seconds() / 3600
            if 0 < hours <= 84 and (r["match_key"] not in last or hours < last[r["match_key"]][0]):
                last[r["match_key"]] = (hours, r["_id"])
    hours = np.array([h for h, _ in last.values()])
    print("matches with odds and a result:", len(last), "| hours before kickoff, median and 90 %:", np.round(np.percentile(hours, [50, 90]), 1),
          "| from", min(start[k] for k in last), "to", max(start[k] for k in last))
    found: dict[str, list] = {}
    ids = [i for _, i in last.values()]
    for i in range(0, len(ids), 40):
        for row in database.raw_odds_kambi.find({"_id": {"$in": ids[i:i + 40]}}, FIELDS):
            found[row["match_key"]] = bets(row, real[row["match_key"]])
    order = sorted(found, key=lambda k: start[k])
    middle = start[order[len(order) // 2]]
    print("\nkind | band | matches | bets | came in % | back of 100 kr | 95 % | earlier half | later half | z against 100 | profit")
    for kind in (*KINDS, "all"):
        for name, low, high in BANDS:
            rows = []
            for k in order:
                r = [(back, back > 0) for g, odds, back in found[k] if (kind == "all" or g == kind) and low <= odds < high]
                if r:
                    rows.append((np.mean([x[0] for x in r]), np.mean([x[1] for x in r]), len(r), start[k] < middle))
            if len(rows) < 100:
                print(kind, "|", name, "|", len(rows), "| too few")
                continue
            a = np.array(rows, float)
            early = a[:, 3] == 1
            m, se = summary(100 * a[:, 0])
            halves = [100 * a[early, 0].mean(), 100 * a[~early, 0].mean()]
            plus = m - 100 >= 3 * se and min(halves) > 100
            print(kind, "|", name, "|", len(a), "|", int(a[:, 2].sum()), "|", round(100 * a[:, 1].mean(), 1), "|", round(m, 1), "|", f"{m - 1.96 * se:.1f}-{m + 1.96 * se:.1f}", "|",
                  round(halves[0], 1), "|", round(halves[1], 1), "|", round((m - 100) / se, 1), "|", "YES" if plus else "no")
    print("\nkind | matches with both | below 2.00 minus 3.00 and up, kr of 100 | z | halves | verdict")
    each = defaultdict(list)
    for kind in KINDS:
        rows = []
        for k in order:
            short = [b for g, o, b in found[k] if g == kind and o < 2]
            long = [b for g, o, b in found[k] if g == kind and o >= 3]
            if short and long:
                rows.append((100 * (np.mean(short) - np.mean(long)), start[k] < middle))
                each[k].append(rows[-1][0])
        show(kind, rows)
    show("all four", [(np.mean(v), start[k] < middle) for k, v in each.items()])


def show(kind: str, rows: list[tuple]) -> None:
    if len(rows) < 100:
        print(kind, "|", len(rows), "| too few")
        return
    a = np.array(rows, float)
    early = a[:, 1] == 1
    m, se = summary(a[:, 0])
    halves = [a[early, 0].mean(), a[~early, 0].mean()]
    same = np.sign(halves[0]) == np.sign(halves[1])
    verdict = "TRUE" if m >= 3 * se and same else "FALSE" if m <= -3 * se and same else "OPEN"
    print(kind, "|", len(a), "|", f"{m:+.1f} [{m - 1.96 * se:+.1f},{m + 1.96 * se:+.1f}]", "|", round(m / se, 1), "|", np.round(halves, 1), "|", verdict)


if __name__ == "__main__":
    main()
