"""Do a player's fouls, fouls won and tackles last, and can Unibet's odds on fouls be beaten with them? Read only.

Written before the only run.
  Players  those who came on in the match and in at least five of the team's earlier stored matches. A bet on one who does not come on is void, so the
           chance is for a player who takes part. Whether they start is not known beforehand and is not used.
  Halves   fitted on matches before 2026-09-15, every number under TEST comes from matches after it.
  Test 1   LASTS, for each count and over 0.5, 1.5 and 2.5: a logistic rule on position, minutes and the count per match over the last ten they played,
           against the same rule without the count. Needs z >= 3 with the match as the unit, at most 3 points off in every fifth.
           A line where less than 3 % or more than 97 % go over is left out.
  Test 2   SHARPER, fouls only: the chance from the odds alone against odds and our chance together, fitted on the earlier half of the priced matches
           and checked on the later. Needs z >= 3. The curve on odds alone may be shown if it is at most 3 points off in every fifth.
  Test 3   PROFIT, fouls only: our chance from test 1 x odds > 1.05. Needs at least 300 bets, a return above zero and z >= 2 with the match as the unit.
  Price    what came back of 100 on fouls, by size of odds. Exact this time: minutes are stored, so void bets are left out.
Names: the stored form is "J. Holmes". A price is linked when one player of the match has that surname and the first letter fits.
Usage: python scripts/offline_v2/test_player_fouls.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_shooter_prices import words  # noqa: E402
from test_team_habits import SPLIT, logistic  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.players import load_player_stats  # noqa: E402

COUNTS = {"fouls": "fouls", "fouled": "wasFouled", "tackles": "totalTackle"}
FOULS = "Player's fouls conceded (Settled using Opta data)"
LINES = (0.5, 1.5, 2.5)
BANDS = ((1, 1.3), (1.3, 1.7), (1.7, 2.3), (2.3, 3.5), (3.5, 7), (7, 1000))


def odds_on_fouls(database, starts: dict) -> dict:
    """match -> (name, line) -> odds in the last stored reading before kickoff."""
    last: dict = {}
    keys = sorted(starts)
    for i in range(0, len(keys), 100):
        for r in database.raw_odds_kambi.find({"match_key": {"$in": keys[i:i + 100]}, "payload_kind": "event_odds"}, {"match_key": 1, "fetched_at": 1}):
            hours = (starts[r["match_key"]] - r["fetched_at"]).total_seconds() / 3600
            if 0 < hours <= 84 and (r["match_key"] not in last or hours < last[r["match_key"]][0]):
                last[r["match_key"]] = (hours, r["_id"])
    out, ids = {}, [i for _, i in last.values()]
    for i in range(0, len(ids), 40):
        for row in database.raw_odds_kambi.aggregate([{"$match": {"_id": {"$in": ids[i:i + 40]}}}, {"$project": {"_id": 0, "match_key": 1, "offers": {"$filter": {
                "input": "$payload.betOffers", "as": "o", "cond": {"$eq": ["$$o.criterion.englishLabel", FOULS]}}}}}]):
            out[row["match_key"]] = {(x["participant"], x["line"] / 1000): x["odds"] / 1000 for o in row["offers"] or [] for x in o.get("outcomes") or []
                                     if x.get("type") == "OT_OVER" and x.get("participant") and x.get("status") == "OPEN" and (x.get("odds") or 0) > 1000 and x.get("line")}
    return out


def who(name: str, players: list[dict]) -> dict | None:
    w = words(name)
    hits = []
    for p in players:
        v = words(p.get("name") or "")
        if v and (v <= w or w <= v) and words((p["name"].strip()[:1] or "x") * 2) & {i[0] * 2 for i in (*w, name.strip().lower()[:1])}:
            hits.append(p)
    return hits[0] if len(hits) == 1 else None


def rule(x: np.ndarray, y: np.ndarray):
    w = logistic(x, y)
    return lambda q: np.clip(1 / (1 + np.exp(-(w[0] + q @ w[1:]))), 1e-4, 1 - 1e-4)


def loss(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def by_match(gain: np.ndarray, match: np.ndarray) -> float:
    each = np.array([gain[match == m].mean() for m in np.unique(match)])
    return float(each.mean() / each.std(ddof=1) * np.sqrt(len(each)))


def fifths(p: np.ndarray, y: np.ndarray) -> tuple[str, float]:
    pairs = [(100 * p[i].mean(), 100 * y[i].mean()) for i in np.array_split(np.argsort(p), 5)]
    return " ".join(f"{a:.0f}/{b:.0f}" for a, b in pairs), max(abs(a - b) for a, b in pairs)


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    starts = {r["match_key"]: r["start_time"] for r in database.raw_player_stats.find({}, {"_id": 0, "match_key": 1, "start_time": 1})}
    documents = sorted(load_player_stats(database, starts), key=lambda r: (starts[r["match_key"]], r["match_key"]))
    history: dict = defaultdict(list)
    rows, ids = [], {}
    for match, r in enumerate(documents):
        for side in ("home", "away"):
            for p in r.get(side) or []:
                s = p.get("statistics") or {}
                if not (minutes := int(s.get("minutesPlayed") or 0)):
                    continue
                now = [int(s.get(field) or 0) for field in COUNTS.values()]
                past = history[r[f"{side}_team_key"], p["player_id"]]
                if len(past) >= 5:
                    ten = np.array(past[-10:], float)
                    ids[r["match_key"], p["player_id"]] = len(rows)
                    rows.append((match, starts[r["match_key"]] >= SPLIT, p.get("position") == "D", p.get("position") == "M", p.get("position") == "F",
                                 np.log1p(ten[:, 0].mean()), (ten[-3:, 0] >= 60).mean(), *np.log1p(ten[:, 1:].mean(0)), *now))
                past.append((minutes, *now))
    t = np.array(rows, float)
    late = t[:, 1] > 0
    print("matches", len(documents), "| players in a match", len(t), "| fitted on", int((~late).sum()), "| checked on", int(late.sum()), "in", len(np.unique(t[late, 0])), "matches")
    chance: dict = {}
    print("\nTEST 1 count over | share | z against position and minutes | fifths forecast/real | worst")
    for i, name in enumerate(COUNTS):
        for line in LINES:
            y = (t[:, 10 + i] > line).astype(float)
            if not 0.03 <= y[late].mean() <= 0.97:
                continue
            plain, full = list(range(2, 7)), [*range(2, 7), 7 + i]
            p0, p1 = (rule(t[~late][:, use], y[~late])(t[:, use]) for use in (plain, full))
            z = by_match(loss(p0[late], y[late]) - loss(p1[late], y[late]), t[late, 0])
            text, worst = fifths(p1[late], y[late])
            chance[name, line] = p1
            print(name, line, "|", round(100 * y[late].mean()), "% |", round(z, 1), "|", text, "|", round(worst, 1), "|", "PASSED" if z >= 3 and worst <= 3 else "FAILED")
    status, bets = Counter(), []
    squads = {r["match_key"]: [*(r.get("home") or []), *(r.get("away") or [])] for r in documents}
    number = {r["match_key"]: i for i, r in enumerate(documents)}
    for key, quotes in odds_on_fouls(database, starts).items():
        for (name, line), odds in quotes.items():
            p = who(name, squads[key])
            if p is None:
                status["no one name"] += 1
                continue
            s = p.get("statistics") or {}
            if not s.get("minutesPlayed"):
                status["void"] += 1
                continue
            status["played"] += 1
            row = ids.get((key, p["player_id"]))
            ours = chance["fouls", line][row] if row is not None and ("fouls", line) in chance and late[row] else np.nan
            bets.append((number[key], line, odds, int(s.get("fouls") or 0) > line, ours))
    b = np.array(bets, float)
    print("\nprices", dict(status), "| matches", len(np.unique(b[:, 0])))
    print("PRICE odds | bets | went over % | back of 100 | earlier half | later half")
    cut = np.median(np.unique(b[:, 0]))
    for low, high in (*BANDS, (1, 1000)):
        r = b[(b[:, 2] >= low) & (b[:, 2] < high)]
        back = lambda q: round(100 * (q[:, 2] * q[:, 3]).mean(), 1) if len(q) else None  # noqa: E731
        print(f"{low}-{high}", "|", len(r), "|", round(100 * r[:, 3].mean(), 1), "|", back(r), "|", back(r[r[:, 0] < cut]), "|", back(r[r[:, 0] >= cut]))
    for line in LINES:
        r = b[b[:, 1] == line]
        print("line", line, "|", len(r), "|", round(100 * r[:, 3].mean(), 1), "|", back(r))
    known = b[~np.isnan(b[:, 4])]
    cut = np.median(np.unique(known[:, 0]))
    early, after = known[known[:, 0] < cut], known[known[:, 0] >= cut]
    x = lambda q: np.log(q[:, 2:3] - 1)  # noqa: E731
    both = lambda q: np.column_stack([np.log(q[:, 2] - 1), np.log(q[:, 4] / (1 - q[:, 4]))])  # noqa: E731
    p0, p1 = rule(x(early), early[:, 3])(x(after)), rule(both(early), early[:, 3])(both(after))
    z = by_match(loss(p0, after[:, 3]) - loss(p1, after[:, 3]), after[:, 0])
    print("\nTEST 2 rows", len(early), len(after), "| odds alone: weights", np.round(logistic(x(early), early[:, 3]), 4), "| fifths", *fifths(p0, after[:, 3]),
          "\n       with ours: weights", np.round(logistic(both(early), early[:, 3]), 3), "| fifths", *fifths(p1, after[:, 3]), "| z", round(z, 2), "|", "PASSED" if z >= 3 else "FAILED")
    picks = known[known[:, 4] * known[:, 2] > 1.05]
    gain = picks[:, 2] * picks[:, 3] - 1
    sums = np.array([gain[picks[:, 0] == m].sum() for m in np.unique(picks[:, 0])])
    sizes = np.array([(picks[:, 0] == m).sum() for m in np.unique(picks[:, 0])])
    z = gain.mean() / (np.sqrt(((sums - gain.mean() * sizes) ** 2).sum()) / len(gain))
    print("TEST 3 bets", len(picks), "of", len(known), "in", len(sums), "matches | our chance", round(picks[:, 4].mean(), 3), "real", round(picks[:, 3].mean(), 3), "| return", round(100 * gain.mean(), 1),
          "% | z", round(z, 2), "|", "PASSED" if len(picks) >= 300 and gain.mean() > 0 and z >= 2 else "FAILED")


if __name__ == "__main__":
    main()
