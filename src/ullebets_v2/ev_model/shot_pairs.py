"""131. Fast pairs of shot attempts relative to within-half volume."""
from collections import Counter, defaultdict
from functools import lru_cache
import math

import numpy as np
import pandas as pd

from ullebets_v2.ev_model.player_signal import compare
from ullebets_v2.ev_model.team_strength import DAY

SECONDS = 2700
WINDOW = 10
# For two independent integer clocks, count the diagonal and both off-diagonal bands.
CHANCE = (SECONDS * (2 * WINDOW + 1) - WINDOW * (WINDOW + 1)) / SECONDS**2
HALVES = {"ALL": (0, 1), "1ST": (0,), "2ND": (1,)}


def summarize(clocks):
    ordered = sorted(clocks)
    pairs = sum(t - s <= WINDOW for i, t in enumerate(ordered) for s in ordered[:i])
    n = len(ordered)
    return n, pairs - math.comb(n, 2) * CHANCE


def attempts(shots, h, a):
    seen = set()
    groups = [[[], []], [[], []]]
    home = 0
    for side, event, minute, added, second in shots:
        if type(side) is not bool or not event or event in seen:
            raise ValueError("identity")
        seen.add(event)
        home += side
        added = 0 if added is None else added
        if (any(type(t) is not int for t in (minute, added, second))
                or not 1 <= minute <= 90 or added < 0 or (added and minute not in (45, 90))
                or not 0 <= second - 60 * (minute + added - 1) < 60):
            raise ValueError("clock")
        if not added:
            groups[int(not side)][int(minute > 45)].append(second)
    if not shots or home != h or len(shots) - home != a:
        raise ValueError("attempts")
    return np.array([[summarize(half) for half in team] for team in groups])


def history(rows, labels):
    copies = defaultdict(list)
    for row in rows:
        copies[row["match_key"]].append(row)
    audit = Counter()
    games = defaultdict(list)
    seen = set()
    for r in labels:
        if r["stat"] != "totalShots":
            continue
        key = r["match_key"]
        if (key in seen or r["home"] == r["away"] or not r["available"] >= r["start"] + 10800):
            raise ValueError("Invalid reference")
        seen.add(key)
        group = copies[key]
        if not group:
            audit["missing"] += 1
            continue
        if any(c["shots"] != group[0]["shots"] or any(
                c[k] != r[k] for k in ("start", "home", "away", "available")) for c in group):
            audit["conflict"] += 1
            continue
        try:
            stats = attempts(group[0]["shots"], r["h"], r["a"])
        except ValueError as exc:
            audit[str(exc)] += 1
            continue
        audit["accepted"] += 1
        for side, values in (("home", stats), ("away", stats[::-1])):
            games[r[side]].append((r["start"], r["available"], key, values))
    for group in games.values():
        group.sort(key=lambda g: (g[0], g[2]))
    return games, audit


def profile(games, day, match, period):
    prior = [g for g in games if g[1] < day][-10:]
    if any(g[2] == match for g in prior):
        raise ValueError("Current fixture in history")
    if len(prior) < 5:
        return None
    weights = np.exp2([(g[0] - day) / (90 * DAY) for g in prior])
    values = np.stack([g[3] for g in prior])[:, :, HALVES[period], :].sum(axis=2)
    shots, excess = np.einsum("i,ijk->jk", weights, values).T
    return shots / weights.sum(), excess / (shots + 10), max(g[1] for g in prior)


def features(quotes, games, period):
    @lru_cache(maxsize=None)
    def lookup(team, day, match):
        return profile(games.get(team, ()), day, match, period)

    rows = []
    for r in quotes.to_dict("records"):
        day = r["observed"] // DAY * DAY
        if (r["period"] != period or r["home"] == r["away"] or r["scope"] not in ("home", "away", "all")
                or not r["observed"] <= r["created"] < r["start"] or not 0 < r["price"] < 1):
            raise ValueError("Invalid quote")
        if r["created"] >= r["start"] - 900:
            continue
        home, away = [lookup(r[k], day, r["match_key"]) for k in ("home", "away")]
        if home is None or away is None:
            continue
        sides = {"home": [(home, away)], "away": [(away, home)], "all": [(home, away), (away, home)]}
        volume, rates, products = 0., [], []
        for attack, defence in sides[r["scope"]]:
            volume += (attack[0][0] + defence[0][1]) / 2
            a, d = attack[1][0], defence[1][1]
            rates.append((a + d) / 2)
            products.append(a * d)
        rows.append(dict(**r, day=day, decision=r["created"], latest_input=max(home[2], away[2]),
                         volume=volume, rate=np.mean(rates), interaction=np.mean(products),
                         is_home=float(r["scope"] == "home"), total=float(r["scope"] == "all"),
                         log_line=math.log(r["line"]), lead=math.log((r["start"] - r["observed"]) / 3600)))
    return pd.DataFrame(rows)


def replay(frame):
    if (len(frame[["stat", "period"]].drop_duplicates()) != 1
            or frame.groupby("match_key")[["home", "away", "start", "available"]]
                    .nunique(dropna=False).gt(1).any().any()):
        raise ValueError("Mixed market or fixture identity")
    return compare(frame, targets={"totalShots", "shotsOnGoal", "cornerKicks"},
                   indicators=["intercept", "is_home", "total"],
                   base=["log_price", "log_line", "lead", "volume"], extra=["rate", "interaction"])
