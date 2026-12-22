"""111. Fixed-participant movements between two verified Kambi receipts."""
from collections import Counter, defaultdict
import math

import pandas as pd
from scipy.special import gammaincinv, logit

from ullebets_v2.ev_model.player_signal import DAY, TARGETS, compare, player_ladders


def rating(line, odds):
    return float(gammaincinv(line // 1000 + 1, 1000 / odds))


def listed_players(raw, roles, stat):
    result = player_ladders(raw["offers"], roles, stat)
    if not result:
        return None
    ladders, owner = result
    groups = {"home": [], "away": []}
    for player, ladder in ladders.items():
        line, odds = min(ladder.items(), key=lambda item: (abs(1000 / item[1] - .5), item[0]))
        groups[owner[player]].append((rating(line, odds), player, line))
    if min(map(len, groups.values())) < 5:
        return None
    top = {side: sorted(items, key=lambda x: (-x[0], str(x[1])))[:5] for side, items in groups.items()}
    return top, owner, ladders


def changes(initial, current, scope):
    top, prior, _ = initial
    _, owners, ladders = current
    if any(owners[k] != prior[k] for k in owners.keys() & prior.keys()):
        return None
    shifts, absences, counts = [], [], []
    for side in (("home", "away") if scope == "all" else (scope,)):
        matched = []
        missing = 0.
        for rate, player, line in top[side]:
            if player not in owners:
                missing += rate
            elif line in ladders[player]:
                matched.append(math.log(rating(line, ladders[player][line]) / rate))
        if len(matched) < 3:
            return None
        shifts.append(math.fsum(matched) / len(matched))
        absences.append(missing / math.fsum(r[0] for r in top[side]))
        counts.append(len(matched))
    return dict(movement=sum(shifts) / len(shifts), missing=sum(absences) / len(absences),
                min_matched=min(counts))


def pairs(prices, receipts, roles):
    rows, opening, cache = [], {}, {}
    audit = defaultdict(Counter)
    for quote in sorted(prices, key=lambda p: (p["observed"], p["key"])):
        stat = quote["stat"]
        when = quote["match_key"], quote["observed"]
        raw = receipts[when]
        if (when, stat) not in cache:
            cache[when, stat] = listed_players(raw, roles[when], stat)
        current = cache[when, stat]
        if not current:
            audit[stat]["no_players"] += 1
            continue
        key = quote["match_key"], stat, quote["scope"], quote["line"]
        if key not in opening:
            opening[key] = (quote, current, raw["event_id"], roles[when])
            audit[stat]["first"] += 1
            continue
        first, players, event, teams = opening[key]
        if (first["created"] >= quote["observed"] or event != raw["event_id"] or teams != roles[when]
                or any(first[k] != quote[k] for k in ("home", "away", "start", "offer"))):
            audit[stat]["identity_or_time"] += 1
            continue
        features = changes(players, current, quote["scope"])
        if features is None:
            audit[stat]["ownership_or_overlap"] += 1
            continue
        rows.append(dict(quote, **features, initial_key=first["key"], initial_price=first["price"],
                         initial_observed=first["observed"], initial_created=first["created"],
                         anchor_move=logit(quote["price"]) - logit(first["price"]),
                         elapsed=math.log1p((quote["observed"] - first["observed"]) / 3600),
                         day=quote["observed"] // DAY * DAY, decision=quote["created"],
                         latest_input=raw["fetched_at"], total=float(quote["scope"] == "all")))
        audit[stat]["matched"] += 1
    frame = pd.DataFrame(rows)
    if not frame.empty:
        frame["under"] = pd.to_numeric(frame.under, errors="raise")
    return frame, dict(audit)


def replay(frame):
    return compare(frame, targets=list(TARGETS), indicators=["intercept", "total"],
                   base=["log_price", "anchor_move", "elapsed"],
                   extra=["movement", "missing"], same_receipt=True)
