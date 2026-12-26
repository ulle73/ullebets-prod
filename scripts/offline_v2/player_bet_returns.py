"""What came back of 100 on Unibet's bets on single players, with minutes known for the first time. Read only, a description without a gate.

Written after test_player_fouls.py had shown 50 of 100 on fouls, to see whether the reading or the bet is at fault. Fouls for a whole match and for one team are the
control: they need no names. Last stored reading before kickoff. Only players who came on count, for the others the stake is given back.
Usage: python scripts/offline_v2/player_bet_returns.py
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_player_fouls import who  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

OPTA = " (Settled using Opta data)"
PLAYER = {"Player's shots" + OPTA: "shots", "Player's shots on target" + OPTA: "onTarget", "Player's fouls conceded" + OPTA: "fouls", "To Score": "goals"}
PLAYER_IDS = {1004544421: "shots", 1002035662: "onTarget"}
FIELDS = ("minutesPlayed", "fouls", "goals", "onTargetScoringAttempt", "shotOffTarget", "blockedScoringAttempt", "totalShots")


def count(s: dict, what: str) -> int:
    n = lambda f: int(s.get(f) or 0)  # noqa: E731
    return {"fouls": n("fouls"), "goals": n("goals"), "onTarget": n("onTargetScoringAttempt"),
            "shots": n("totalShots") or n("onTargetScoringAttempt") + n("shotOffTarget") + n("blockedScoringAttempt")}[what]


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    fields = {f"{side}.{f}": 1 for side in ("home", "away") for f in ("player_id", "name", "substitute", *(f"statistics.{x}" for x in FIELDS))}
    squads = {r["match_key"]: r for r in database.raw_player_stats.find({}, {"_id": 0, "match_key": 1, "start_time": 1, **fields})}
    last: dict = {}
    keys = sorted(squads)
    for i in range(0, len(keys), 100):
        for r in database.raw_odds_kambi.find({"match_key": {"$in": keys[i:i + 100]}, "payload_kind": "event_odds"}, {"match_key": 1, "fetched_at": 1}):
            hours = (squads[r["match_key"]]["start_time"] - r["fetched_at"]).total_seconds() / 3600
            if 0 < hours <= 84 and (r["match_key"] not in last or hours < last[r["match_key"]][0]):
                last[r["match_key"]] = (hours, r["_id"])
    bets, lost = defaultdict(list), defaultdict(int)
    ids = [i for _, i in last.values()]
    cond = {"$or": [{"$in": ["$$o.criterion.id", list(PLAYER_IDS)]}, {"$in": ["$$o.criterion.englishLabel", list(PLAYER)]},
                    {"$regexMatch": {"input": {"$ifNull": ["$$o.criterion.englishLabel", ""]}, "regex": "^Total Fouls conceded"}}]}
    for i in range(0, len(ids), 40):
        for row in database.raw_odds_kambi.aggregate([{"$match": {"_id": {"$in": ids[i:i + 40]}}}, {"$project": {"_id": 0, "match_key": 1,
                "home": {"$first": "$payload.events.homeName"}, "away": {"$first": "$payload.events.awayName"},
                "offers": {"$filter": {"input": "$payload.betOffers", "as": "o", "cond": cond}}}}]):
            r = squads[row["match_key"]]
            team = {side: sum(count(p["statistics"], "fouls") for p in r[side]) for side in ("home", "away")}
            for o in row["offers"] or []:
                label = o["criterion"].get("englishLabel") or ""
                kind = PLAYER_IDS.get(o["criterion"].get("id")) or PLAYER.get(label)
                for x in o.get("outcomes") or []:
                    if x.get("status") != "OPEN" or (x.get("odds") or 0) <= 1000 or x.get("type") not in ("OT_OVER", "OT_YES"):
                        continue
                    line, odds = (x.get("line") or 500) / 1000 if x["type"] == "OT_OVER" else 0.5, x["odds"] / 1000
                    if kind is None:
                        whose = re.sub(r"^Total Fouls conceded( by )?", "", label).replace(OPTA, "").strip()
                        side = next((s for s in ("home", "away") if whose and whose == str(row.get(s) or "").strip()), None)
                        if not whose or side:
                            total = team[side] if side else sum(team.values())
                            bets["fouls, one team" if side else "fouls, match"].append((row["match_key"], line, odds, total > line, True))
                    elif p := who(x.get("participant") or "", [*r["home"], *r["away"]]):
                        bets[kind].append((row["match_key"], line, odds, count(p["statistics"], kind) > line, not p.get("substitute")))
                    else:
                        lost[kind] += 1
    print("bet | matches | bets | no player with one fitting name | went over % | 1/odds % | back of 100 | starters only: bets, went over %, 1/odds %, back")
    for kind, rows in bets.items():
        a = np.array([row[1:] for row in rows], float)
        for low, high in ((0, 99), (0, 1), (1, 2), (2, 3)):
            r = a[(a[:, 0] > low) & (a[:, 0] < high)] if kind[:6] != "fouls," else a
            if len(r) < 200 or (high < 99 and kind[:6] == "fouls,") or (high == 1 and kind == "goals"):
                continue
            s = r[r[:, 3] > 0]
            say = lambda q: f"{100 * q[:, 2].mean():.1f} | {100 * (1 / q[:, 1]).mean():.1f} | {100 * (q[:, 1] * q[:, 2]).mean():.1f}"  # noqa: E731
            print(kind if high == 99 else f"  over {low}.5", "|", len({row[0] for row in rows}) if high == 99 else "", "|", len(r), "|", lost[kind] if high == 99 else "", "|", say(r), "||", len(s), "|", say(s))


if __name__ == "__main__":
    main()
