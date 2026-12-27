"""Do a player's headed shots, shots from outside the box, shots before the break and offsides last from match to match? Read only.

Written before the only run. All four are bets that bookmakers offer on players, and the site counts none of them per player.
  Players  as in test_player_fouls.py: those who came on in the match and in at least five of the team's earlier matches that have both player statistics
           and a shot map.
  Halves   fitted on matches before 2026-09-15, every number comes from matches after it.
  Counts   headers and shots from outside the box and in the first half (added time included) from the shot map, offsides from the player statistics.
           Penalties are never headers and never from outside; they are in the first half like any other shot. Over 0.5 and 1.5, left out under 3 %.
  LASTS    a logistic rule on position, minutes and the count per match over the last ten they played, against the same without the count.
           Needs z >= 3 with the match as the unit and at most 3 points off in every fifth.
  BEYOND   for the three kinds of shots: the same rule with the player's shots per match in both. Needs z >= 3. Without it the number of shots says as much,
           and the kind is not worth a place of its own.
  A count is shown on the site only if over 0.5 passes LASTS, and for shots BEYOND too.
Nothing here is tested against odds.
Usage: python scripts/offline_v2/test_player_kinds.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_player_fouls import by_match, fifths, loss, rule  # noqa: E402
from test_team_habits import SPLIT, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import MIN_MATCH_SHOTS, _in_box  # noqa: E402

KINDS = ("headers", "outside the box", "before the break", "offsides")


def first_half(shot: dict) -> bool:
    """Minute 46 and on can be added time of the first half: the clock of the period tells them apart."""
    whole, period = shot.get("timeSeconds"), shot.get("periodTimeSeconds")
    return whole == period if isinstance(whole, (int, float)) and isinstance(period, (int, float)) else (shot.get("time") or 0) <= 45


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    shots, _, _, _ = load(database)
    fields = ("player_id", "position", "statistics.minutesPlayed", "statistics.totalOffside")
    documents = sorted((r for r in database.raw_player_stats.find({}, {"_id": 0, "match_key": 1, "start_time": 1, "home_team_key": 1, "away_team_key": 1,
                                                                      **{f"{s}.{f}": 1 for s in ("home", "away") for f in fields}})
                        if len(shots.get(r["match_key"], [])) >= MIN_MATCH_SHOTS), key=lambda r: (r["start_time"], r["match_key"]))
    history, rows = defaultdict(list), []
    halves = Counter(first_half(s) == ((s.get("time") or 0) <= 45) for r in documents for s in shots[r["match_key"]])
    spots = Counter(isinstance((s.get("playerCoordinates") or {}).get("x"), (int, float)) for r in documents for s in shots[r["match_key"]])
    print("clock and minute agree:", dict(halves), "| shots with a place:", dict(spots))
    for match, r in enumerate(documents):
        kinds = defaultdict(lambda: [0, 0, 0, 0])
        for s in shots[r["match_key"]]:
            if (who := (s.get("player") or {}).get("id")) is not None:
                for i, yes in enumerate((s.get("bodyPart") == "head", not _in_box(s), first_half(s), True)):
                    kinds[who][i] += yes
        for side in ("home", "away"):
            for p in r[side]:
                stats = p.get("statistics") or {}
                if not (minutes := int(stats.get("minutesPlayed") or 0)):
                    continue
                head, far, early, every = kinds[p["player_id"]]
                now = [head, far, early, int(stats.get("totalOffside") or 0)]
                past = history[r[f"{side}_team_key"], p["player_id"]]
                if len(past) >= 5:
                    ten = np.array(past[-10:], float)
                    rows.append((match, r["start_time"] >= SPLIT, *(p.get("position") == q for q in "DMF"), np.log1p(ten[:, 0].mean()), (ten[-3:, 0] >= 60).mean(),
                                 np.log1p(ten[:, 1].mean()), *np.log1p(ten[:, 2:].mean(0)), *now))
                past.append((minutes, every, *now))
    t = np.array(rows, float)
    late = t[:, 1] > 0
    print("matches", len(documents), "| players", len(t), "| fitted on", int((~late).sum()), "| checked on", int(late.sum()), "in", len(np.unique(t[late, 0])), "matches")
    print("count over | share | LASTS z | fifths forecast/real | worst | BEYOND the number of shots, z | verdict")
    for i, name in enumerate(KINDS):
        for line in (0.5, 1.5):
            y = (t[:, 12 + i] > line).astype(float)
            if y[late].mean() < 0.03:
                continue
            fit = lambda use: rule(t[~late][:, use], y[~late])(t[late][:, use])  # noqa: B023, E731
            base = list(range(2, 7))
            p0, p1 = fit(base), fit([*base, 8 + i])
            z = by_match(loss(p0, y[late]) - loss(p1, y[late]), t[late, 0])
            text, worst = fifths(p1, y[late])
            beyond = by_match(loss(fit([*base, 7]), y[late]) - loss(fit([*base, 7, 8 + i]), y[late]), t[late, 0]) if i < 3 else None
            passed = z >= 3 and worst <= 3 and (beyond is None or beyond >= 3)
            print(name, line, "|", f"{100 * y[late].mean():.1f} % | {z:.1f} | {text} | {worst:.1f} |", "-" if beyond is None else round(beyond, 1), "|", "PASSED" if passed else "FAILED")


if __name__ == "__main__":
    main()
