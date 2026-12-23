"""139. Rebuild the exact inputs of 134 and 136 and measure their age."""
import json

import duckdb
import numpy as np
import pandas as pd

from run_opening_gap import ROOT, pinned, samples
from run_pressure import OLD
from ullebets_v2.ev_model.distribution_blend import STATS, wide
from ullebets_v2.ev_model.opening_mix import fixtures

FOLDER = ROOT / "data/v2/research_139"
VERIFIED = "ec014908535e8917877cda8660269231795dd940dd010a8cba372a8a3d1eccb3"
MEASURES = ["games", "newest", "weighted_age", "recent", "both_ten", "stale_side"]


def reconstruct(frame, labels):
    queries = frame[["match_key", "day", "home", "away"]].drop_duplicates()
    history = wide(labels.assign(period="ALL"), "ALL")
    with duckdb.connect() as db:
        db.register("quotes", queries)
        db.register("past", history)
        previous = db.sql("""
            WITH sides AS (
                SELECT match_key, day, home team, 'own' role_name FROM quotes
                UNION ALL SELECT match_key, day, away, 'opp' FROM quotes
            )
            SELECT s.match_key, s.day, s.role_name, p.match_key previous_key,
                   p.home=s.team at_home, (s.day-p.start)/86400 AS age, p.* EXCLUDE(match_key)
            FROM sides s JOIN past p ON (p.home=s.team OR p.away=s.team) AND p.available<s.day
            QUALIFY row_number() OVER (PARTITION BY s.match_key,s.day,s.role_name
                                      ORDER BY p.start DESC,p.match_key DESC)<=10
        """).df()
    if previous.match_key.eq(previous.previous_key).any() or (previous.age <= 0).any():
        raise ValueError("Current or future fixture in history")
    previous["w"] = np.exp2(-previous.age / 90)
    previous["recent"] = previous.age < 40
    previous["weighted_age"] = previous.age * previous.w
    features = []
    for stat in STATS:
        for role, at_home in (("for", previous.at_home), ("against", ~previous.at_home)):
            col = f"{role}_{stat}"
            previous[col] = previous.w * np.where(at_home, previous["h_"+stat], previous["a_"+stat])
            features.append(col)
    group = previous.groupby(["match_key", "day", "role_name"])
    rates = group[features + ["weighted_age"]].sum().div(group.w.sum(), axis=0)
    detail = rates.join(group.agg(games=("age", "size"), recent=("recent", "sum"),
                                  newest=("age", "min"), release=("available", "max")))
    if len(detail) != 2 * len(queries) or detail.games.min() < 5:
        raise ValueError("Incomplete history")
    expected = detail[features].unstack("role_name")
    expected.columns = [f"{team}_{feature}" for feature, team in expected.columns]
    expected["latest_input"] = detail.release.groupby(level=[0, 1]).max()
    keys = ["match_key", "day"]
    saved = frame.set_index(keys)[expected.columns]
    rebuilt = expected.reindex(saved.index)
    error = np.abs(saved.to_numpy() - rebuilt.to_numpy()).max()
    if not error < 1e-10:
        raise ValueError(f"History reconstruction mismatch: {error}")
    both = detail.groupby(level=[0, 1])
    daily = both[MEASURES[:4]].mean().assign(both_ten=both.games.min().eq(10),
                                             stale_side=both.recent.min().eq(0))
    per_row = frame[keys].join(daily, on=keys, validate="many_to_one")
    summary = per_row.groupby("match_key")[MEASURES[:4]].mean()
    flags = per_row.groupby("match_key").agg(both_ten=("both_ten", "all"), stale_side=("stale_side", "any"))
    return summary.join(flags), error


def summarize(rows, weights):
    weights = np.asarray(weights, dtype=float)
    means = np.average(rows[MEASURES].to_numpy(dtype=float), weights=weights, axis=0)
    return dict(matches=len(rows), mass=float(weights.sum()), both_ten_n=int(rows.both_ten.sum()),
                stale_side_n=int(rows.stale_side.sum()), **dict(zip(MEASURES, means, strict=True)))


def main():
    FOLDER.mkdir(exist_ok=True)
    old = pd.read_parquet(pinned(ROOT / "data/v2/research_089/verified_counts.parquet", OLD))
    live = pd.read_parquet(pinned(ROOT / "data/v2/research_091/verified_counts.parquet", VERIFIED))
    earlier, first, _, a, b, _ = samples()
    sources = {"earlier": (earlier, a, old.assign(available=old.start + 3*3600)),
               "v2": (first, b, pd.concat([old, live], ignore_index=True))}
    report, groups = {}, {}
    cell = ["league", "window"]
    for era, (frame, leagues, labels) in sources.items():
        stats, error = reconstruct(frame, labels)
        profile = fixtures(frame, leagues).join(stats, validate="one_to_one")
        profile.to_parquet(FOLDER / f"{era}.parquet")
        report[era] = dict(prices=len(frame), max_error=error, all=summarize(profile, np.ones(len(profile))))
        groups[era] = profile[profile.eligible & profile.gain.notna()]
    counts = pd.concat({k: g.groupby(cell).size() for k, g in groups.items()}, axis=1).fillna(0)
    mass = counts.min(axis=1)
    for era, group in groups.items():
        w = (mass / counts[era].replace(0, np.nan)).rename("w")
        paired = group.join(w, on=cell)
        paired = paired[paired.w > 0]
        if not np.isclose(paired.w.sum(), 61) or len(paired) != {"earlier": 242, "v2": 136}[era]:
            raise ValueError("Changed 138 coverage")
        report[era]["paired"] = summarize(paired, paired.w)
    output = json.dumps(report, indent=2, allow_nan=False)
    (FOLDER / "report.json").write_text(output, encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
