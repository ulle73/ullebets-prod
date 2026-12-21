"""Historic regulation-time shot rates conditional on the score before each attempt."""
from collections import Counter

import numpy as np
import pandas as pd

from ullebets_v2.ev_model.player_signal import TARGETS, compare
from ullebets_v2.ev_model.team_strength import DAY

IDENTITY = ["match_key", "home", "away", "start"]
STATES = ("behind", "tied", "ahead")


def timeline(row, totals):
    """Home perspective. Added-time goals change scores, but not regular-time exposure."""
    events = row["events"]
    if any(e["incidentType"] == "card" and e["incidentClass"] in ("red", "yellowRed")
           for e in events):
        raise ValueError("dismissal")
    periods = [e for e in events if e["incidentType"] == "period"]
    if sorted(str(e["text"]) for e in periods) != ["FT", "HT"]:
        raise ValueError("periods")
    scores = {e["text"]: [e["homeScore"], e["awayScore"]] for e in periods}
    if any(value is not None and value != ft for value, ft in zip(row["score"], scores["FT"], strict=True)):
        raise ValueError("final")
    goals = [e for e in events if e["incidentType"] == "goal"]
    if any(e["incidentClass"] == "ownGoal" for e in goals):
        raise ValueError("own_goal")
    shots = row["shots"]
    if any(type(s["isHome"]) is not bool for s in shots):
        raise ValueError("team")
    h = sum(s["isHome"] for s in shots)
    if (h, len(shots) - h) != totals:
        raise ValueError("shot_count")

    ordered = []
    for s in shots:
        minute, second = s["time"], s["timeSeconds"]
        added = s["addedTime"] or 0
        if not (isinstance(minute, int) and isinstance(second, int) and 1 <= minute <= 90
                and (not added or minute in (45, 90))
                and 0 <= second - 60 * (minute + added - 1) < 60):
            raise ValueError("clock")
        if s["shotType"] not in ("goal", "save", "miss", "block", "post", "blocked-off-line"):
            raise ValueError("shot_type")
        ordered.append(((int(minute > 45), second), s))
    frequencies = Counter(k for k, _ in ordered)
    score = [0, 0]
    elapsed = 0
    seconds, home, away = [0] * 3, [0] * 3, [0] * 3
    for half, label in enumerate(("HT", "FT")):
        boundary = 2700 * (half + 1)
        for key, s in sorted(ordered, key=lambda pair: pair[0]):
            if key[0] != half:
                continue
            state = 1 + (score[0] > score[1]) - (score[0] < score[1])
            clock = min(boundary, key[1])
            seconds[state] += clock - elapsed
            elapsed = clock
            if not s["addedTime"]:
                (home if s["isHome"] else away)[state] += 1
            if s["shotType"] == "goal":
                if frequencies[key] != 1 or s["goalType"] == "own":
                    raise ValueError("ambiguous_goal")
                score[int(not s["isHome"])] += 1
                if not any([e["homeScore"], e["awayScore"]] == score and e["time"] == s["time"]
                           and e["isHome"] == s["isHome"] for e in goals):
                    raise ValueError("progression")
        state = 1 + (score[0] > score[1]) - (score[0] < score[1])
        seconds[state] += boundary - elapsed
        elapsed = boundary
        if scores[label] != score:
            raise ValueError("period_score")
    if len(goals) != sum(score) or sum(seconds) != 5400 or min(seconds) < 0:
        raise ValueError("timeline")
    return tuple(seconds + home + away)


def verified_history(events, counts):
    references = {tuple(r[k] for k in IDENTITY): r for r in counts.to_dict("records")}
    if len(references) != len(counts):
        raise ValueError("Duplicate reference totals")
    audit = Counter()
    accepted = []
    seen = set()
    for row in sorted(events, key=lambda r: r["available"]):
        identity = tuple(row[k] for k in IDENTITY)
        reference = references.get(identity)
        if reference is None:
            audit["no_reference"] += 1
            continue
        if row["match_key"] in seen:
            audit["duplicate"] += 1
            continue
        try:
            stats = timeline(row, (reference["h"], reference["a"]))
        except ValueError as exc:
            audit[str(exc)] += 1
            continue
        seen.add(row["match_key"])
        accepted.append((*identity, max(row["available"], reference["available"]), *stats))
    columns = [f"{key}_{state}" for key in ("seconds", "home", "away") for state in STATES]
    return pd.DataFrame(accepted, columns=IDENTITY + ["available", *columns]), dict(audit)


def profiles(previous, day):
    if previous.empty or not (previous.available < day).all():
        raise ValueError("History must be strictly earlier")
    age = (day - previous.start.to_numpy()) / (180 * DAY)
    weight = np.exp2(-age)
    ids, index = np.unique(np.r_[previous.home, previous.away], return_inverse=True)
    time = previous[[f"seconds_{s}" for s in STATES]].to_numpy() / 5400.
    h = previous[[f"home_{s}" for s in STATES]].to_numpy()
    a = previous[[f"away_{s}" for s in STATES]].to_numpy()
    # The defending team's score state is reversed relative to the attacker's.
    games = np.vstack([time, time[:, ::-1]])
    for_team = np.vstack([h, a[:, ::-1]])
    against = np.vstack([a, h[:, ::-1]])
    weights = np.tile(weight, 2)

    def totals(array):
        values = np.column_stack([array, array.sum(axis=1)])
        return np.column_stack([np.bincount(index, weights=weights * col) for col in values.T])

    exposure = totals(games)
    rates = {}
    for kind, array in (("for", for_team), ("against", against)):
        attempts = totals(array)
        total_time = exposure.sum(axis=0)
        overall = attempts[:, -1].sum() / total_time[-1]
        league = np.divide(attempts.sum(axis=0), total_time,
                           out=np.full(4, overall), where=total_time > 0)
        smoothed = (attempts + 5 * league) / (exposure + 5)
        for j, state in enumerate((*STATES, "all")):
            rates[kind + "_" + state] = smoothed[:, j]
    return pd.DataFrame(dict(games=np.bincount(index), **rates), index=ids)


def project(batch, previous, day):
    rates = profiles(previous, day)
    home = rates.reindex(batch.home).set_axis(batch.index)
    away = rates.reindex(batch.away).set_axis(batch.index)
    ready = (home.games >= 5) & (away.games >= 5)
    forecast = {}
    for attack, defend in (("behind", "ahead"), ("ahead", "behind"), ("tied", "tied"), ("all", "all")):
        h = (home["for_" + attack] + away["against_" + defend]) / 2
        a = (away["for_" + attack] + home["against_" + defend]) / 2
        forecast[attack] = h.where(batch.scope != "away", 0) + a.where(batch.scope != "home", 0)
    return batch.assign(
        shot_rate=forecast["all"], tied_change=forecast["tied"] - forecast["all"],
        pressure_change=forecast["behind"] - forecast["ahead"],
        latest_event=previous.available.max(),
    )[ready]


def replay(frame):
    if not (frame.latest_event < frame.day).all():
        raise ValueError("Future event")
    return compare(frame.assign(total=(frame.scope == "all").astype(float), decision=frame.created),
                   targets=TARGETS, indicators=["intercept", "total"],
                   base=["log_price", "signal", "shot_rate"], extra=["tied_change", "pressure_change"])
