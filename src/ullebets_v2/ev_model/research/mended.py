"""Matches the archive throws away although everything about them is known (325). Each fault is repaired only when the answer is certain.

    from ullebets_v2.ev_model.research import mended
    log = mended.repair(archive, starts)      patches the archive module in memory, starts = kickoff per match from the fixture list

1. SofaScore sometimes shows 1 for a half that had 0. The halves then add up to one more than the match, and the other half is the match.
2. SofaScore corrected a number after our first capture, so our two databases disagree by a step or two. The later capture is used.
3. The kickoff is missing in the table with results but stands in the fixture list.
The lost matches are not a random draw: only matches where a team had an empty half can be lost by the first fault, and they have few shots.

    mended.strange(r, forecast)               prices that probably belong to another market
"""
from collections import Counter, defaultdict
from datetime import UTC, datetime

import numpy as np

from ullebets_v2.ev_model.research import price_blend as pb
from ullebets_v2.ev_model.research.core import STATS

STEPS = 2  # how far apart two captures of the same number may be and still be a correction
APART, AWAY = .10, .40  # the total against its two teams, and the price against our own count, in logs. Usual at most .02 and .36


def empty_half(shown):
    """Repair fault 1 in place. Returns the statistics that were changed."""
    changed = []
    for s in STATS:
        one, two, full = (list(shown[s, p]) for p in ("1ST", "2ND", "ALL"))
        for i in (0, 1):
            if one[i] + two[i] == full[i] + 1 and 1 in (one[i], two[i]):
                (one if one[i] == 1 else two)[i] = 0  # when both halves show 1 it is not known which one was empty
                changed.append(s)
        shown[s, "1ST"], shown[s, "2ND"] = tuple(one), tuple(two)
    return changed


def repair(archive, starts):
    """Patch the module and return a log that fills up when the archive is built: match keys per fault."""
    log = defaultdict(set)
    consistent, v2, combine = archive._consistent, archive.v2_matches, archive.combine_matches

    def mended_halves(shown):
        if consistent(shown):
            return True
        fixed = bool(empty_half(shown)) and consistent(shown)
        if fixed:
            log["empty half"].add(len(log["empty half"]))  # the check does not know which match it is looking at
        return fixed

    def with_kickoff(results, stats):
        rows = [r if r.get("start_time") or r["match_key"] not in starts else {**r, "start_time": datetime.fromtimestamp(starts[r["match_key"]], UTC)} for r in results]
        log["kickoff"] |= {r["match_key"] for r, old in zip(rows, results) if r is not old}
        return v2(rows, stats)

    def later_wins(legacy, live):
        matches, conflicts = combine(legacy, live)
        left = Counter(conflicts)
        for key in (legacy.keys() & live.keys()) - matches.keys():
            old, new = legacy[key], live[key]
            same = all(old[k] == new[k] for k in ("home", "away", "start"))
            if same and max(abs(a - b) for k in old["counts"] for a, b in zip(old["counts"][k], new["counts"][k])) <= STEPS:
                matches[key] = {**max(old, new, key=lambda m: m["saved"] or 0), "saved": min(m["saved"] for m in (old, new) if m["saved"]), "source": "both"}
                left["counts"] -= 1
                log["corrected"].add(key)
        return matches, {k: v for k, v in left.items() if v}

    archive._consistent, archive.v2_matches, archive.combine_matches = mended_halves, with_kickoff, later_wins
    return log


def strange(r, forecast) -> set:
    """(match, statistic) where the price is probably filed under the wrong market. Of 11 826 old prices one was: a team's corners as the total."""
    if not len(r):
        return set()
    w = r.pivot(index=["match_key", "stat"], columns="scope", values="fair").reindex(columns=["home", "away", "all"]).dropna()
    apart = np.abs(np.log(w["all"] / (w.home + w.away)))
    away = np.abs(np.log(pb.by_scope(r, forecast) / r.fair.to_numpy())) > AWAY
    return set(apart.index[apart > APART]) | set(zip(r.match_key[away], r.stat[away]))
