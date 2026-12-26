"""How much, which way and for how long do Unibet's odds move before kickoff? Read only.

Written before the numbers were seen.
  Reads    three days (60-84 h), two days (42-60 h), a day and a half (30-42 h) and a few hours (2-6 h) before kickoff; the earliest read in the
           first three windows, the latest in the last. There are no stored reads between 6 and 30 hours, and the last is not the closing price.
  Bets     over and under, 1X2 and yes and no. Over and under: the line with the most even odds at three days, followed on the SAME line. Bets sold
           on one side only (shots, shots on target): the line nearest 2.00. A line that is gone or closed later is counted as gone, not guessed.
  Chance   1 / odds, with Unibet's margin taken out evenly where every side is priced. One-sided bets keep the margin in.
  Size     share of the bets whose odds on the first side (over, home, yes) moved by 5 % or more from three days to a few hours.
  Test 1   direction: mean change in the chance of the first side, three days to a few hours, z by match.
             TRUE  |z| >= 3, same sign in the earlier and the later half of the matches, and at least 0.5 percentage points
             NO    the whole 95 % interval within 0.5 points
             OPEN  anything else
  Test 2   does a move go on: slope of the change from a day and a half to a few hours on the change from three days to a day and a half, by match.
             TRUE  |z| >= 3 and same sign in both halves      NO  the whole 95 % interval within 0.15      OPEN  anything else
  Shown    only kinds of bets with 100 matches or more. Both tests are read per kind of bet and together; with about 15 kinds one in 20 of the
           intervals misses by chance, which z >= 3 is meant to stop.
After the first run, no rule changed: handicaps and bets on players are left out, because one name there holds many lines or players and the
same one was not followed; and the mean change of the odds in per cent is printed for both sides.
A move is not a profit: nothing here says that either price was wrong.
Usage: python scripts/offline_v2/test_odds_moves.py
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

WINDOWS = {"3d": (60, 84), "2d": (42, 60), "36h": (30, 42), "last": (2, 6)}
MIXED = ("Handicap", "To score", "To Score", "To give", "Own goal", "Interval", "0:00")
FIRST = {"OT_OVER": "OT_UNDER", "OT_YES": "OT_NO"}
FIELDS = {"_id": 0, "match_key": 1, "fetched_at": 1, **{f"payload.events.{f}": 1 for f in ("homeName", "awayName")},
          **{f"payload.betOffers.{f}": 1 for f in ("criterion.englishLabel", "outcomes.odds", "outcomes.line", "outcomes.type", "outcomes.status", "outcomes.participantId")}}


def prices(row: dict) -> dict[tuple, tuple[float, float, bool, float]]:
    """(kind, line) -> odds on the first side, its chance, whether every side is priced and the odds on under or no."""
    payload = row.get("payload") or {}
    event = (payload.get("events") or [{}])[0]
    out: dict[tuple, tuple[float, float, bool, float]] = {}
    for offer in payload.get("betOffers") or []:
        label = (offer.get("criterion") or {}).get("englishLabel") or ""
        if any(word in label for word in MIXED) and not label.startswith("Both Teams"):
            continue
        for name, side in ((event.get("homeName"), "Home"), (event.get("awayName"), "Away")):
            label = label.replace(name, side) if name else label
        sides = {o.get("type"): o for o in offer.get("outcomes") or []}
        if len(sides) != len(offer.get("outcomes") or []) or any(o.get("status") != "OPEN" or (o.get("odds") or 0) <= 1000 for o in sides.values()):
            continue
        if set(sides) == {"OT_ONE", "OT_CROSS", "OT_TWO"}:
            kind, first, whole, line = None, sides["OT_ONE"], True, None
        else:
            kind = next((k for k in FIRST if k in sides), None)
            if kind is None or not set(sides) <= {kind, FIRST[kind]} or any(o.get("participantId") for o in sides.values()) and "Player" in label:
                continue
            first, whole, line = sides[kind], len(sides) == 2, sides[kind].get("line")
        chance = 1000 / first["odds"]
        if whole:
            chance /= sum(1000 / o["odds"] for o in sides.values())
        out.setdefault((label, line), (first["odds"] / 1000, chance, whole, sides[FIRST[kind]]["odds"] / 1000 if len(sides) == 2 else np.nan))
    return out


def summary(x: np.ndarray) -> tuple[float, float]:
    return float(x.mean()), float(x.std(ddof=1) / np.sqrt(len(x)))


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    start = {r["match_key"]: r["start_time"] for r in database.match_results_canonical.find({"start_time": {"$type": "date"}}, {"_id": 0, "match_key": 1, "start_time": 1})}
    reads: dict[str, dict[str, tuple]] = defaultdict(dict)
    keys = sorted(start)
    for i in range(0, len(keys), 100):
        found = database.raw_odds_kambi.find({"match_key": {"$in": keys[i:i + 100]}, "payload_kind": "event_odds"}, {"_id": 1, "match_key": 1, "fetched_at": 1})
        for r in found:
            hours = (start[r["match_key"]] - r["fetched_at"]).total_seconds() / 3600
            for name, (low, high) in WINDOWS.items():
                if low <= hours < high:
                    old = reads[r["match_key"]].get(name)
                    if old is None or (hours < old[0] if name == "last" else hours > old[0]):
                        reads[r["match_key"]][name] = (hours, r["_id"])
    chosen = {k: v for k, v in reads.items() if {"3d", "last"} <= set(v)}
    print("matches with a read at three days and a few hours:", len(chosen), "all four:", sum(len(v) == 4 for v in chosen.values()))
    ids = [r[1] for v in chosen.values() for r in v.values()]
    parsed = {}
    for i in range(0, len(ids), 40):
        for row in database.raw_odds_kambi.find({"_id": {"$in": ids[i:i + 40]}}, {**FIELDS, "_id": 1}):
            parsed[row["_id"]] = prices(row)
    rows, gone = defaultdict(list), defaultdict(int)
    for key in sorted(chosen, key=lambda k: start[k]):
        at = {name: parsed[r[1]] for name, r in chosen[key].items()}
        best: dict[str, tuple] = {}
        for (label, line), (odds, chance, whole, _) in at["3d"].items():
            off = abs(chance - 0.5) if whole else abs(1 / odds - 0.5)
            if label not in best or off < best[label][0]:
                best[label] = (off, line)
        for label, (_, line) in best.items():
            series = [at[name].get((label, line)) if name in at else None for name in WINDOWS]
            if series[3] is None:
                gone[label] += 1
                continue
            rows[label].append([start[key].timestamp(), *[v for s in series for v in ((s[0], s[1]) if s else (np.nan, np.nan))], series[0][2], series[0][3], series[3][3]])
    out = []
    for label, found in rows.items():
        d = np.array(found, float)
        if len(d) < 100:
            continue
        o, p = d[:, [1, 3, 5, 7]], d[:, [2, 4, 6, 8]]
        half = np.arange(len(d)) < len(d) / 2
        change = 100 * (p[:, 3] - p[:, 0])
        m, se = summary(change)
        same = np.sign(change[half].mean()) == np.sign(change[~half].mean())
        way = "TRUE" if abs(m) >= 3 * se and same and abs(m) >= 0.5 else "NO" if abs(m) + 1.96 * se <= 0.5 else "OPEN"
        ok = ~np.isnan(p[:, 2])
        x, y = 100 * (p[ok, 2] - p[ok, 0]), 100 * (p[ok, 3] - p[ok, 2])

        def slope(take: np.ndarray, x=x, y=y) -> tuple[float, float]:
            a, b = x[take] - x[take].mean(), y[take] - y[take].mean()
            s = (a @ b) / (a @ a)
            return s, np.sqrt(((a * (b - s * a)) ** 2).sum()) / (a @ a)

        s, sse = slope(np.ones(len(x), bool))
        parts = [slope(half[ok])[0], slope(~half[ok])[0]]
        goes = "TRUE" if abs(s) >= 3 * sse and np.sign(parts[0]) == np.sign(parts[1]) else "NO" if abs(s) + 1.96 * sse <= 0.15 else "OPEN"
        ratio = o[:, 3] / o[:, 0] - 1
        mean_change = [round(100 * float(np.exp(np.log(b / a).mean()) - 1), 1) for a, b in ((o[:, 0], o[:, 3]), (d[:, 10], d[:, 11]))]
        left = [round(float(np.sqrt(np.nanmean((100 * (p[:, 3] - p[:, j])) ** 2))), 2) for j in range(3)]
        out.append((label, len(d), gone[label], bool(d[0, 9]), round(100 * np.mean(abs(ratio) >= 0.05)), round(100 * np.mean(ratio <= -0.05)), round(100 * np.mean(ratio >= 0.05)),
                    round(100 * float(np.median(abs(ratio))), 1), mean_change, left, f"{m:+.2f} [{m - 1.96 * se:+.2f},{m + 1.96 * se:+.2f}] z{m / se:+.1f} {way}",
                    f"{s:+.2f} [{s - 1.96 * sse:+.2f},{s + 1.96 * sse:+.2f}] z{s / sse:+.1f} {goes}"))
    print("kind | matches | line gone | both sides | moved 5 % | odds down | odds up | median move % | mean change of odds %, first and second side | points left from 3d, 2d, 36h | direction | goes on")
    for row in sorted(out, key=lambda r: -r[1]):
        print(" | ".join(map(str, row)))


if __name__ == "__main__":
    main()
