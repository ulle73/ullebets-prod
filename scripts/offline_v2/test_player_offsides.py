"""Does the opponent change a player's chance of an offside? Read only.

Written before its only run, after offsides per player had passed test_player_kinds.py. Teams that defend high catch more: the opponent's offsides drawn
last from match to match (test_team_habits.py), and the match page has them as nextCounts.
  Rows     players with minutes in the match and in at least five of the team's earlier matches with player statistics. Halves split at 2026-09-15.
  Rule     position, minutes, own offsides per match over the last ten, over 0.5; against the same with the opponent as the page has it.
  Gate     z >= 3 with the match as the unit, a weight above 0, at most 3 points off in every fifth and in every group of minutes (0-30, 30-60, 60 and up)
           with 500 rows or more. A group that is off gets no chance.
  List     the 40 highest a week, in blocks of 63 matches: at most 4 points above what happened, or the chance is not used in a list over all leagues.
A team value that is missing while the fouls are there means zero offsides (see work log 2026-12-26).
Nothing here is tested against odds.
Usage: python scripts/offline_v2/test_player_offsides.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import UTC
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_match_counts import rows_for  # noqa: E402
from test_player_fouls import by_match, fifths, loss, rule  # noqa: E402
from test_team_habits import SPLIT, logistic  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402


def pull(database) -> dict:
    """(match, side) -> log of the offsides the page expects of an average team against this opponent, over the league."""
    counts: dict = defaultdict(dict)
    for r in database.match_stats_canonical.find({"stat_key": {"$in": ["fouls", "offsides"]}, "period": "ALL", "scope": {"$in": ["home", "away"]}},
                                                 {"_id": 0, "match_key": 1, "stat_key": 1, "scope": 1, "actual_value": 1}):
        if r["actual_value"] is not None:
            counts[r["match_key"]][r["stat_key"], r["scope"]] = float(r["actual_value"])
    matches = []
    for r in database.match_results_canonical.find({}, {"_id": 0, "match_key": 1, "league_key": 1, "home_team_key": 1, "away_team_key": 1, "start_time": 1}):
        found = counts.get(r["match_key"], {})
        if r.get("start_time") and r.get("home_team_key") and all(("fouls", side) in found for side in ("home", "away")):
            matches.append({"key": r["match_key"], "league": r["league_key"], "home": r["home_team_key"], "away": r["away_team_key"],
                            "start": r["start_time"].replace(tzinfo=r["start_time"].tzinfo or UTC),
                            **{("offsides", side): found.get(("offsides", side), 0.0) for side in ("home", "away")}})
    matches.sort(key=lambda m: m["start"])
    out = {}
    for pair in rows_for(matches, "offsides").reshape(-1, 2, 6):
        for i, side in enumerate(("home", "away")):
            (_, _, mean, _, drawn, _) = pair[i]
            out[matches[int(pair[0][0])]["key"], side] = np.log(max(0.2, mean + drawn) / mean)
    return out


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    ease = pull(database)
    fields = ("player_id", "position", "statistics.minutesPlayed", "statistics.totalOffside")
    documents = sorted(database.raw_player_stats.find({}, {"_id": 0, "match_key": 1, "start_time": 1, "home_team_key": 1, "away_team_key": 1,
                                                           **{f"{s}.{f}": 1 for s in ("home", "away") for f in fields}}), key=lambda r: (r["start_time"], r["match_key"]))
    history, rows = defaultdict(list), []
    for match, r in enumerate(documents):
        for side in ("home", "away"):
            for p in r[side]:
                stats = p.get("statistics") or {}
                if not (minutes := int(stats.get("minutesPlayed") or 0)):
                    continue
                now, past = int(stats.get("totalOffside") or 0), history[r[f"{side}_team_key"], p["player_id"]]
                if len(past) >= 5 and p.get("position") in ("D", "M", "F") and (r["match_key"], side) in ease:
                    ten = np.array(past[-10:], float)
                    rows.append((match, r["start_time"] >= SPLIT, *(p["position"] == q for q in "DMF"), np.log1p(ten[:, 0].mean()), (ten[-3:, 0] >= 60).mean(),
                                 np.log1p(ten[:, 1].mean()), ease[r["match_key"], side], now > 0))
                past.append((minutes, now))
    t = np.array(rows, float)
    late, y, match = t[:, 1] > 0, t[:, 9], t[:, 0]
    x = t[:, 2:9]
    w = logistic(x[~late], y[~late])
    p0, p1 = (rule(x[~late][:, :n], y[~late])(x[late][:, :n]) for n in (6, 7))
    y, match, minutes = y[late], match[late], np.expm1(x[late, 3])
    z = by_match(loss(p0, y) - loss(p1, y), match)
    text, worst = fifths(p1, y)
    print("fitted on", int((~late).sum()), "| checked on", len(y), "in", len(np.unique(match)), "matches | real", round(100 * y.mean(), 1))
    print("weights: start, defender, midfielder, forward, minutes, full matches, own, opponent", np.round(w, 4).tolist())
    print("z", round(z, 2), "|", text, "| worst", round(worst, 1), "|", "PASSED" if z >= 3 and w[-1] > 0 and worst <= 3 else "FAILED")
    order = np.array_split(np.argsort(x[late, 6]), 5)
    print("hard fifth, easy fifth: real, own rule alone, with the opponent |", " ; ".join(f"{100 * y[k].mean():.1f}, {100 * p0[k].mean():.1f}, {100 * p1[k].mean():.1f}" for k in (order[0], order[-1])))
    for low, high in ((0, 30), (30, 60), (60, 91)):
        k = (minutes >= low) & (minutes < high)
        print(f"  {low}-{high} minutes | {k.sum()} | forecast {100 * p1[k].mean():.1f} real {100 * y[k].mean():.1f} |", "ok" if abs(100 * (p1[k].mean() - y[k].mean())) <= 3 else "NO CHANCE")
    weeks = np.unique(match, return_inverse=True)[1] // 63
    top = np.concatenate([k[np.argsort(-p1[k])[:40]] for k in (np.flatnonzero(weeks == week) for week in np.unique(weeks))])
    print(f"  the 40 highest a week | {len(top)} | forecast {100 * p1[top].mean():.1f} real {100 * y[top].mean():.1f} |", "ok" if 100 * (p1[top].mean() - y[top].mean()) <= 4 else "NOT IN THE LIST")


if __name__ == "__main__":
    main()
