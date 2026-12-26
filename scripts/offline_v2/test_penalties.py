"""How often matches have a penalty or a red card, by league and by team. Read only.

A penalty is a goal of the class "penalty" or a missed "inGamePenalty". A red card is one shown to a player, straight or for two yellow. Matches without
any substitution stored are left out, for their events are not complete.

Rules, written before the first run:
  leagues  the share of matches with one. They differ if fewer than 5 of 1,000 random deals of the matches to the leagues spread the shares as much, and
           if the shares before and after 2026-09-15 go the same way (rank correlation above 0) among leagues with at least 40 matches in both parts.
  teams    penalties given to and against the team, red cards for the team and for its opponents, four tries. The method of test_team_habits.py: z of 4 or
           more, the same sign before and after, at least 1,000 team matches.
Also shown, not part of the rules: home against away, the minute, how many are scored, and matches with a goal or a penalty turned over by the video referee.
Added after the first run, with its rule written before it was run: a chance for each league, its share pulled toward the mean of the leagues as far as the
noise calls for. Made from the matches before the split it must have a lower mean squared error on the matches after it than one share for all leagues.
Usage: python scripts/offline_v2/test_penalties.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from datetime import UTC
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from measure_state_quality import SPLIT  # noqa: E402
from test_team_habits import lasting, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402


def is_penalty(event: dict) -> bool:
    return event.get("incidentType") == "inGamePenalty" or (event.get("incidentType") == "goal" and event.get("incidentClass") == "penalty")


def is_red(event: dict) -> bool:
    return (event.get("incidentType") == "card" and event.get("incidentClass") in ("red", "yellowRed") and not event.get("rescinded")
            and (event.get("player") or {}).get("id") is not None)


def ranks(values: list[float]) -> np.ndarray:
    return np.argsort(np.argsort(values)).astype(float)


def pulled(y: np.ndarray, index: np.ndarray, count: int) -> np.ndarray:
    """The share of each league, pulled toward the mean of the leagues: the wider they lie apart beside their noise, the less."""
    size = np.bincount(index, minlength=count)
    share = np.bincount(index, y, minlength=count) / size
    noise = y.mean() * (1 - y.mean()) / size
    apart = max(share.var(ddof=1) - noise.mean(), 0.0)
    return share.mean() + apart / (apart + noise) * (share - share.mean())


def main() -> None:
    _, incidents, results, _ = load(get_database(V2Config.from_env(ROOT)))
    rows, matches, minutes, sides, video = defaultdict(list), [], [], Counter(), Counter()
    for key, r in results.items():
        events = incidents.get(key) or []
        if not any(i.get("incidentType") == "substitution" for i in events):
            continue
        start = r["start_time"] if r["start_time"].tzinfo else r["start_time"].replace(tzinfo=UTC)
        found = {"penalty": [i for i in events if is_penalty(i)], "red card": [i for i in events if is_red(i)]}
        matches.append((r["league_key"], str(start)[:10] >= SPLIT, bool(found["penalty"]), bool(found["red card"])))
        for i in found["penalty"]:
            minutes.append(i.get("time") or 0)
            sides["home" if i.get("isHome") else "away"] += 1
            sides["scored"] += i.get("incidentType") == "goal"
        for kind in {i.get("incidentClass") for i in events if i.get("incidentType") == "varDecision"}:
            video[kind] += 1
        for side, home in (("home", True), ("away", False)):
            for name, events_of in found.items():
                n = float(sum(i.get("isHome") is home for i in events_of))
                for whose, team in (("for", side), ("against", "away" if home else "home")):
                    rows[f"{name}:{whose}"].append((r["league_key"], r[f"{team}_team_key"], start, n, 1.0, home))
    league, late = np.array([m[0] for m in matches]), np.array([m[1] for m in matches])
    names, index = np.unique(league, return_inverse=True)
    size, rng = np.bincount(index), np.random.default_rng(1)
    print(len(matches), "matches,", dict(sides), "minutes in quarters of an hour", np.bincount(np.minimum(np.array(minutes) // 15.01, 5).astype(int)))
    print("matches with a decision by the video referee", {str(k): round(100 * v / len(matches), 1) for k, v in video.most_common()})
    for column, name in ((2, "penalty"), (3, "red card")):
        y = np.array([m[column] for m in matches], float)
        spread = lambda v: float((size * (np.bincount(index, v) / size - v.mean()) ** 2).sum())  # noqa: E731
        chance = np.mean([spread(rng.permutation(y)) >= spread(y) for _ in range(20000)])
        kept = [i for i in range(len(names)) if min((index[~late] == i).sum(), (index[late] == i).sum()) >= 40]
        before, after = ([y[(index == i) & part].mean() for i in kept] for part in (~late, late))
        agree = float(np.corrcoef(ranks(before), ranks(after))[0, 1])
        print("PASS" if chance < .005 and agree > 0 else "fail", f"{name} by league: {y.mean():.3f} of the matches, chance {chance:.4f}, rank correlation {agree:.2f}")
        gain = (y[~late].mean() - y[late]) ** 2 - (pulled(y[~late], index[~late], len(names))[index[late]] - y[late]) ** 2
        low, high = np.percentile([gain[rng.integers(0, len(gain), len(gain))].mean() for _ in range(4000)], [2.5, 97.5])
        print("PASS" if gain.mean() > 0 else "fail", f"a chance for each league, squared error less by {gain.mean():.5f} [{low:.5f}, {high:.5f}] on {len(gain)} later matches")
        chances = pulled(y, index, len(names))
        for i in np.argsort(-chances):
            half = [f"{y[(index == i) & part].mean():.3f} of {((index == i) & part).sum()}" for part in (~late, late)]
            share = y[index == i].mean()
            print(f"  {names[i]:22}chance {chances[i]:.3f}, {int(y[index == i].sum())} = {share:.3f} ± {1.96 * (share * (1 - share) / size[i]) ** .5:.3f} of {size[i]}, before {half[0]}, after {half[1]}")
    for name, data in rows.items():
        v = lasting(data)
        print("PASS" if v["matches"] >= 1000 and v.get("z", 0) >= 4 and v["before"] > 0 and v["after"] > 0 else "fail", f"{name:20}", v)


if __name__ == "__main__":
    main()
