"""095. Previous production by players in the pre-match quote list."""
from collections import Counter, defaultdict
import math

import numpy as np

from ullebets_v2.ev_model.player_signal import TARGETS, compare, features
from ullebets_v2.ev_model.team_strength import DAY


def validate(rows, labels):
    by_key = defaultdict(list)
    for row in rows:
        by_key[row["match_key"]].append(row)
    result = defaultdict(list)
    audit = Counter()
    for r in labels:
        if r["stat"] != "totalShots":
            continue
        key = r["match_key"]
        copies = by_key.get(key, [])
        if not copies:
            audit["missing"] += 1
            continue
        shots = copies[0]["shots"]
        if any(c["shots"] != shots or any(c[f] != r[f] for f in ("start", "home", "away", "available"))
               for c in copies):
            audit["conflict"] += 1
            continue
        if not shots or len({s[1] for s in shots}) != len(shots) or any(
                type(side) is not bool or not event or not pid or not name or type(xg) not in (float, int)
                or not 0 <= xg <= 1 for side, event, pid, name, xg in shots):
            audit["incomplete"] += 1
            continue
        if sum(s[0] for s in shots) != r["h"] or len(shots) != r["h"] + r["a"]:
            audit["attempts"] += 1
            continue
        if r["available"] < r["start"] + 10800 or r["home"] == r["away"]:
            raise ValueError("Invalid history")
        audit["accepted"] += 1
        for side in ("home", "away"):
            attempts = [s[2:] for s in shots if s[0] == (side == "home")]
            result[r[side]].append((r["start"], r["available"], key, attempts))
    for games in result.values():
        games.sort()
        if len(set(r[2] for r in games)) != len(games):
            raise ValueError("Duplicate fixture")
    return result, audit


def profile(history, team, day, key):
    games = [r for r in history.get(team, ()) if r[1] < day][-10:]
    if len(games) < 5:
        return None
    ids = defaultdict(set)
    totals = defaultdict(lambda: np.zeros(2))
    for start, _, match, shots in games:
        if match == key:
            raise ValueError("Current fixture in training")
        weight = math.exp2((start - day) / (90 * DAY))
        for pid, name, xg in shots:
            ids[name].add(pid)
            totals[pid] += (weight, xg * weight)
    if not totals:
        return None
    volume = sum(totals.values())
    if min(volume) <= 0:
        return None
    return ids, totals, volume, max(r[1] for r in games)


def shares(previous, listed):
    if previous is None:
        return None
    ids, totals, volume, release = previous
    matches = []
    for name, count in Counter(listed).items():
        if name and count == 1 and len(ids.get(name, ())) == 1:
            matches.append(next(iter(ids[name])))
    # Two aliases belonging to one historical player cannot represent two current players.
    unique = [pid for pid, n in Counter(matches).items() if n == 1]
    if len(unique) < 3:
        return None
    ratio = sum(totals[p] for p in unique) / volume
    return len(listed), len(unique) / len(listed), ratio[0], ratio[1], release


def linked_features(quote, summary, groups):
    sides = ["home", "away"] if quote["scope"] == "all" else [quote["scope"]]
    if any(groups[side] is None for side in sides):
        return None
    data = np.asarray([groups[s] for s in sides])
    count, fraction, attempts, xg = data[:, :4].mean(axis=0)
    return dict(**features(quote, summary), listed=count, matched=fraction,
                shot_share=attempts, xg_share=xg, latest_input=data[:, 4].max(),
                day=quote["observed"] // DAY * DAY, decision=quote["created"],
                total=float(quote["scope"] == "all"))


def replay(frame):
    return compare(frame, targets=TARGETS, indicators=["intercept", "total"],
                   base=["log_price", "relative_volume", "concentration", "listed", "matched"],
                   extra=["shot_share", "xg_share"])
