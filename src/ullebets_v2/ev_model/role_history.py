"""096. Offline venue-specific form from released, verified team counts."""
from collections import defaultdict
from functools import lru_cache
import math

import numpy as np
import pandas as pd

from ullebets_v2.ev_model.player_signal import compare
from ullebets_v2.ev_model.price_coherence import DAY, SCOPES, STATS


def profiles(counts):
    values = counts[["h", "a"]].to_numpy(dtype=float)
    if (counts.duplicated(["stat", "match_key"]).any() or counts.isna().any().any()
            or (counts.home == counts.away).any() or not counts.stat.isin(STATS).all()
            or not np.isfinite(values).all() or (values < 0).any() or (values % 1).any()
            or not (counts.available >= counts.start + 10800).all()):
        raise ValueError("Invalid history")
    history = defaultdict(list)
    for r in counts.sort_values(["start", "match_key"], ascending=False).itertuples(index=False):
        history[r.stat, r.home].append((r.match_key, r.available, "home", r.h, r.a))
        history[r.stat, r.away].append((r.match_key, r.available, "away", r.a, r.h))

    @lru_cache(maxsize=16384)
    def profile(stat, team, role, day, match):
        general, venue = [], []
        for game, release, side, attack, allowed in history[stat, team]:
            if release >= day or game == match:
                continue
            if len(general) < 10:
                general.append((attack, allowed, release))
            if side == role:
                venue.append((attack, allowed, release))
                if len(venue) == 10:
                    break
        if len(venue) < 5:
            return None
        return (np.mean(general, axis=0)[:2], np.mean(venue, axis=0)[:2],
                max(r[2] for r in general + venue))

    return profile


def features(prices, counts):
    profile = profiles(counts)
    rows = []
    for p in prices:
        day = p["observed"] // DAY * DAY
        if (p["home"] == p["away"] or p["scope"] not in SCOPES or p["stat"] not in STATS
                or p["line"] <= 0 or p["line"] % 1 != .5):
            raise ValueError("Invalid market")
        teams = [profile(p["stat"], p[role], role, day, p["match_key"]) for role in ("home", "away")]
        if None in teams:
            continue
        general = venue = gap = 0.
        for i, side in enumerate(("home", "away")):
            if p["scope"] not in (side, "all"):
                continue
            own, rival = teams[i], teams[1 - i]
            general += (own[0][0] + rival[0][1]) / 2
            venue += (own[1][0] + rival[1][1]) / 2
            gap += abs(own[1][0] - rival[1][1])
        scale = math.sqrt(p["line"])
        rows.append(dict(p, day=day, total=float(p["scope"] == "all"), decision=p["created"],
                         latest_input=max(t[2] for t in teams), role_expected=venue,
                         form=(general - p["line"]) / scale, shift_role=(venue - general) / scale,
                         disagreement=gap / scale))
    return pd.DataFrame(rows)


def replay(frame):
    return compare(frame, targets=STATS, indicators=["intercept", "total"],
                   base=["log_price", "form"], extra=["shift_role", "disagreement"])
