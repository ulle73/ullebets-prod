"""What does Unibet's odds on a player to score say, and does what we know about the player's chances add to it? Read only.

Written before the only run.
  Prices   "To Score", the last stored reading before kickoff, matches with a shot map and a result. Names linked as in test_shooter_prices.py.
  Halves   the matches in order of time; the curve is fitted on the earlier half and every number under TEST comes from the later half.
  Test 1   CHANCE: a logistic curve on log(odds - 1). It is the chance that the player scores, also counting those who never came on, because
           line-ups were not stored. Needs: at most 3 points off in every fifth and in the top twentieth, and better than one chance for all,
           z >= 3 with the match as the unit.
  Test 2   OUR NUMBERS: the same curve plus xG per match over the team's last ten matches (at least ten needed). Must beat the curve on odds
           alone on the same rows, z >= 3. Otherwise the page may not claim that our numbers sharpen the odds.
  Price    what came back of 100, by size of odds. Unibet gives the stake back when the player does not take part. "low" counts every player who
           did not score as lost, "high" leaves out those never seen in a shot, a card or a substitution. The truth lies between.
Usage: python scripts/offline_v2/test_scorer_odds.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_shooter_prices import link, words  # noqa: E402
from test_team_habits import load, logistic  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import MIN_MATCH_SHOTS  # noqa: E402

BANDS = ((1, 3), (3, 5), (5, 8), (8, 15), (15, 1000))


def prices(database, results: dict) -> dict:
    last: dict = {}
    keys = sorted(results)
    for i in range(0, len(keys), 100):
        for r in database.raw_odds_kambi.find({"match_key": {"$in": keys[i:i + 100]}, "payload_kind": "event_odds"}, {"match_key": 1, "fetched_at": 1}):
            hours = (results[r["match_key"]]["start_time"] - r["fetched_at"]).total_seconds() / 3600
            if 0 < hours <= 84 and (r["match_key"] not in last or hours < last[r["match_key"]][0]):
                last[r["match_key"]] = (hours, r["_id"])
    out, ids = {}, [i for _, i in last.values()]
    for i in range(0, len(ids), 40):
        for row in database.raw_odds_kambi.aggregate([{"$match": {"_id": {"$in": ids[i:i + 40]}}}, {"$project": {"_id": 0, "match_key": 1, "offers": {"$filter": {
                "input": "$payload.betOffers", "as": "o", "cond": {"$eq": ["$$o.criterion.englishLabel", "To Score"]}}}}}]):
            out[row["match_key"]] = {x["participant"]: x["odds"] / 1000 for o in row["offers"] or [] for x in o.get("outcomes") or []
                                     if x.get("type") == "OT_YES" and x.get("participant") and x.get("status") == "OPEN" and (x.get("odds") or 0) > 1000}
    return out


def past_xg(shots: dict, results: dict) -> dict:
    """(match, player) -> xG per match over the team's ten matches before it."""
    teams = defaultdict(list)
    for key, r in results.items():
        if len(shots.get(key, [])) >= MIN_MATCH_SHOTS:
            for home in (True, False):
                teams[r["home_team_key" if home else "away_team_key"]].append((r["start_time"], key, home))
    out: dict = defaultdict(dict)
    for matches in teams.values():
        before: list[dict] = []
        for _, key, home in sorted(matches):
            if len(before) >= 10:
                total: dict = defaultdict(float)
                for one in before[-10:]:
                    for pid, value in one.items():
                        total[pid] += value / 10
                out[key, home] = total
            mine: dict = defaultdict(float)
            for s in shots[key]:
                if s["isHome"] is home and (s.get("player") or {}).get("id"):
                    mine[s["player"]["id"]] += s.get("xg") or 0
            before.append(mine)
    return out


def loss(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def by_match(gain: np.ndarray, match: np.ndarray) -> float:
    each = np.array([gain[match == m].mean() for m in np.unique(match)])
    return float(each.mean() / each.std(ddof=1) * np.sqrt(len(each)))


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    shots, incidents, results, _ = load(database)
    results = {k: r for k, r in results.items() if r.get("start_time") and len(shots.get(k, [])) >= MIN_MATCH_SHOTS}
    people: dict = defaultdict(dict)
    seen: dict = defaultdict(set)
    for source in (shots, incidents):
        for key, items in source.items():
            r = results.get(key)
            for item in items if r else ():
                for field in ("player", "playerIn", "playerOut"):
                    player = item.get(field) or {}
                    if player.get("id") and player.get("name") and item.get("isHome") is not None:
                        people[r["home_team_key" if item["isHome"] else "away_team_key"]][player["id"]] = words(player["name"])
                        seen[key].add(player["id"])
    history, quoted, linked, rows = past_xg(shots, results), 0, 0, []
    for key, quotes in prices(database, results).items():
        r = results[key]
        scored = {(s.get("player") or {}).get("id") for s in shots[key] if s.get("shotType") == "goal"}
        home, away = people[r["home_team_key"]], people[r["away_team_key"]]
        for name, odds in quotes.items():
            quoted += 1
            pid = link(name, {**home, **away})
            if pid is None:
                continue
            linked += 1
            xg = history.get((key, pid in home))
            rows.append((r["start_time"].timestamp(), hash(key), odds, pid in scored, pid in seen[key], np.nan if xg is None else xg.get(pid, 0.0)))
    t = np.array(sorted(rows), float)
    cut = np.median(np.unique(t[:, 0]))
    early, late = t[t[:, 0] < cut], t[t[:, 0] >= cut]
    print("matches", len(np.unique(t[:, 1])), "| prices", quoted, "| linked", linked, "| earlier", len(early), "later", len(late), "| scored", int(t[:, 3].sum()))
    x = lambda a: np.log(a[:, 2:3] - 1)  # noqa: E731
    w = logistic(x(early), early[:, 3])
    p = 1 / (1 + np.exp(-(w[0] + x(late) @ w[1:])))
    y, order = late[:, 3], np.argsort(p)
    groups = [*np.array_split(order, 5), order[-len(order) // 20:]]
    off = [(100 * p[i].mean(), 100 * y[i].mean()) for i in groups]
    z = by_match(loss(np.full(len(y), early[:, 3].mean()), y) - loss(p, y), late[:, 1])
    worst = max(abs(a - b) for a, b in off)
    print("\nTEST 1 curve", np.round(w, 4), "| fifths and top twentieth, forecast/real", " ".join(f"{a:.1f}/{b:.1f}" for a, b in off), "| worst", round(worst, 1), "| z", round(z, 2),
          "|", "PASSED" if worst <= 3 and z >= 3 else "FAILED")
    a, b = early[~np.isnan(early[:, 5])], late[~np.isnan(late[:, 5])]
    both = lambda r: np.column_stack([np.log(r[:, 2] - 1), np.log1p(r[:, 5])])  # noqa: E731
    one, two = logistic(x(a), a[:, 3]), logistic(both(a), a[:, 3])
    alone, more = 1 / (1 + np.exp(-(one[0] + x(b) @ one[1:]))), 1 / (1 + np.exp(-(two[0] + both(b) @ two[1:])))
    z2 = by_match(loss(alone, b[:, 3]) - loss(more, b[:, 3]), b[:, 1])
    print("TEST 2 rows", len(a), len(b), "weights", np.round(two, 3), "| z", round(z2, 2), "|", "PASSED" if z2 >= 3 else "FAILED")
    print("\nodds | players | scored % | back of 100 low | high | later half low | high")
    for low, high in (*BANDS, (1, 1000)):
        r = t[(t[:, 2] >= low) & (t[:, 2] < high)]
        back = lambda q: round(100 * (q[:, 2] * q[:, 3]).mean(), 1)  # noqa: E731
        half = r[r[:, 0] >= cut]
        print(f"{low}-{high}", "|", len(r), "|", round(100 * r[:, 3].mean(), 1), "|", back(r), "|", back(r[r[:, 4] > 0]), "|", back(half), "|", back(half[half[:, 4] > 0]))


if __name__ == "__main__":
    main()
