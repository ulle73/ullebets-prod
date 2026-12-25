"""136. Paper bets from the count model on every price capture of new matches.

Pure functions. A decision is stored once, before kickoff, and never changed.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime

import numpy as np
import pandas as pd

from ullebets_v2.ev_model import average_model, closing_move, count_model as cm
from ullebets_v2.ev_model.count_bet_rules import AVERAGE, LAST, VERSION, weights, window
from ullebets_v2.ev_model.team_strength import DAY, STATS
from ullebets_v2.ev_model.training_archive import epoch, price_frame, v2_prices
from ullebets_v2.odds.market_evidence import excluded_market

FRESH = 3 * 3600
MODEL_AGE = 3 * DAY
MIN_GAMES = 5


def league_name(home: str, away: str, support: dict, known: set) -> str:
    """The league as the training archive names it. Unknown pairs become cup or other."""
    shared = set(support.get(home, ())) & set(support.get(away, ()))
    if len(shared) == 1:
        return shared.pop()
    return "cup" if home in known or away in known else "other"


def fixture_frame(fixtures: list[dict], model: dict) -> pd.DataFrame:
    known = set(model["known"])
    rows = []
    for f in fixtures:
        home, away = (str(f.get(f"{side}_team_key") or "").partition(":")[2] for side in ("home", "away"))
        if home and away:
            rows.append(dict(match_key=f["match_key"], home=home, away=away, league=league_name(home, away, model["support"], known)))
    return pd.DataFrame(rows, columns=["match_key", "home", "away", "league"])


def team_means(model: dict, fixtures: pd.DataFrame) -> pd.DataFrame:
    """Expected count for both teams in every statistic at the current level."""
    parts = {}
    for s in STATS:
        saved = model["stats"][s]
        parts[s] = cm.forecast(dict(base=saved["base"], league=pd.DataFrame.from_dict(saved["leagues"], orient="index", columns=[0, 1]),
                                    teams=pd.DataFrame.from_dict(saved["teams"], orient="index", columns=["attack", "defence", "games"])), fixtures)
    result = []
    for s in STATS:
        h, a = cm.blend_means(parts, s, np.array(model["stats"][s]["beta"]))
        level = model["stats"][s]["level"]
        result.append(pd.DataFrame(dict(match_key=fixtures.match_key, stat=s, mh=h * level, ma=a * level, games=parts[s].games)))
    return pd.concat(result, ignore_index=True)


def quotes(snapshots: list[dict], starts: dict) -> pd.DataFrame:
    """Stored prices in the same shape, and through the same checks, as the training archive."""
    rows, _ = v2_prices(snapshots, excluded_market)
    matches = {key: dict(start=epoch(start), counts=defaultdict(lambda: (0, 0))) for key, start in starts.items()}
    if not rows:
        return pd.DataFrame()
    frame, _ = price_frame([r for r in rows if r[0] in matches], matches)
    return frame.drop(columns="actual")


def decision_id(match_key: str, stat: str, stage: str, observed: float, version: str = VERSION) -> str:
    return f"{version}:{match_key}:{stat}:{stage}" + (f":{int(observed)}" if stage == "last" else "")


def due(prices: pd.DataFrame, existing: set, now: float, version: str = VERSION) -> list[tuple]:
    """Captures that need a decision: the fresh first one, one per later time window, and every one in the last window."""
    if prices.empty:
        return []
    usable = prices[(prices.period == "ALL") & prices.ladder_ok & prices["observed"].le(now) & prices.start.gt(now)
                    & prices["observed"].le(prices.start - 300)]
    jobs = []
    for (match, stat), group in usable.groupby(["match_key", "stat"]):
        first = group["observed"].min()
        if now - first <= FRESH:
            jobs.append((match, stat, "first", first))
        # The first capture already stands for its own window.
        taken = {window(group.minutes_before[group["observed"].eq(first)].iloc[0]), "last"}
        for observed, minutes in sorted(set(zip(group["observed"], group.minutes_before))):
            name = window(minutes)
            if now - observed <= FRESH and name not in taken:
                taken.add(name)
                jobs.append((match, stat, name, observed))
        last = group[group.minutes_before.between(*LAST)]
        if len(last):
            jobs.append((match, stat, "last", last["observed"].max()))
    return [j for j in jobs if decision_id(*j, version) not in existing]


def forecasts(prices: pd.DataFrame, means: pd.DataFrame, model: dict, stage: str) -> pd.DataFrame:
    """All scopes from one capture per match and statistic, with chance and expected value."""
    rows = cm.near_even(prices).merge(means, on=["match_key", "stat"], validate="many_to_one")
    rows = rows[rows.games >= MIN_GAMES].reset_index(drop=True)
    rows["mean"] = cm.by_scope(rows, rows.mh, rows.ma)
    rows["spread"] = [model["stats"][s]["total_spread" if scope == "all" else "team_spread"] for s, scope in zip(rows.stat, rows.scope)]
    for column in ("market_mean", "blend", "blend_mean", "control", "control_mean"):
        rows[column] = np.nan
    for spread, part in rows.groupby("spread"):
        rows.loc[part.index, "market_mean"] = cm.implied_mean(part.line.to_numpy(), part.price.to_numpy(), spread)
    for s, part in rows.groupby("stat"):
        for name in ("blend", "control"):
            rows.loc[part.index, [name + "_mean", name]] = cm.correct(part, model["stats"][s]["stages"][weights(stage)][name]).to_numpy()
    rows["ev_over"], rows["ev_under"] = rows.blend * rows.over - 1, (1 - rows.blend) * rows.under - 1
    return rows


def choose(rows: pd.DataFrame) -> dict | None:
    """The best positive expected value among scopes and sides."""
    options = []
    for r in rows.itertuples():
        for side, odds, chance, ev in (("over", r.over, r.blend, r.ev_over), ("under", r.under, 1 - r.blend, r.ev_under)):
            if ev > 0:
                options.append(dict(scope=r.scope, side=side, line=float(r.line), odds=float(odds), probability=float(chance), ev=float(ev),
                                    expected=float(r.blend_mean), market_expected=float(r.market_mean)))
    return min(options, key=lambda o: (-o["ev"], o["scope"])) if options else None


def record(f: dict, model: dict, job: tuple, now: datetime, **result) -> dict:
    match, stat, stage, observed = job
    return dict(
        _id=decision_id(*job, model["version"]), version=model["version"], model_key=model["_id"], match_key=match, stat_key=stat,
        stage=stage, observed_at=datetime.fromtimestamp(observed, UTC), created_at=now, match_start_time=f["start_time"],
        home_team_key=f["home_team_key"], away_team_key=f["away_team_key"],
        home_team_name=f.get("home_team_name"), away_team_name=f.get("away_team_name"), league_name=f.get("league_name"), **result)


def average_decisions(prices: pd.DataFrame, fixtures: list[dict], model: dict, existing: set, now: datetime, goals) -> list[dict]:
    """218 on the same captures. goals(match, observed) gives the expected goals in the odds of that capture."""
    if not average_model.current(model, now):
        raise RuntimeError("The average model is missing or too old")
    info, result = {f["match_key"]: f for f in fixtures}, []
    for job in due(prices, existing, now.timestamp(), AVERAGE):
        match, stat, stage, observed = job
        saved = model["matches"].get(match)
        if saved is None:  # not in the schedule last night, or two teams we know nothing about
            continue
        capture = prices[(prices.match_key == match) & (prices.stat == stat) & (prices["observed"] == observed) & (prices.period == "ALL") & prices.ladder_ok]
        rows = [{k: None if isinstance(v, float) and np.isnan(v) else v for k, v in r.items()} for r in capture[["scope", "line", "over", "under"]].to_dict("records")]
        result.append(record(info[match], model, job, now, closing_tip=None, **average_model.decide(
            stat, rows, saved, model["stats"][stat], goals(match, observed), float(capture.minutes_before.iloc[0]) / 60, stage)))
    return result


def decisions(prices: pd.DataFrame, fixtures: list[dict], model: dict, existing: set, now: datetime) -> list[dict]:
    clock = now.timestamp()
    if model["version"] != VERSION or not 0 <= clock - model["cutoff"] <= MODEL_AGE:
        raise RuntimeError("Count model is missing or too old")
    jobs = due(prices, existing, clock)
    if not jobs:
        return []
    info = {f["match_key"]: f for f in fixtures}
    frame = fixture_frame([info[key] for key in dict.fromkeys(j[0] for j in jobs)], model)
    means = team_means(model, frame)
    result = []
    for match, stat, stage, observed in jobs:
        capture = prices[(prices.match_key == match) & (prices.stat == stat) & (prices["observed"] == observed)]
        rows = forecasts(capture, means, model, stage)
        f = info[match]
        columns = ["scope", "line", "over", "under", "price", "market_mean", "mean", "blend_mean", "blend", "control_mean", "control"]
        saved = [{k: None if isinstance(v, float) and np.isnan(v) else v for k, v in r.items()} for r in rows[columns].to_dict("records")]
        result.append(record(
            f, model, (match, stat, stage, observed), now, quotes=saved, bet=choose(rows),
            closing_tip=closing_move.choose(rows, (model.get("closing") or {}).get(stat)) if stage == "first" else None,
            reason=None if len(rows) else "too_few_matches_or_prices"))
    return result
