"""115. Workload proxies from actually observed prior matches."""
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from ullebets_v2.ev_model.pressure import DAY, Profiles, design_profiles, features
from ullebets_v2.ev_model.style_matchup import FIELDS, matrices, score_designs

STYLES = ("finalThirdEntries", "totalTackle", "ballRecovery")
KEYS = ["match_key", "day"]


def loads(history, fixtures, design, *, archive_fit=False):
    index = Profiles(history, fields=(), archive_fit=archive_fit)
    visitors = dict(zip(history.match_key, history.away))
    fixture_ids = fixtures[KEYS + ["home", "away", "start"]].drop_duplicates()
    joined = design[KEYS + ["venue", "latest_input"]].merge(
        fixture_ids, on=KEYS, how="left", validate="many_to_one")
    rows = []
    for row in joined.itertuples():
        if not row.day <= row.start:
            raise ValueError("Invalid fixture date")
        values = []
        latest = []
        teams = (row.home, row.away) if row.venue else (row.away, row.home)
        for team in teams:
            past = index.recent(team, row.day, row.match_key)
            if not past:
                raise ValueError("Schedule without style history")
            latest.append(max(r[0] for r in past))
            days = (row.start - np.array([r[1] for r in past])) / DAY
            away = np.array([visitors[r[2]] == team for r in past])
            weight = np.exp2(-days / 4)
            values.extend((weight.sum(), weight[away].sum(), float(days.min() <= 4)))
        if max(latest) != row.latest_input or row.latest_input >= row.day:
            raise ValueError("Schedule and style histories differ")
        rows.append(values)
    return np.array(rows)


def extend_design(train, current, old, new):
    scale = StandardScaler().fit(old)
    fields = [direction + "_" + stat for direction in ("for", "against") for stat in STYLES]

    def values(frame, role):
        return frame[[role + "_" + field for field in fields]].to_numpy()

    style = StandardScaler().fit(values(train, "own"))

    def extra(frame, raw):
        load = scale.transform(raw).clip(-3, 3)
        own, opp = [style.transform(values(frame, role)).clip(-3, 3) for role in ("own", "opp")]
        return np.column_stack([load, load[:, 0] * load[:, 3], own * load[:, [0]], opp * load[:, [3]]])

    return extra(train, old), extra(current, new)


def prepare(history, live, quotes):
    train, current, counts = design_profiles(history, live, quotes, fields=FIELDS)
    old = loads(history, history.assign(day=history.start // DAY * DAY), train, archive_fit=True)
    new = loads(pd.concat([history, live], ignore_index=True), quotes, current)
    with threadpool_limits(limits=1):
        design, test, _ = matrices(train, current)
        extra, future = extend_design(train, current, old, new)
    scores = score_designs(train, current, counts, {
        "base": (design[0], test[0]), "rich": (design[1], test[1]),
        "schedule": (np.column_stack([design[1], extra]), np.column_stack([test[1], future])),
    })
    base = features(quotes, scores.drop(columns="schedule"))
    extended = features(quotes, scores.drop(columns="rich").rename(columns={"schedule": "rich"}))
    updated = extended[["key", "rich"]].rename(columns={"rich": "schedule"})
    frame = base.merge(updated, on="key", validate="one_to_one", how="left")
    return frame.assign(correction=frame.schedule - frame.rich), None
