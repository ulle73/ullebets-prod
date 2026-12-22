"""Player odds as pre-match predictors of team shots. No individual wagers."""
from collections import defaultdict
from datetime import datetime
from functools import lru_cache
import math

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, gammaincinv, logit
from threadpoolctl import threadpool_limits

from ullebets_v2.ev_model.team_strength import DAY
from ullebets_v2.odds.naming import build_alias_map, canonicalize_team_name, normalize_team_name

TARGETS = {"shotsOnGoal": 1002035662, "totalShots": 1004544421}
ALIASES = build_alias_map({})
INDICATORS = ["intercept", "total"]
BASE = ["log_price", "signal"]
EXTRA = ["relative_volume", "concentration", "late_volume"]


def _team(name):
    return normalize_team_name(canonicalize_team_name(name, ALIASES))


def _time(value):
    if not value:
        return None
    t = datetime.fromisoformat(value)
    return t.timestamp() if t.tzinfo else None


def receipt_teams(raw):
    """Fail closed on team inversion, pending starts or ambiguous price times."""
    if len(raw["events"]) != 1:
        return {}
    event = raw["events"][0]
    if (str(event["id"]) != raw["event_id"] or event["state"] != "NOT_STARTED"
            or event["sport"] != "FOOTBALL" or len(event["participants"]) != 2
            or _time(event["start"]) != raw["match_start_time"]
            or raw["fetched_at"] >= raw["match_start_time"]):
        return {}
    roles = {}
    for team in event["participants"]:
        if team["participantType"] != "TEAM" or type(team["home"]) is not bool:
            return {}
        side = "home" if team["home"] else "away"
        if not team.get("participantId") or _team(team["name"]) != _team(event[side + "Name"]):
            return {}
        roles[team["participantId"]] = side
    if set(roles.values()) != {"home", "away"} or _team(event["homeName"]) == _team(event["awayName"]):
        return {}
    for offer in raw["offers"]:
        if offer["event_id"] != raw["event_id"]:
            return {}
        for price in offer["outcomes"]:
            changed = _time(price.get("changedDate"))
            if changed is None or changed > raw["fetched_at"]:
                return {}
    return roles


@lru_cache(maxsize=1024)
def _ordered_teams(names, event_names):
    aliases = build_alias_map({"teams": [{"team_name": name} for name in names]})
    expected = [normalize_team_name(canonicalize_team_name(name, aliases)) for name in names]
    actual = [normalize_team_name(canonicalize_team_name(name, aliases)) for name in event_names]
    return all(expected) and len(set(expected)) == 2 and expected == actual


def aligned(quote, snapshot, raw):
    if not snapshot or not raw or len(raw["events"]) != 1:
        return False
    event = raw["events"][0]
    return (quote["key"] == snapshot["key"] and quote["offer"] == snapshot["offer_key"]
            and quote["stat"] == snapshot["stat_key"] and snapshot["period"] == "ALL"
            and quote["scope"] == ("all" if snapshot["scope"] == "total" else snapshot["scope"])
            and quote["line"] == snapshot["line"] and quote["odds"] == snapshot["over_odds"]
            and snapshot["under_odds"] == quote.get("under") and snapshot["invalid_for_model"] is False
            and snapshot["source_provider"] == "kambi"
            and quote["match_key"] == snapshot["match_key"] == raw["match_key"]
            and quote["observed"] == snapshot["snapshot_time"] == raw["fetched_at"]
            and quote["start"] == snapshot["match_start_time"] == raw["match_start_time"]
            and quote["observed"] <= quote["created"] < quote["start"]
            and snapshot["event_id"] == raw["event_id"]
            and bool(raw["payload_hash"]) and snapshot["raw_payload_hash"] == raw["payload_hash"]
            and _ordered_teams((snapshot["home_team_name"], snapshot["away_team_name"]),
                               (event["homeName"], event["awayName"])))


def player_ladders(offers, roles, stat):
    by_player = defaultdict(dict)
    owner = {}
    for offer in offers:
        if (offer["criterion"] != TARGETS[stat] or offer["kind"] != 127
                or offer["lifetime"] != "FULL_TIME" or "OFFERED_PREMATCH" not in offer["tags"]):
            continue
        for outcome in offer["outcomes"]:
            if outcome["type"] != "OT_OVER" or outcome["status"] != "OPEN":
                continue
            pid = outcome["participantId"]
            side = roles.get(outcome["eventParticipantId"])
            if not side or not pid or owner.setdefault(pid, side) != side:
                return None
            line, odds = outcome["line"], outcome["odds"]
            if not (line and line > 0 and line % 1000 == 500 and odds and odds > 1000):
                return None
            if by_player[pid].setdefault(line, odds) != odds:
                return None
    return by_player, owner


def player_summary(offers, roles, stat):
    ladders = player_ladders(offers, roles, stat)
    if ladders is None:
        return None
    by_player, owner = ladders
    rates = {"home": [], "away": []}
    for player, ladder in by_player.items():
        line, odds = min(ladder.items(), key=lambda item: (abs(1000 / item[1] - .5), item[0]))
        rates[owner[player]].append(float(gammaincinv(line // 1000 + 1, 1000 / odds)))
    if min(map(len, rates.values())) < 5:
        return None
    return {side: sorted(values, reverse=True)[:5] for side, values in rates.items()}


def features(quote, summary):
    sides = ["home", "away"] if quote["scope"] == "all" else [quote["scope"]]
    groups = [summary[side] for side in sides]
    volume = math.fsum(map(sum, groups))
    share = math.fsum(group[0] / sum(group) for group in groups) / len(groups)
    implied = gammaincinv(math.floor(quote["line"]) + 1, quote["price"])
    relative = math.log(volume / implied)
    return dict(relative_volume=relative, concentration=share,
                late_volume=relative if quote["start"] - quote["observed"] <= 4500 else 0.)


def paired_design(train, batch, columns, indicators):
    weight = 1 / train.groupby("match_key").key.transform("size").to_numpy()
    x = train[columns].to_numpy()
    center = np.average(x, axis=0, weights=weight)
    sd = np.sqrt(np.average((x - center) ** 2, axis=0, weights=weight))
    active = sd > 1e-8

    def design(frame):
        scaled = (frame[columns].to_numpy()[:, active] - center[active]) / sd[active]
        return np.column_stack([frame[indicators].to_numpy(), scaled])

    return design(train), design(batch), weight


def predict(train, batch, columns, indicators):
    matrix, test, weight = paired_design(train, batch, columns, indicators)
    offset = train.log_price.to_numpy()
    y = train.y.to_numpy()

    def loss(beta):
        eta = offset + matrix @ beta
        value = weight @ (np.logaddexp(0., eta) - y * eta) + beta @ beta / 2
        return value, matrix.T @ (weight * (expit(eta) - y)) + beta

    opt = minimize(loss, np.zeros(matrix.shape[1]), method="L-BFGS-B", jac=True)
    if not opt.success or not np.isfinite(opt.x).all():
        raise ValueError(f"Price model did not converge: {opt.message}")
    return expit(batch.log_price + test @ opt.x)


def replay(frame):
    return compare(frame.assign(total=(frame.scope == "all").astype(float), decision=frame.created),
                   targets=TARGETS, indicators=INDICATORS, base=BASE, extra=EXTRA)


def compare(frame, *, targets, indicators, base, extra, same_receipt=False):
    """Matched daily test of incremental features using a price offset."""
    frame = frame.assign(intercept=1., log_price=logit(frame.price))
    valid_time = (frame.latest_input == frame.observed if same_receipt
                  else frame.latest_input < frame.day)
    if (frame.key.duplicated().any() or not frame.stat.isin(targets).all()
            or not valid_time.all()
            or not (frame.day == frame.observed // DAY * DAY).all()
            or not ((frame.observed <= frame.created) & (frame.created <= frame.decision)
                    & (frame.decision < frame.start)).all()
            or not np.isfinite(frame[indicators + base + extra]).all().all()):
        raise ValueError("Invalid as-of features")
    with threadpool_limits(limits=1):
        for (stat, day), batch in frame.groupby(["stat", "day"]):
            train = frame[(frame.stat == stat) & (frame.day < day) & (frame.available < day)]
            if train.match_key.nunique() < 50:
                continue
            if not train.y.isin([0, 1]).all() or not (train.available >= train.start + 10800).all():
                raise ValueError("Invalid training label")
            frame.loc[batch.index, "train_end"] = train.available.max()
            frame.loc[batch.index, "control"] = predict(train, batch, base, indicators)
            frame.loc[batch.index, "candidate"] = predict(train, batch, base + extra, indicators)
    if "candidate" not in frame:
        raise ValueError("Insufficient prior games")
    return frame.dropna(subset=["candidate"]).copy()
