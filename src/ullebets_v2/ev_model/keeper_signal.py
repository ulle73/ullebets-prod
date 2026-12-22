"""103. Cross-check shots on target with simultaneous scoring and save markets."""
from collections import Counter
import math

import pandas as pd
from scipy.special import gammaincinv

from ullebets_v2.ev_model.player_signal import DAY, compare
from ullebets_v2.ev_model.shot_offers import correct_label, valid_offer

GOALS = {"home": 1001159967, "away": 1001159633, "all": 1001159926}
SAVES = {"home": 2100086018, "away": 2100086017, "all": 2100086019}
OPPOSITE = {"home": "away", "away": "home", "all": "all"}


def companion(raw, scope, *, saves):
    """Return one half-line and over probability, or fail closed on ambiguity."""
    criterion = (SAVES if saves else GOALS)[scope]
    label, separator = ("Goalkeeper Saves", " - ") if saves else ("Total Goals", " by ")
    ladder = {}
    for offer in raw["offers"]:
        if offer["criterion"] != criterion or not valid_offer(raw, offer):
            continue
        if not correct_label(offer["label"], raw["events"][0], scope, label, separator):
            continue
        outcomes = offer["outcomes"]
        line = outcomes[0]["line"] / 1000
        sides = {o["type"]: o["odds"] for o in outcomes}
        expected = {"OT_OVER"} if saves else {"OT_OVER", "OT_UNDER"}
        if (len(sides) != len(outcomes) or sides.keys() != expected
                or len({o["line"] for o in outcomes}) != 1):
            return None
        if ladder.setdefault(line, sides) != sides:
            return None
    if not ladder:
        return None
    probs = [(line, 1000 / sides["OT_OVER"] if saves else sides["OT_UNDER"] / sum(sides.values()))
             for line, sides in sorted(ladder.items())]
    if any(b > a for (_, a), (_, b) in zip(probs, probs[1:])):
        return None
    return min(probs, key=lambda pair: (abs(pair[1] - .5), pair[0]))


def intensity(line, prob):
    return float(gammaincinv(math.floor(line) + 1, prob))


def extract(prices, receipts):
    rows, cache = [], {}
    counts = Counter()
    for p in prices:
        if p["stat"] != "shotsOnGoal":
            continue
        key = p["match_key"], p["observed"]
        raw = receipts[key]
        scope = p["scope"]
        keeper = OPPOSITE[scope]
        if (key, scope) not in cache:
            cache[key, scope] = (companion(raw, scope, saves=False), companion(raw, keeper, saves=True))
        goal, save = cache[key, scope]
        if not goal or not save:
            counts["no_goal" if not goal else "no_save"] += 1
            continue
        direct = intensity(p["line"], p["price"])
        goals, saves = intensity(*goal), intensity(*save)
        rows.append(dict(p, latest_input=raw["fetched_at"], decision=p["created"],
                         day=p["observed"] // DAY * DAY, total=float(scope == "all"),
                         keeper_side=keeper, goal_line=goal[0], goal_prob=goal[1],
                         save_line=save[0], save_prob=save[1], direct=direct,
                         goal_rate=goals, save_rate=saves, goal_share=goals / direct,
                         discrepancy=(goals + saves - direct) / math.sqrt(direct)))
        counts["matched"] += 1
    frame = pd.DataFrame(rows)
    if not frame.empty:
        frame["under"] = pd.to_numeric(frame.under, errors="raise")
    return frame, counts


def replay(frame):
    return compare(frame, targets=["shotsOnGoal"], indicators=["intercept", "total"],
                   base=["log_price", "goal_share"], extra=["discrepancy"], same_receipt=True)
