"""084: same-receipt three-way win prices versus implied team count rates."""
import math

import numpy as np
from scipy.special import logit
from scipy.stats import skellam

from ullebets_v2.ev_model.player_signal import compare
from ullebets_v2.ev_model.price_coherence import GROUP, triples

TARGETS = {"cornerKicks": 1001159807, "shotsOnGoal": 1002035664}


def dominance(offers, roles, stat):
    return three_way(offers, roles, TARGETS[stat])


def three_way(offers, roles, criterion):
    rows = [o for o in offers if o["criterion"] == criterion and o["kind"] == 2
            and o["lifetime"] == "FULL_TIME" and "OFFERED_PREMATCH" in o["tags"]]
    if len(rows) != 1 or len(rows[0]["outcomes"]) != 3:
        return None
    sides = {p["type"]: p for p in rows[0]["outcomes"]}
    if (set(sides) != {"OT_ONE", "OT_CROSS", "OT_TWO"}
            or roles.get(sides["OT_ONE"]["participantId"]) != "home"
            or roles.get(sides["OT_TWO"]["participantId"]) != "away"
            or sides["OT_CROSS"].get("participantId") is not None):
        return None
    if any(p["status"] != "OPEN" or p.get("line") or not p.get("odds")
           or not math.isfinite(p["odds"]) or p["odds"] <= 1000 for p in sides.values()):
        return None
    implied = {k: 1000 / p["odds"] for k, p in sides.items()}
    return (implied["OT_ONE"] + .5 * implied["OT_CROSS"]) / sum(implied.values())


def discrepancy(prices):
    """Anchor both team intensities to match volume and split tied counts evenly."""
    frame = triples(prices)
    if not frame.dominance.between(0, 1, inclusive="neither").all():
        raise ValueError("Invalid dominance probability")
    groups = frame.groupby(GROUP)
    if (groups.dominance.nunique() != 1).any():
        raise ValueError("Conflicting three-way quote")
    rates = frame.pivot(index=GROUP, columns="scope", values="rate")
    if rates.empty:
        raise ValueError("No complete simultaneous triples")
    home = rates["all"] * rates.home / (rates.home + rates.away)
    away = rates["all"] - home
    reference = skellam.sf(0, home, away) + .5 * skellam.pmf(0, home, away)
    frame["decision"] = groups.created.transform("max")
    frame = frame.join(rates.assign(reference=reference)[["reference"]], on=GROUP, validate="many_to_one")
    frame = frame[frame.scope != "all"].copy()
    frame["is_home"] = (frame.scope == "home").astype(float)
    frame["difference"] = np.where(frame.is_home == 1, 1., -1.) * (
        logit(frame.dominance) - logit(frame.reference))
    return frame


def replay(frame):
    return compare(frame, targets=TARGETS, indicators=["intercept", "is_home"],
                   base=["log_price", "gap", "signal"], extra=["difference"])
