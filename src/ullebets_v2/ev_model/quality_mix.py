"""098. Match the shape of previous chance creation to chances conceded."""
from collections import defaultdict
from functools import lru_cache
import math

import numpy as np
import pandas as pd

from ullebets_v2.ev_model.player_signal import compare
from ullebets_v2.ev_model.price_coherence import DAY, SCOPES, STATS


def summary(attempts):
    xg = [shot[2] for shot in attempts]
    bins = np.searchsorted([.05, .15, .30], xg, side="right")
    return np.bincount(bins, minlength=4), math.fsum(xg)


def profiles(maps, counts):
    pairs = {(r["match_key"], r["stat"]): r for r in counts}
    if len(pairs) != len(counts):
        raise ValueError("Duplicate count")
    shapes = {(key, team): summary(attempts)
              for team, games in maps.items() for _, _, key, attempts in games}
    history = defaultdict(list)
    for team, games in maps.items():
        for start, release, key, _ in games:
            row = pairs[key, "totalShots"]
            side = (row["home"], row["away"])
            if (start != row["start"] or release != row["available"] or release < start + 10800
                    or team not in side or side[0] == side[1]):
                raise ValueError("Inconsistent match")
            for stat in STATS:
                other = pairs[key, stat]
                if any(row[k] != other[k] for k in ("home", "away", "start", "available")):
                    raise ValueError("Inconsistent target counts")
            opponent = side[1 - side.index(team)]
            values = []
            for name in (team, opponent):
                field = "h" if name == side[0] else "a"
                bins, total = shapes[key, name]
                if bins.sum() != row[field]:
                    raise ValueError("Incomplete map")
                values.append([*bins, total, *(pairs[key, s][field] for s in STATS)])
            history[team].append((start, release, key, values))

    @lru_cache(maxsize=16384)
    def profile(team, day, key):
        past = [r for r in history.get(team, ()) if r[1] < day][-10:]
        if any(r[2] == key for r in past):
            raise ValueError("Target match leakage")
        if len(past) < 5:
            return None
        weights = np.exp2((np.array([r[0] for r in past]) - day) / (90 * DAY))
        data = np.tensordot(weights, np.array([r[3] for r in past]), axes=1)
        n = data[:, :4].sum(axis=1)
        if min(n) <= 0:
            return None
        histogram = (data[:, :4] + .5) / (n[:, None] + 2.)
        return histogram, data[:, 4] / n, data[:, 5:] / weights.sum(), max(r[1] for r in past)

    return profile


def matchup(own, rival, stat):
    joint = np.sqrt(own[0][0] * rival[0][1])
    quality = (own[1][0] + rival[1][1]) / 2
    volume = (own[2][0] + rival[2][1])[STATS.index(stat)] / 2
    return volume, quality, joint.sum(), joint[2:].sum()


def features(prices, maps, counts):
    profile = profiles(maps, counts)
    rows = []
    for p in prices:
        day = p["observed"] // DAY * DAY
        if p["scope"] not in SCOPES or p["home"] == p["away"] or p["line"] <= 0:
            raise ValueError("Invalid market")
        teams = [profile(p[s], day, p["match_key"]) for s in ("home", "away")]
        if None in teams:
            continue
        ratings = np.array([matchup(teams[i], teams[1 - i], p["stat"])
                            for i, side in enumerate(("home", "away")) if p["scope"] in (side, "all")])
        quality, overlap, danger = ratings[:, 1:].mean(axis=0)
        gap = (ratings[:, 0].sum() - p["line"]) / math.sqrt(p["line"])
        rows.append(dict(p, day=day, decision=p["created"], latest_input=max(t[3] for t in teams),
                         total=float(p["scope"] == "all"), gap=gap, quality=quality,
                         overlap=overlap, danger=danger))
    return pd.DataFrame(rows)


def replay(frame):
    return compare(frame, targets=STATS, indicators=["intercept", "total"],
                   base=["log_price", "gap", "quality"], extra=["overlap", "danger"])
