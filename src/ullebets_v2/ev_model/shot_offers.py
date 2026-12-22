"""102. Reconcile Kambi full-time shot quotes without inferring an opposite side."""
from collections import Counter, defaultdict
from datetime import datetime

from ullebets_v2.ev_model.player_signal import _team, aligned

SHOTS = {
    1004544389: ("totalShots", "all"), 1004544390: ("totalShots", "home"),
    1004544391: ("totalShots", "away"), 1002035667: ("shotsOnGoal", "all"),
    1002035672: ("shotsOnGoal", "home"), 1002035671: ("shotsOnGoal", "away"),
}
INTERVAL = 2100121908
SUFFIX = " (Settled using Opta data)"


def correct_label(label, event, scope, prefix, separator=" by "):
    if not label:
        return False
    label = label.removesuffix(SUFFIX)
    if scope == "all":
        return label == prefix
    if not label.startswith(prefix + separator):
        return False
    team = _team(label[len(prefix + separator):])
    other = "away" if scope == "home" else "home"
    return bool(team and team == _team(event[scope + "Name"]) and team != _team(event[other + "Name"]))


def valid_offer(raw, offer):
    if (offer["kind"] != 6 or offer["lifetime"] != "FULL_TIME" or offer["order"]
            or "OFFERED_PREMATCH" not in offer["tags"] or offer["event_id"] != raw["event_id"]):
        return False
    for p in offer["outcomes"]:
        if (p["status"] != "OPEN" or type(p["line"]) is not int or p["line"] <= 0
                or p["line"] % 1000 != 500 or type(p["odds"]) is not int or p["odds"] <= 1000
                or not p["changedDate"]):
            return False
        changed = datetime.fromisoformat(p["changedDate"])
        if changed.tzinfo is None or changed.timestamp() > raw["fetched_at"]:
            return False
    return bool(offer["outcomes"])


def shot_prices(raw):
    prices = defaultdict(set)
    rejected = Counter()
    for offer in raw["offers"]:
        if offer["criterion"] not in SHOTS:
            continue
        stat, scope = SHOTS[offer["criterion"]]
        prefix = "Total Shots" if stat == "totalShots" else "Total Shots on Target"
        if not valid_offer(raw, offer):
            rejected["invalid_offer"] += 1
            continue
        if not correct_label(offer["label"], raw["events"][0], scope, prefix):
            rejected["label"] += 1
            continue
        for p in offer["outcomes"]:
            prices[stat, scope, p["line"] / 1000, p["type"]].add(p["odds"] / 1000)
    return prices, rejected


def audit(prices, receipts, snapshots):
    reasons = defaultdict(Counter)
    accepted = []
    by_time = {}
    rejected = Counter()
    for k, raw in receipts.items():
        by_time[k], failures = shot_prices(raw)
        rejected.update(failures)
    for p in prices:
        stat = p["stat"]
        if stat not in ("totalShots", "shotsOnGoal"):
            continue
        key = p["match_key"], p["observed"]
        if key not in receipts:
            reasons[stat]["receipt"] += 1
            continue
        if not aligned(p, snapshots.get(p["key"]), receipts[key]):
            raise ValueError("Mismatched anchor")
        offers = by_time[key]
        line = stat, p["scope"], p["line"]
        over = offers.get((*line, "OT_OVER"))
        if not over:
            reasons[stat]["missing_or_unverified"] += 1
        elif over != {p["odds"]}:
            reasons[stat]["conflict"] += 1
        elif offers.get((*line, "OT_UNDER")):
            reasons[stat]["two_sided"] += 1
        else:
            reasons[stat]["verified_over_only"] += 1
            accepted.append(p)
    return accepted, dict(anchors=dict(reasons), excluded_offers=rejected)
