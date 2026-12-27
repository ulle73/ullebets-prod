"""A player's shot on target before the break and in the first quarter of an hour: the chance, and what came back on Unibet's bets. Read only.

The players and the chance p of a shot on target in the whole match are the ones the site shows (teamprofiles/habits.py, the team's last ten matches).
The chance in a part of the match is 1 - (1 - p) ** share, where share is one number for all players, since test_player_kinds.py found that a player's own
habit of shooting before the break adds nothing. The share is fitted on matches before 2026-09-15 and judged on later ones.

Rules, written before the first run. Two tries, before the break and the first 15 minutes, each on its own:
  level   five equal groups by chance: none further than 3 points from what happened;
  ranks   lower log loss than giving every player the same chance, z >= 3 with the match as the unit.
  A chance is shown for a try that passes both.
Without a rule, only told: what came back of 100 kronor on Unibet's bets on the two, and on the whole match as a control. The last stored reading before
kickoff, all players who came on; players in the starting eleven beside it. A stake is given back for a player who never came on.
Usage: python scripts/offline_v2/test_player_early.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from measure_state_quality import SPLIT  # noqa: E402
from test_player_fouls import by_match, loss, who  # noqa: E402
from test_team_habits import load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import ON_TARGET, _shooters  # noqa: E402

KEPT = 10
PARTS = {"whole": lambda s: True, "before the break": lambda s: s["time"] <= 45,
         "first 15 minutes": lambda s: s["timeSeconds"] < 900 if s.get("timeSeconds") is not None else s["time"] <= 15}
OPTA = " (Settled using Opta data)"
LABELS = {"Player's shots on target" + OPTA: "whole", "Player’s Shots on Target - 1st Half" + OPTA: "before the break",
          "The Player's Shots on Target - 0:00-14:59" + OPTA: "first 15 minutes"}


def returns(database, shots: dict) -> None:
    fields = {f"{side}.{f}": 1 for side in ("home", "away") for f in ("player_id", "name", "substitute")}
    squads = {r["match_key"]: r for r in database.raw_player_stats.find({}, {"_id": 0, "match_key": 1, "start_time": 1, **fields}) if shots.get(r["match_key"])}
    last, keys = {}, sorted(squads)
    for i in range(0, len(keys), 100):
        for r in database.raw_odds_kambi.find({"match_key": {"$in": keys[i:i + 100]}, "payload_kind": "event_odds"}, {"match_key": 1, "fetched_at": 1}):
            hours = (squads[r["match_key"]]["start_time"] - r["fetched_at"]).total_seconds() / 3600
            if 0 < hours <= 84 and (r["match_key"] not in last or hours < last[r["match_key"]][0]):
                last[r["match_key"]] = (hours, r["_id"])
    ids, bets, lost = [i for _, i in last.values()], defaultdict(list), defaultdict(int)
    cond = {"$in": ["$$o.criterion.englishLabel", list(LABELS)]}
    for i in range(0, len(ids), 40):
        for row in database.raw_odds_kambi.aggregate([{"$match": {"_id": {"$in": ids[i:i + 40]}}}, {"$project": {
                "_id": 0, "match_key": 1, "offers": {"$filter": {"input": "$payload.betOffers", "as": "o", "cond": cond}}}}]):
            r = squads[row["match_key"]]
            for o in row["offers"] or []:
                part = LABELS[o["criterion"]["englishLabel"]]
                for x in o.get("outcomes") or []:
                    if x.get("status") != "OPEN" or (x.get("odds") or 0) <= 1000 or x.get("type") != "OT_OVER":
                        continue
                    p = who(x.get("participant") or "", [*r["home"], *r["away"]])
                    if p is None:
                        lost[part] += 1
                        continue
                    n = sum((s.get("player") or {}).get("id") == p["player_id"] and s.get("shotType") in ON_TARGET and PARTS[part](s) for s in shots[row["match_key"]])
                    bets[part].append((row["match_key"], x["line"] / 1000, x["odds"] / 1000, n > x["line"] / 1000, not p.get("substitute")))
    print(f"\n{len(last)} matches with a reading and players\nbet | matches | bets | names not found | went over % | 1/odds % | back of 100 [95 %, whole matches drawn again] || starters")
    rng = np.random.default_rng(1)

    def say(rows: list) -> str:
        if len(rows) < 100:
            return f"{len(rows)} bets, too few"
        a = np.array([row[2:4] for row in rows], float)
        index = np.unique([row[0] for row in rows], return_inverse=True)[1]
        by = np.c_[np.bincount(index, a[:, 0] * a[:, 1]), np.bincount(index)]
        low, high = np.percentile([(lambda b: 100 * b[0] / b[1])(by[rng.integers(0, len(by), len(by))].sum(0)) for _ in range(2000)], [2.5, 97.5])
        return f"{len(by)} | {len(a)} | {100 * a[:, 1].mean():.1f} | {100 * (1 / a[:, 0]).mean():.1f} | {100 * (a[:, 0] * a[:, 1]).mean():.1f} [{low:.0f}, {high:.0f}]"

    for part in PARTS:
        rows = [row for row in bets[part] if row[1] == .5]
        print(f"{part}, over 0.5 (names not found {lost[part]}) | {say(rows)} || {say([row for row in rows if row[4]])}")


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    shots, _, results, _ = load(database)
    past, rows = defaultdict(list), []
    for number, (key, r) in enumerate(sorted(results.items(), key=lambda item: (str(item[1]["start_time"]), item[0]))):
        if not shots.get(key):
            continue
        for home, team in ((True, r["home_team_key"]), (False, r["away_team_key"])):
            own = [s for s in shots[key] if s.get("isHome") is home]
            before = past[team][-KEPT:]
            if len(before) == KEPT:
                accurate = [s for s in own if s.get("shotType") in ON_TARGET]
                for row in _shooters([{"own": m} for m in before], True):
                    mine = [s for s in accurate if (s.get("player") or {}).get("id") == row["playerId"]]
                    rows.append((number, str(r["start_time"])[:10] >= SPLIT, row["nextOnTarget"], *(any(PARTS[part](s) for s in mine) for part in PARTS)))
            past[team].append(own)
    t = np.array(rows, float)
    late, p = t[:, 1] == 1, np.clip(t[:, 2], 1e-4, 1 - 1e-4)
    print(f"fitted on {(~late).sum()} players, judged on {late.sum()} in {len(np.unique(t[late, 0]))} matches")
    for column, part in enumerate(PARTS, 3):
        y = t[:, column]
        share = 1.0 if part == "whole" else minimize_scalar(lambda s: loss(1 - (1 - p[~late]) ** s, y[~late]).mean(), bounds=(.02, 1), method="bounded").x
        said, same = 1 - (1 - p) ** share, np.full(len(p), y[~late].mean())
        z = by_match((loss(same, y) - loss(said, y))[late], t[late, 0])
        groups = [(100 * said[late][g].mean(), 100 * y[late][g].mean()) for g in np.array_split(np.argsort(said[late]), 5)]
        worst = max(abs(a - b) for a, b in groups)
        verdict = "control" if part == "whole" else "PASSED" if worst <= 3 and z >= 3 else "FAILED"
        print(f"{part}: share {share:.3f}, real {100 * y[late].mean():.1f} %, said/was", " ".join(f"{a:.1f}/{b:.1f}" for a, b in groups), f"worst {worst:.1f}, z {z:.1f} {verdict}")
    returns(database, shots)


if __name__ == "__main__":
    main()
