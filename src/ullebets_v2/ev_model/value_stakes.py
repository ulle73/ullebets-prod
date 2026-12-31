"""Staking by value beside flat stakes, on the bets the paper models already make. Standard library only. Places no bets and changes none.

Written on 30 December 2026 before the first match it is judged on had started. Research test 388 the same day, on 605 old bets of 218: stakes in proportion to
value were worth 15.1 percent less than they cost by Unibet's last price, against 16.7 for flat stakes (z 2.8). So a bad bet costs less, and stays bad.
Several lines on the same count with falling stakes, and doubling after a loss, both failed there.
  stake    1 unit for every 10 percent the model says a bet is worth, at most 3 units. A bet worth 20 percent gets 2 units and one worth 5 percent gets half a unit
           The limit was not part of the test. It is there since a very high value is more often an error than a chance
  shown    every graded bet with a value, flat and by value on the same bets, per unit staked, since the two do not stake the same sum
  judged   once, on the first 300 graded bets with last odds in matches that kick off from FROM on, all models together and never before that. The match is the unit
             better   the worth per unit staked is surely higher (z at least 2) and the profit per unit staked is not lower
             worse    the worth per unit staked is surely lower (z at most -2)
             even     neither
           Lås om oddset rör sig, Två håller med and Självjusterande are shown and not judged on, since their bets are mostly those of other models and would count twice.
           Nor is Tipsterkopian, whose tests hold some of each other's bets and are about flat stakes
"""
from __future__ import annotations

from datetime import UTC, datetime
from math import sqrt

VERSION = "value_stakes_v1"
PER, MOST, NEEDED, SURE = .10, 3., 300, 2.
FROM = datetime(2026, 12, 30, 15, tzinfo=UTC)


def stake(ev: float | None) -> float | None:
    return None if ev is None else min(max(ev, 0.) / PER, MOST)


def per_unit(rows: list[dict], field: str) -> dict:
    """The field per unit staked, flat and by value, on the bets that have both. z: how sure the difference is."""
    known = [r for r in rows if r[field] is not None and r["stake"] is not None]
    staked = sum(r["stake"] for r in known)
    if not staked:
        return dict(bets=len(known), staked=staked, flat=None, value=None, z=None)
    flat, value = sum(r[field] for r in known) / len(known), sum(r["stake"] * r[field] for r in known) / staked
    matches: dict = {}
    for r in known:  # how much each match pulls the difference
        matches[r["match"]] = matches.get(r["match"], 0.) + r["stake"] * (r[field] - value) / staked - (r[field] - flat) / len(known)
    n = len(matches)
    error = sqrt(n / (n - 1) * sum(x * x for x in matches.values())) if n > 1 else 0.
    return dict(bets=len(known), staked=staked, flat=flat, value=value, z=(value - flat) / error if error > 1e-12 else None)


def judged(rows: list[dict]) -> dict:
    """rows: graded bets with match, start, id, profit, worth and stake."""
    counted = sorted((r for r in rows if r["start"] >= FROM and r["worth"] is not None and r["stake"] is not None), key=lambda r: (r["start"], r["id"]))
    if len(counted) < NEEDED:
        return dict(status="early", bets=len(counted))
    worth, profit = (per_unit(counted[:NEEDED], field) for field in ("worth", "profit"))
    z = worth["z"] or 0.
    return dict(status="better" if z >= SURE and profit["value"] >= profit["flat"] else "worse" if z <= -SURE else "even", bets=NEEDED)
