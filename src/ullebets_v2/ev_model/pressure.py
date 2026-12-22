"""092. Pre-match count models with and without historical pressure statistics."""
from collections import defaultdict

import numpy as np
import pandas as pd
from scipy.special import gammainc, logit
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from ullebets_v2.ev_model.player_signal import compare
from ullebets_v2.ev_model.team_strength import DAY, STATS

EXTRA = ("blockedScoringAttempt", "totalShotsInsideBox", "totalClearance")
FIELDS = STATS + EXTRA
META = ["match_key", "home", "away", "start", "available"]


def complete(counts, details, *, period="ALL", extra_fields=EXTRA):
    """Use only internally consistent histories, separate from evaluation labels."""
    if counts.duplicated(["match_key", "stat"]).any() or details.duplicated(
            ["match_key", "period", "stat"]).any():
        raise ValueError("Duplicate statistics")
    if (not counts.stat.isin(STATS).all() or not details.stat.isin(extra_fields).all()
            or not (counts.available >= counts.start + 10800).all()):
        raise ValueError("Invalid history")
    primary = counts.pivot(index=META, columns="stat", values=["h", "a"])
    periods = details.pivot(index="match_key", columns=["period", "stat"], values=["h", "a"])
    names = ("ALL", "1ST", "2ND")
    if period not in names:
        raise ValueError("Invalid pressure period")
    expected = pd.MultiIndex.from_product([["h", "a"], names, extra_fields], names=periods.columns.names)
    periods = periods.reindex(columns=expected)
    blocks = [periods.xs(p, level="period", axis=1) for p in names]
    good = blocks[0].eq(blocks[1] + blocks[2]).all(axis=1)
    good &= (periods.ge(0) & periods.mod(1).eq(0)).all(axis=1)
    joined = primary.join(blocks[names.index(period)][good], how="inner", on="match_key").dropna()
    for side in ("h", "a"):
        shots = joined[side, "totalShots"]
        joined = joined[(joined[side, "blockedScoringAttempt"] <= shots)
                        & (joined[side, "totalShotsInsideBox"] <= shots)]
    joined.columns = [side + "_" + stat for side, stat in joined.columns]
    out = joined.reset_index()
    if out.match_key.duplicated().any():
        raise ValueError("Conflicting fixture metadata")
    return out


def half_profiles(counts, details):
    """Require the same compatible historical fixtures across the two halves."""
    from ullebets_v2.ev_model.archive_integrity import reconcile

    approved, _ = reconcile(counts)
    full = complete(approved, details)
    halves = {}
    eligible = set(full.match_key)
    for period in ("1ST", "2ND"):
        part = counts[(counts.period == period) & counts.match_key.isin(eligible)]
        halves[period] = complete(part, details, period=period)
        eligible &= set(halves[period].match_key)
    return {p: df[df.match_key.isin(eligible)].copy() for p, df in halves.items()}


class Profiles:
    """Index observations by team and use only games released before a UTC day."""

    def __init__(self, frame, *, archive_fit=False, fields=FIELDS, gap_days=0):
        if gap_days < 0:
            raise ValueError("Negative history gap")
        self.gap = gap_days * DAY
        self.fields = fields
        self.by_team = defaultdict(list)
        for row in frame.sort_values(["start", "match_key"]).itertuples():
            available = row.start + 10800 if archive_fit else row.available
            h = [getattr(row, "h_" + stat) for stat in fields]
            a = [getattr(row, "a_" + stat) for stat in fields]
            for team, values in ((row.home, h + a), (row.away, a + h)):
                self.by_team[team].append((available, row.start, row.match_key, values))

    def recent(self, team, day, key):
        past = [r for r in self.by_team[team] if r[0] < day and r[1] < day - self.gap][-10:]
        if len(past) < 5:
            return None
        if any(r[2] == key for r in past):
            raise ValueError("Fixture leakage")
        return past

    def team(self, team, day, key):
        past = self.recent(team, day, key)
        if past is None:
            return None
        weight = np.exp2((np.array([r[1] for r in past]) - day) / (90 * DAY))
        features = np.average([r[3] for r in past], weights=weight, axis=0)
        return features, max(r[0] for r in past)

    def design(self, fixtures):
        rows = []
        for fixture in fixtures.itertuples():
            home = self.team(fixture.home, fixture.day, fixture.match_key)
            away = self.team(fixture.away, fixture.day, fixture.match_key)
            if home is None or away is None:
                continue
            for venue, own, opp in [(1, home, away), (0, away, home)]:
                row = dict(match_key=fixture.match_key, day=fixture.day, venue=venue,
                           latest_input=max(own[1], opp[1]))
                for prefix, vals in (("own", own[0]), ("opp", opp[0])):
                    for j, field in enumerate(self.fields):
                        row[prefix + "_for_" + field] = vals[j]
                        row[prefix + "_against_" + field] = vals[j + len(self.fields)]
                rows.append(row)
        return pd.DataFrame(rows)


def design_profiles(history, live, quotes, *, fields=FIELDS):
    if (set(history.match_key) & set(quotes.match_key)
            or set(history.match_key) & set(live.match_key)
            or history.available.max() >= quotes.day.min()):
        raise ValueError("Unsafe archive boundary")
    past = history.assign(day=history.start // DAY * DAY)
    train = Profiles(past, archive_fit=True, fields=fields).design(past)
    counts = past.set_index("match_key").loc[train.match_key]
    tests = quotes[["match_key", "home", "away", "day"]].drop_duplicates()
    current = Profiles(pd.concat([history, live], ignore_index=True), fields=fields).design(tests)
    return train, current, counts


def trees(history, live, quotes, *, targets=STATS):
    train, current, counts = design_profiles(history, live, quotes)
    features = ["venue"] + [k for k in train if k.startswith(("own_", "opp_"))]
    simple = [k for k in features if not k.endswith(EXTRA)]
    scores = []
    with threadpool_limits(limits=1):
        for stat in targets:
            y = np.where(train.venue == 1, counts["h_" + stat], counts["a_" + stat])
            forecast = current[["match_key", "day", "venue", "latest_input"]].copy()
            forecast["stat"] = stat
            for name, columns in (("base", simple), ("rich", features)):
                model = HistGradientBoostingRegressor(
                    loss="poisson", max_iter=80, learning_rate=.05, max_leaf_nodes=7,
                    min_samples_leaf=60, l2_regularization=5, early_stopping=False, random_state=92)
                model.fit(train[columns], y)
                forecast[name] = model.predict(current[columns])
            scores.append(forecast)
    return pd.concat(scores, ignore_index=True), len(train)


def features(quotes, scores):
    keys = ["match_key", "day", "stat"]
    frame = quotes.copy()
    for side, venue in (("home", 1), ("away", 0)):
        values = scores[scores.venue == venue].drop(columns="venue")
        frame = frame.merge(values.rename(columns={"base": side + "_base", "rich": side + "_rich",
                                                    "latest_input": side + "_input"}),
                            on=keys, validate="many_to_one")
    frame["latest_input"] = np.maximum(frame.home_input, frame.away_input)
    for model in ("base", "rich"):
        mean = (frame["home_" + model].where(frame.scope != "away", 0)
                + frame["away_" + model].where(frame.scope != "home", 0))
        frame[model] = logit(gammainc(np.floor(frame.line) + 1, mean).clip(1e-6, 1 - 1e-6))
    return frame.assign(delta=frame.rich - frame.base, signal=frame.base - logit(frame.price),
                        total=(frame.scope == "all").astype(float), decision=frame.get("decision", frame.created))


def replay(frame):
    return compare(frame, targets=STATS, indicators=["intercept", "total"],
                   base=["log_price", "signal"], extra=["delta"])
