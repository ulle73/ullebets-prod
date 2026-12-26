"""218. Forecasts for coming matches and the learned price model, once a day (UTC). Runs the frozen research chain unchanged.

    python scripts/forward_v2/train_average_model.py --dry-run             read the database, store nothing
    python scripts/forward_v2/train_average_model.py --from <folder>       use sources already read by scripts/research/forward.py
"""
from __future__ import annotations

import os

os.environ.setdefault("RESEARCH_DATA", "data/v2/average_model")  # before the bench is imported, also in worker processes
os.environ.setdefault("RESEARCH_PROCS", str(min(8, os.cpu_count() or 1)))
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(name, "1")

import argparse
from concurrent.futures import ProcessPoolExecutor
import copy
from datetime import UTC, datetime
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts/research"), str(ROOT / "scripts/offline_v2")]

import e138_odds_partner as e138
import e146_odds_in_filter as e146
import e150_stat_ratings as e150
import e151_odds_and_stats as e151
import e218_average as e218
import forward
import prepare_bench
import prepare_goals
import run_count_model as rc
from ullebets_v2.config import V2Config
from ullebets_v2.ev_model import steady_fit
from ullebets_v2.ev_model.average_model import VERSION, expected_counts
from ullebets_v2.ev_model.research import bench, core, dynamic, odds_style as od, price_blend as pb, ratings as R, ratings_odds as RO, shape, stack
from ullebets_v2.jobs.job_runs import build_job_run_finished_update, build_job_run_started_doc
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.collections import COUNT_MODELS, JOB_RUNS
from ullebets_v2.storage.mongo import get_database
from ullebets_v2.support.added_leagues import ADDED_LEAGUES

steady_fit.install()  # at import, so that the worker processes get it too

# Expected goals tried for every coming match. Log counts are linear in log goals, so three points give the whole relation.
E = float(np.e)
TRIED = {"none": None, **{f"{kind}{i}": (lead, g) for kind, lead in (("early", 48.), ("late", 1.)) for i, g in enumerate(((1., 1.), (E, 1.), (1., E)))}}
KEYS = ["match_key", "day"]
clock = time.time()


def say(text):
    print(f"{(time.time() - clock) / 60:5.1f} min  {text}", flush=True)


def without_added_prices():
    """Prices of the added leagues must not reach the weights of 218 or its proof. Their results do, for the strength of the teams."""
    fixtures, path = bench.load("fixtures"), bench.ARCHIVE / "prices.parquet"
    added = set(fixtures.match_key[fixtures.tournament_id.isin(ADDED_LEAGUES.values()) & (fixtures.start >= forward.BEGIN)])
    prices = pd.read_parquet(path)
    kept = prices[~prices.match_key.isin(added)]
    kept.to_parquet(path, index=False)
    report = json.loads((bench.ARCHIVE / "report.json").read_text(encoding="utf-8"))
    report["files"]["prices"].update(rows=len(kept), sha256=sha256(path.read_bytes()).hexdigest())
    (bench.ARCHIVE / "report.json").write_text(json.dumps(report), encoding="utf-8")
    return len(prices) - len(kept)


def prepare(today):
    """The bench tables, plus one forecast job today for every coming match."""
    rc.FOLDER = bench.DATA / "official"  # the saved 135 rows only exist on the research computer, and are only compared with
    rc.FOLDER.mkdir(exist_ok=True)
    pd.DataFrame(dict(match_key=pd.Series(dtype=str), stat=pd.Series(dtype=str), scope=pd.Series(dtype=str), blend=pd.Series(dtype=float))).to_parquet(rc.FOLDER / "predictions_follow.parquet")
    prepare_bench.main()
    table, jobs = bench.load("matches"), bench.load("jobs")
    coming = table[(table.source == "coming") & (table.start > today) & (table.start < today + 10 * core.DAY)]
    new = coming[["match_key", "start", "league", "named", "home", "away"]].assign(day=today, kickoff=False, at_last=False, at_first=False)
    new = new[~pd.MultiIndex.from_frame(new[KEYS]).isin(pd.MultiIndex.from_frame(jobs[KEYS]))]
    if len(new):
        pd.concat([jobs, new[jobs.columns]]).sort_values(["day", "match_key"], ignore_index=True).to_parquet(bench.DATA / "jobs.parquet", index=False)
        counts = rc.load_counts()
        with ProcessPoolExecutor(int(os.environ["RESEARCH_PROCS"])) as pool:
            # The function shares ten days between ten processes, so nine earlier days come along and are dropped.
            days = pd.concat([new[["match_key"]].assign(observed=today + 1 - k * core.DAY) for k in range(10)], ignore_index=True)
            old = rc.price_forecasts(pool, counts, days, bench.SETTINGS).query("day == @today")
            base = rc.corrected(old, rc.weekly_levels(pool, counts, bench.SETTINGS))
        base = base.merge(old[[*KEYS, "stat", "mh", "ma"]], on=[*KEYS, "stat"], suffixes=("", "_134")).rename(
            columns=dict(mh="h", ma="a", mh_134="h_134", ma_134="a_134", lh="h_league", la="a_league", model_level="level"))
        have = bench.load("baseline")
        pd.concat([have, base[have.columns]], ignore_index=True).to_parquet(bench.DATA / "baseline.parquet", index=False)
    prepare_goals.main()
    return sorted(coming.match_key)


def tried(jobs):
    """The jobs once per entry in TRIED."""
    parts = []
    for name, value in TRIED.items():
        lead, (gh, ga) = value if value else (np.nan, (np.nan, np.nan))
        parts.append(jobs.assign(tried=name, h_now=np.log(gh), a_now=np.log(ga), lead=lead, kind="kambi" if value else None))
    return pd.concat(parts, ignore_index=True)


def by_138(today, keys):
    _, known, _ = od.tables()
    stack.save(e138.run(known)[0], 138, "odds_partner")
    jobs = tried(known[(known.day == today) & known.match_key.isin(keys)])
    every = pd.concat([known[known.kickoff & (known.day <= today)], jobs], ignore_index=True)
    s = od.strengths(od.blocks(every.day, 1))
    expected, _, _ = od.guess(every, s, 1)
    expected = expected[-len(jobs):]
    for stat in core.STATS:
        f, _ = od.style(stat, jobs, expected, s, 1, **e138.CHOSEN[stat])
        yield jobs[["match_key", "tried"]].assign(stat=stat, h=f[:, 0], a=f[:, 1])


def by_146(today, keys):
    a = e146.archive()
    model = e146.learned(a, bench.TEST[0])
    known = a.jobs.assign(tried="", place=np.arange(len(a.jobs)))
    now = known[(known.day == today) & known.match_key.isin(keys)]
    jobs = pd.concat([known, tried(now)], ignore_index=True).sort_values("day", kind="stable", ignore_index=True)
    ahead = a.ahead[jobs.place]
    column = [a.stats.index("odds"), len(a.stats) + a.stats.index("odds")]
    mine = (jobs.tried != "").to_numpy()
    ahead[np.ix_(mine, column)] = np.exp(jobs.loc[mine, ["h_now", "a_now"]].to_numpy(float))
    a.jobs, a.job_row, a.job_day, a.ahead = jobs, jobs.row.to_numpy(), jobs.day.to_numpy(float), ahead
    a.steps = a._steps()
    f = dynamic.forecasts(a, dynamic.filter_model(a, model)[1])
    f["tried"] = np.tile(jobs.tried.to_numpy(), len(core.STATS))
    stack.save(f[f.tried == ""], 146, "odds_in_filter")
    yield f[f.tried != ""][["match_key", "tried", "stat", "h", "a"]]


def by_151(today, keys):
    jobs = bench.load("jobs")
    stack.save(e150.run(jobs)[0], 150, "stat_ratings")
    stack.save(e151.fill(e151.run(jobs)[0]), 151, "odds_and_stats")
    _, known, _ = od.tables()
    now = known[(known.day == today) & known.match_key.isin(keys)]
    options = tried(now)
    every = pd.concat([known[known.kickoff & (known.day <= today)], options], ignore_index=True)
    field = RO.Field(now)
    s = od.strengths(od.blocks(every.day, 1))
    expected = od.guess(every, s, 1)[0][-len(options):]
    use = np.array([i for i, k in enumerate(field.names) if k not in R.RARE])
    learn, style = RO.styles(field, e151.HALF_LIFE, e151.GAMES)
    place = pd.Series(np.arange(len(field.jobs)), index=field.jobs.match_key)
    for name in TRIED:
        part = copy.copy(field)
        chosen = (options.tried == name).to_numpy()
        part.expected = np.empty((len(field.jobs), 2))
        part.expected[place[options.match_key[chosen]].to_numpy()] = expected[chosen]
        for stat in core.STATS:
            eta, _, _ = RO.counts(part, stat, learn, style, e151.RIDGE, use, own_ridge=e151.OWN_RIDGE)
            yield pd.DataFrame(dict(match_key=field.jobs.match_key, tried=name, stat=stat, h=np.exp(eta[:, 0]), a=np.exp(eta[:, 1])))


def made(make, today, keys):
    out = pd.concat(make(today, keys), ignore_index=True)
    say(f"{make.__name__} ready")
    return out


def with_unknown(part, number, today, keys):
    """Two teams outside the team list have no odds relation in 138 and 151. The chain's own stand-in is used, the same whatever the odds say."""
    f = pd.read_parquet(bench.DATA / f"forecasts/{e218.F[number]}.parquet").query("day == @today and match_key in @keys")
    f = f[~f.match_key.isin(part.match_key)][["match_key", "stat", "h", "a"]]
    return pd.concat([part, *(f.assign(tried=name) for name in TRIED)], ignore_index=True)


def relations(parts) -> dict:
    """match -> statistic -> none, early and late. The average of the three forecasts on the log scale."""
    f = pd.concat(parts, keys=range(len(parts)), names=["model"]).reset_index("model")
    f[["h", "a"]] = np.log(f[["h", "a"]])
    whole = f.groupby(["match_key", "stat", "tried"])[["h", "a"]].agg(["mean", "size"])
    if (whole["h"]["size"] != len(parts)).any() or not np.isfinite(f[["h", "a"]].to_numpy()).all():
        raise ValueError("A forecast is missing")
    values, out = {k: (r["h", "mean"], r["a", "mean"]) for k, r in whole.iterrows()}, {}
    for match, stat in sorted({k[:2] for k in values}):
        at = lambda name: np.array(values[match, stat, name])
        saved = dict(none=[float(x) for x in np.exp(at("none"))])
        for kind in ("early", "late"):
            zero = at(f"{kind}0")
            saved[kind] = np.column_stack([zero, at(f"{kind}1") - zero, at(f"{kind}2") - zero]).tolist()
        out.setdefault(match, {})[stat] = saved
    return out


def price_models(today) -> dict:
    """Level per scope, weight and margin for prices taken today, from the first and the last capture of earlier matches."""
    ladders, add_ons, kept = shape.ladders, shape.add_ons, {}

    def with_today(which="last", period="ALL"):
        rows = ladders(which, period)
        extra = rows[rows.stat.isin(list(shape.START_ADD))].drop_duplicates("stat").assign(match_key="today", day=today)
        return pd.concat([rows, extra], ignore_index=True)

    def keep(which="last", **options):
        kept[which] = add_ons(which, **options)
        return kept[which]

    shape.ladders, shape.add_ons = with_today, keep
    # The bet is priced with the spread of the results, Unibet's own ladder is read with the spread it is built with.
    out = {s: dict(team_spread=bench.spread(s), total_spread=bench.spread(s, "all"), team_inner=float(pb.inside([s], ["home"])[0]),
                   total_inner=float(pb.inside([s], ["all"])[0]), stages={}) for s in core.STATS}
    for which in ("first", "last"):
        r = pb.prices(which, refresh=True)
        average = e218.average(r, e218.CHOSEN)
        # Two made-up matches per statistic, priced today and never played, read the solved model at a gap of nothing and of 0.1.
        probe = pd.DataFrame([dict(match_key=f"probe{k}", stat=s, scope=c, day=today, start=today + 9 * core.DAY, fair=10., actual=0., line=9.5, spread=bench.spread(s, c), gap=g)
                              for k, g in enumerate((0., .1)) for s in core.STATS for c in core.SCOPES])
        both = pd.concat([r, probe], ignore_index=True)
        p = pb.model(both, {"snitt": np.r_[average, 10. * np.exp(probe.gap)]})
        p.iloc[:len(r)].to_parquet(pb.FOLDER / f"218_mean3_{which}.parquet", index=False)
        shift = (p["mean"] / p.offset - 1).to_numpy()[len(r):].reshape(2, len(core.STATS), len(core.SCOPES))
        adds = kept[which].query("day == @today").set_index("stat")["add"]
        trained = r[(r.start + core.RELEASE < today)].groupby("stat").match_key.nunique()
        for i, s in enumerate(core.STATS):
            out[s]["stages"][which] = dict(level={c: float(shift[0, i, k]) for k, c in enumerate(core.SCOPES)}, weight=float((shift[1, i] - shift[0, i]).mean() / .1),
                                           add=float(adds[s]) if s in adds else None, matches=int(trained[s]))
    shape.ladders, shape.add_ons = ladders, add_ons
    return out


def goals_known(today) -> pd.DataFrame:
    """match -> h_now, a_now (log expected goals), lead and kind: the goal odds every forecast of the day has seen.

    The odds tables of the chain leave out matches between two teams outside the team list, but 146 reads their odds. 138 and 151 use the
    stand-in there whatever the odds say, so the hours left do not matter and are set to 48.
    """
    now = od.tables()[1].query("day == @today").set_index("match_key")[["h_now", "a_now", "lead", "kind"]]
    rest = bench.load("goals_jobs").query("day == @today and match_key not in @now.index").set_index("match_key")
    return pd.concat([now, pd.DataFrame(dict(h_now=np.log(rest.gh), a_now=np.log(rest.ga), lead=48., kind=rest.kind))])


def same_as_research(matches, today) -> float:
    """The stored relation at the goal odds known now must give the forecasts of the research chain. Largest relative difference."""
    f = [pd.read_parquet(bench.DATA / f"forecasts/{e218.F[n]}.parquet").set_index(bench.KEYS)[["h", "a"]] for n in e218.CHOSEN]
    f = np.exp(sum(np.log(x) for x in f) / len(f)).reset_index().query("day == @today and match_key in @matches")
    now = goals_known(today)
    worst = 0.
    for r in f.itertuples():
        goals, lead = None, 0.
        if r.match_key in now.index:
            j = now.loc[r.match_key]
            goals, lead = (np.exp(j.h_now), np.exp(j.a_now)) if j.kind == "kambi" else None, j.lead
            if goals is None and np.isfinite(j.h_now):
                continue  # opening odds from the other source are weighed in another way and never used for a bet
        mine = expected_counts(matches[r.match_key][r.stat], goals, lead)
        worst = max(worst, abs(mine["home"] / r.h - 1), abs(mine["away"] / r.a - 1))
    return worst


def fit(today) -> dict:
    keys = prepare(today)
    (bench.DATA / "forecasts").mkdir(exist_ok=True)
    say(f"tables ready, {len(keys)} coming matches")
    with ProcessPoolExecutor(3) as pool:
        parts = list(pool.map(made, (by_138, by_146, by_151), [today] * 3, [keys] * 3))
    matches = relations([with_unknown(part, number, today, keys) for part, number in zip(parts, e218.CHOSEN)])
    now = goals_known(today).query("kind == 'kambi'")
    for match, saved in matches.items():  # for the page, until a capture has been read
        saved["goals"] = [float(np.exp(now.h_now[match])), float(np.exp(now.a_now[match]))] if match in now.index else None
    stats = price_models(today)
    say("price models ready")
    worst = same_as_research(matches, today)
    if worst > 1e-3:
        raise ValueError(f"The stored forecasts differ from the research chain by {worst:.1e}")
    return dict(version=VERSION, cutoff=float(today), matches=matches, stats=stats, difference=worst)


def summary(model):
    return dict(matches=len(model["matches"]), difference=model["difference"],
                stats={s: {name: dict(weight=round(.5 + v["weight"], 3), add=v["add"], matches=v["matches"]) for name, v in x["stages"].items()} for s, x in model["stats"].items()})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--from", dest="source", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.source and not args.dry_run:
        parser.error("--from is only for tests, add --dry-run")
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    now = datetime.now(UTC)
    today = int(now.timestamp() // core.DAY * core.DAY)
    run = build_job_run_started_doc(job_name="train_average_model", source_workflow="train-average-model.yml", target_window={}, now=now)
    forward.same_code()
    forward.empty()
    if args.source:
        forward.copy(args.source, args.source / "training")
    else:
        forward.read()
    say(f"sources read, {without_added_prices()} prices of added leagues left out")
    model = fit(today)
    model |= dict(_id=f"{VERSION}:{now:%Y-%m-%d}", fitted_at=datetime.now(UTC))
    if args.output:
        args.output.write_text(json.dumps(model, default=str), encoding="utf-8")
    inserted = 0
    if not args.dry_run:
        db = get_database(config)
        inserted = int(db[COUNT_MODELS].update_one({"_id": model["_id"]}, {"$setOnInsert": {k: v for k, v in model.items() if k != "_id"}}, upsert=True).upserted_id is not None)
        run.update(build_job_run_finished_update(status="succeeded", metrics={"inserted": inserted, **summary(model)})["$set"])
        db[JOB_RUNS].insert_one(run)
    print(json.dumps(dict(model=model["_id"], inserted=inserted, dry_run=args.dry_run, **summary(model)), indent=2))


if __name__ == "__main__":
    main()
