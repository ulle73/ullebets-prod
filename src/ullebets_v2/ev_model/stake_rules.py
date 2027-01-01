"""How much to stake on the bets the paper models already make, by rules tested in research 279, 308, 326 and 388. Standard library only. Places no bets and changes none.

A rule recounts the same bets with other stakes. Nothing is judged on it: the verdicts of the models are about one unit on every bet, and value_stakes.py has its own test.
  flat          1 unit on every bet, for the model that stakes by value itself
  value         value_stakes.py: 1 unit for every 10 percent of value, at most 3
  eighthKelly   an eighth of Kelly and at most 10 percent of the bank a match day. When that is not enough the same value is taken off every bet, so the worst go first (308, 326)
  quarterKelly  a quarter, with the same limit, and then every stake shrinks as much (279)
  fullKelly     all of it, at most 20 percent a match day (279)
  percent       1 percent of the bank on every bet, at most 10 percent a match day (279)
  sameWin       the stake that wins 1 unit (388)
  martingale    1 unit on every bet of a match day, doubled after a day that lost and back to 1 after one that did not (388). Over when the bank cannot cover a day

The bank starts at 100 units, for each list of bets by itself. Kelly and percent go by what the bank is known to hold when the odds are seen, and by what is already staked on
that match day, so a stake never knows of later bets or results. Odds seen within the same hour are one look.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from math import sqrt

from ullebets_v2.ev_model import value_stakes

BANK, OVER = 100., timedelta(hours=3)  # a match that started this long ago is over
SHARES = {"eighthKelly": (.125, .10), "quarterKelly": (.25, .10), "fullKelly": (1., .20), "percent": (None, .10)}  # part of Kelly, most of the bank a match day
PERCENT = .01
RULES = ("flat", "value", "eighthKelly", "quarterKelly", "fullKelly", "percent", "sameWin", "martingale")


def _cut(ev: list[float], weight: list[float], room: float) -> float:
    """The value to take off every bet so that the stakes fit in the room."""
    order = sorted(range(len(ev)), key=lambda i: -ev[i])
    total, worth, cut = 0., 0., 0.
    for n, i in enumerate(order):
        total, worth = total + weight[i], worth + weight[i] * ev[i]
        cut = (worth - room) / total
        if n + 1 == len(order) or cut >= ev[order[n + 1]]:
            break
    return max(cut, 0.)


def _by_bank(bets: list[dict], rule: str) -> list[float]:
    share, cap = SHARES[rule]
    out, used, looks = [0.] * len(bets), defaultdict(float), defaultdict(list)
    for i, b in enumerate(bets):
        looks[b["seen"].replace(minute=0, second=0, microsecond=0)].append(i)
    for hour in sorted(looks):
        bank = BANK + sum(out[i] * b["profit"] for i, b in enumerate(bets) if b["profit"] is not None and b["start"] + OVER <= hour)
        days = defaultdict(list)
        for i in looks[hour]:
            days[bets[i]["start"].date()].append(i)
        for day, group in days.items():
            room = max(cap * bank - used[day], 0.)
            ev = [max(bets[i]["ev"] or 0., 0.) for i in group]
            if share is None:
                stakes = [PERCENT * max(bank, 0.)] * len(group)
            else:
                weight = [share * max(bank, 0.) / (bets[i]["odds"] - 1) for i in group]
                stakes = [w * e for w, e in zip(weight, ev)]
                if rule == "eighthKelly" and sum(stakes) > room:
                    cut = _cut(ev, weight, room)
                    stakes = [w * max(e - cut, 0.) for w, e in zip(weight, ev)]
            shrink = min(1., room / sum(stakes)) if sum(stakes) else 0.
            for i, stake in zip(group, stakes):
                out[i] = stake * shrink
                used[day] += out[i]
    return out


def _days(bets: list[dict]) -> list[list[int]]:
    days = defaultdict(list)
    for i, b in enumerate(bets):
        days[b["start"].date()].append(i)
    return [days[day] for day in sorted(days)]


def _doubling(bets: list[dict]) -> tuple[list[float], datetime | None]:
    """The stakes, and the first match of the day the bank could not cover."""
    out, bank, stake = [0.] * len(bets), BANK, 1.
    for group in _days(bets):
        if bank < stake * len(group):
            return out, min(bets[i]["start"] for i in group)
        for i in group:
            out[i] = stake
        graded = [bets[i]["profit"] for i in group if bets[i]["profit"] is not None]
        bank += stake * sum(graded)
        if graded:
            stake = stake * 2 if sum(graded) < 0 else 1.
    return out, None


def fall(bets: list[dict], stakes: list[float]) -> float:
    """The deepest fall of the bank from its highest point, in units, read after every match day."""
    bank = top = deepest = 0.
    for group in _days(bets):
        bank += sum(stakes[i] * bets[i]["profit"] for i in group if bets[i]["profit"] is not None)
        top = max(top, bank)
        deepest = max(deepest, top - bank)
    return deepest


def staked(bets: list[dict], rule: str) -> tuple[list[float], dict]:
    """bets: start and seen as times, odds, ev, and profit per unit, None until graded. Returns the units on each bet, and what it did to the bank. unstaked: graded bets that got nothing."""
    bets, broke = [{**b, "start": b["start"].astimezone(UTC), "seen": b["seen"].astimezone(UTC)} for b in bets], None
    if rule == "flat":
        stakes = [1.] * len(bets)
    elif rule == "value":
        stakes = [value_stakes.stake(b["ev"]) or 0. for b in bets]
    elif rule == "sameWin":
        stakes = [1 / (b["odds"] - 1) for b in bets]
    elif rule == "martingale":
        stakes, broke = _doubling(bets)
    else:
        stakes = _by_bank(bets, rule)
    graded = [(s, b["profit"]) for s, b in zip(stakes, bets) if b["profit"] is not None]
    return stakes, {"rule": rule, "start": BANK, "bank": BANK + sum(s * p for s, p in graded), "staked": sum(s for s, _ in graded), "fall": fall(bets, stakes),
                    "flatFall": fall(bets, [1.] * len(bets)), "unstaked": sum(s < .005 for s, _ in graded), "broke": broke}


def per_unit(rows: list[tuple[str, float, float]]) -> tuple[float, float | None, float | None]:
    """rows: match, stake and what the bet gave with that stake. Returns the units staked, the yield per unit and its standard error with the match as the unit."""
    total, matches = sum(s for _, s, _ in rows), defaultdict(float)
    if not total:
        return 0., None, None
    average = sum(x for _, _, x in rows) / total
    for match, stake, amount in rows:
        matches[match] += amount - average * stake
    n = len(matches)
    return total, average, sqrt(n / (n - 1) * sum(x * x for x in matches.values())) / total if n > 1 else None
