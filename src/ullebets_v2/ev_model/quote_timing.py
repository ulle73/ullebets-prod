"""129. Source changes at or before one verified pre-match odds receipt."""
from collections import defaultdict
from datetime import datetime

import numpy as np
import pandas as pd

from ullebets_v2.ev_model.player_signal import aligned, compare
from ullebets_v2.ev_model.price_coherence import DAY, GROUP, SCOPES, STATS, triples
from ullebets_v2.odds.mapper import REGULATION_CRITERIA
from ullebets_v2.odds.market_evidence import excluded_snapshot_keys


def changes(receipt):
    found = defaultdict(set)
    for offer in receipt["offers"]:
        identity = REGULATION_CRITERIA.get(str(offer["criterion"]))
        if (not identity or identity[1] != "ALL" or offer["kind"] != 6
                or offer["lifetime"] != "FULL_TIME" or offer["order"]
                or offer["event_id"] != receipt["event_id"] or "OFFERED_PREMATCH" not in offer["tags"]):
            continue
        stat, _, scope = identity
        for outcome in offer["outcomes"]:
            if (outcome["status"] != "OPEN" or outcome["type"] not in ("OT_OVER", "OT_UNDER")
                    or not outcome.get("odds") or not outcome.get("changedDate") or not outcome.get("line")):
                continue
            changed = datetime.fromisoformat(outcome["changedDate"])
            if changed.tzinfo is None or changed.timestamp() > receipt["fetched_at"]:
                continue
            key = (stat, "all" if scope == "total" else scope, outcome["line"] / 1000,
                   outcome["type"], outcome["odds"] / 1000)
            found[key].add(changed.timestamp())
    return found


def align(prices, receipts, snapshots):
    timestamps = {key: changes(receipt) for key, receipt in receipts.items()}
    rows = []
    for p in prices:
        k = p["match_key"], p["observed"]
        if k not in timestamps or p["key"].split("|", 1)[1].rsplit("|", 1)[0] in excluded_snapshot_keys():
            continue
        if not aligned(p, snapshots.get(p["key"]), receipts[k]):
            raise ValueError("Mismatched anchor")
        times = []
        for kind, field in (("OT_OVER", "odds"), ("OT_UNDER", "under")):
            if field == "under" and p["stat"] != "cornerKicks":
                continue
            stamp = timestamps[k][p["stat"], p["scope"], p["line"], kind, p[field]]
            if len(stamp) != 1:
                raise ValueError("Missing or ambiguous source change")
            times.extend(stamp)
        rows.append(dict(p, changed=max(times)))
    return prepare(pd.DataFrame(rows))


def prepare(frame):
    if (not (frame.changed <= frame.observed).all() or not (frame.observed <= frame.created).all()
            or not frame.scope.isin(SCOPES).all()):
        raise ValueError("Invalid source change or receipt")
    groups = frame.groupby(GROUP)
    complete = (groups.scope.transform("size") == 3) & (groups.scope.transform("nunique") == 3)
    result = triples(frame[complete])
    group = result.groupby(GROUP)
    result["decision"] = group.created.transform("max")
    result["age"] = np.log1p((result.observed - result.changed) / 60)
    result["lag"] = np.log1p((group.changed.transform("max") - result.changed) / 60)
    result["interaction"] = result.lag * result.gap
    result = result[result.decision < result.start - 900].copy()
    return result.assign(home_side=(result.scope == "home").astype(float),
                         total=(result.scope == "all").astype(float), latest_input=result.observed,
                         day=result.observed // DAY * DAY, lead=np.log((result.start - result.observed) / 3600))


def replay(frame):
    return compare(frame, targets=STATS, indicators=["intercept", "home_side", "total"],
                   base=["log_price", "gap", "lead"], extra=["age", "lag", "interaction"], same_receipt=True)
