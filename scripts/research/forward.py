"""The candidate 218 on matches that had not been played when it was frozen on 25 December 2026. The rules are in docs/research/FRAMÅT.md.

    bash scripts/research/run.sh --slots 4 scripts/research/forward.py check      the whole chain on a copy of the frozen tables must give the saved forecasts
    bash scripts/research/run.sh --slots 4 scripts/research/forward.py pretend    the same with everything after 16 October 2026 blanked, as if those matches were coming
    bash scripts/research/run.sh --slots 4 scripts/research/forward.py refresh    read our own database again, run the chain, save forecasts and bets for coming matches, report
    bash scripts/research/run.sh scripts/research/forward.py                      only the report

Works in data/v2/research_live. The tables the model was chosen on are never touched and nothing is written to the database.
"""
import os

os.environ.setdefault("RESEARCH_DATA", "data/v2/research_live")  # before the bench is imported, also in worker processes

from contextlib import redirect_stdout
from datetime import UTC, datetime
from hashlib import sha256
import io
import json
import shutil
import subprocess
import sys
import time

import numpy as np
import pandas as pd

import e138_odds_partner as e138
import e146_odds_in_filter as e146
import e150_stat_ratings as e150
import e151_odds_and_stats as e151
import e218_average as e218
import e230_value as e230
import e231_corner_value as e231
import e323_proof_without_pull as e323
import prepare_bench
import prepare_goals
from ullebets_v2.ev_model.research import bench, core, dynamic, ladder, mended, mix, odds_style as od, price_blend as pb, stack

BEGIN = bench.stamp(2026, 12, 26)
SAVED = bench.stamp(2026, 12, 25, 8, 42)  # the first saved tips: bets at prices seen earlier were never written down (326)
CHOSEN = bench.ROOT / "data/v2/research"  # the tables the model was chosen on
SHOTS = ["shotsOnGoal", "totalShots"]
TIPS = bench.ROOT / "docs/research/tips"
PRETEND = bench.stamp(2026, 10, 16, 12)
CODE = {  # 135 and the archive belong to another track: stop if they no longer are what the candidate was frozen with
    "src/ullebets_v2/ev_model/count_model.py": "4a4f8565b0aaa74b", "scripts/offline_v2/run_count_model.py": "94f89d2a80bb0097",
    "scripts/offline_v2/build_training_archive.py": "71c1caa940614b89", "src/ullebets_v2/ev_model/training_archive.py": "3f6e60935ce0e354",
    "src/ullebets_v2/ev_model/team_strength.py": "af4a669b47c64169", "src/ullebets_v2/odds/market_evidence.py": "3cf410fc57cef7b8"}


def same_code():
    changed = [f for f, mark in CODE.items() if sha256((bench.ROOT / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:16] != mark]
    if changed:
        raise SystemExit(f"Koden bakom 135 har ändrats sedan frysningen: {changed}. Kopior finns i {CHOSEN / 'frozen_135'}")


def empty():
    bench.ARCHIVE.mkdir(parents=True, exist_ok=True)
    for f in bench.DATA.glob("kambi_*.parquet"):
        f.unlink()


def copy(folder=CHOSEN, archive=bench.ROOT / "data/v2/training"):
    """The sources as they were when the model was chosen, or those of another folder."""
    for f in [*(folder / f"{t}.parquet" for t in ("meta", "stats", "shots", "incidents", "ref_odds", "fixtures")), *folder.glob("kambi_*.parquet")]:
        shutil.copy2(f, bench.DATA)
    shutil.copytree(archive, bench.ARCHIVE, dirs_exist_ok=True)


def read():
    """The same sources from our own database today. Only reads. Coming matches get zeros as results: training never sees a match before it is over."""
    import build_training_archive as build
    import extract_sources
    build.FOLDER, sys.argv[1:] = bench.ARCHIVE, []
    extract_sources.main()
    every = bench.load("fixtures").drop_duplicates("match_key")
    log = mended.repair(build.archive, every.set_index("match_key").start.to_dict())  # matches the archive would lose, mostly with few shots (325)
    combine, now = build.archive.combine_matches, time.time()
    f = every.query("start > @now and start < @now + 10 * 86400")
    meta = bench.load("meta")
    # 146 knows promoted teams by name, so coming matches need names too.
    pd.concat([meta, f[~f.match_key.isin(meta.match_key)][["match_key", "home_name", "away_name"]]]).to_parquet(bench.DATA / "meta.parquet", index=False)

    def with_coming(*sources):
        matches, conflicts = combine(*sources)
        zero = {(s, p): (0, 0) for s in core.STATS for p in ("ALL", "1ST", "2ND")}
        new = {r.match_key: dict(home=str(r.home), away=str(r.away), start=float(r.start), counts=zero, saved=None, source="coming") for r in f.itertuples()}
        return {**new, **matches}, conflicts

    build.archive.combine_matches = with_coming
    with redirect_stdout(io.StringIO()):
        build.main()
    print("lagat i arkivet (325): " + ", ".join(f"{k} {len(v)}" for k, v in sorted(log.items())))


def blank(now):
    """Make the copied sources look as they did at `now`: later matches are coming, later prices do not exist."""
    counts, prices = (pd.read_parquet(bench.ARCHIVE / f"{n}.parquet") for n in ("counts", "prices"))
    later = counts.start > now
    keys = set(counts.match_key[later])
    counts.loc[later, ["h", "a"]], counts.loc[later, "source"] = 0, "coming"
    prices = prices[prices.observed <= now].assign(actual=lambda p: p.actual.where(~p.match_key.isin(keys), 0))
    report = json.loads((bench.ARCHIVE / "report.json").read_text(encoding="utf-8"))
    for name, table in (("counts", counts), ("prices", prices)):
        table.to_parquet(bench.ARCHIVE / f"{name}.parquet", index=False)
        report["files"][name]["sha256"] = sha256((bench.ARCHIVE / f"{name}.parquet").read_bytes()).hexdigest()
    (bench.ARCHIVE / "report.json").write_text(json.dumps(report), encoding="utf-8")
    for name in ("stats", "shots", "incidents", "ref_odds"):
        bench.load(name).query("match_key not in @keys").to_parquet(bench.DATA / f"{name}.parquet", index=False)
    meta = bench.load("meta")
    meta.loc[meta.match_key.isin(keys), ["home_score", "away_score"]] = np.nan
    meta.to_parquet(bench.DATA / "meta.parquet", index=False)
    for f in bench.DATA.glob("kambi_*.parquet"):
        pd.read_parquet(f).query("observed <= @now").to_parquet(f, index=False)


def forecasts():
    jobs, (_, known, _) = bench.load("jobs"), od.tables()
    yield 138, "odds_partner", e138.run(known)[0]
    a = e146.archive()
    yield 146, "odds_in_filter", dynamic.forecasts(a, dynamic.filter_model(a, e146.learned(a, bench.TEST[0]))[1])
    yield 150, "stat_ratings", e150.run(jobs)[0]
    yield 151, "odds_and_stats", e151.fill(e151.run(jobs)[0])


def chain():
    begin = time.time()
    prepare_bench.main()
    prepare_goals.main()
    for number, name, f in forecasts():
        stack.save(f, number, name)
        print(f"{number} klar efter {(time.time() - begin) / 60:.0f} min", flush=True)
    for which in ("first", "last"):
        r = pb.prices(which, refresh=True)
        pb.model(r, {"snitt": e218.average(r, e218.CHOSEN)}).to_parquet(pb.FOLDER / f"218_mean3_{which}.parquet", index=False)
    ladder.quotes(refresh=True)


def verify(until=None, source=CHOSEN, model="218_mean3", names=("138_odds_partner", "146_odds_in_filter", "150_stat_ratings", "151_odds_and_stats")):
    """With `until` only matches that were still to come, on priced days before that day. On the day itself the frozen tables may hold a later price."""
    priced = bench.load("rows_first").query("start > @until and day + 86400 <= @until")[["match_key", "day"]].drop_duplicates() if until else None
    for path in [*(f"forecasts/{n}.parquet" for n in names), *(f"tmp/216/{model}_{w}.parquet" for w in (("first",) if until else ("first", "last")))]:
        old, new = (pd.read_parquet(folder / path) for folder in (source, bench.DATA))
        if until:
            old, new = (t.merge(priced, on=["match_key", "day"]) for t in (old, new))
        keys, values = [k for k in ("match_key", "day", "stat", "scope") if k in old], ["h", "a"] if "h" in old else ["mean", "probability"]
        m = old.merge(new, on=keys, how="outer", suffixes=("", "_ny"), indicator=True)
        print(f"{path}: {len(old)} rader, {(m._merge != 'both').sum()} finns bara på ena stället, största skillnad {max((m[v + '_ny'] / m[v] - 1).abs().max() for v in values):.1e}")


def own(name="218"):
    return mix.mix(e218.CHOSEN) if name.startswith("218") else pd.read_parquet(bench.DATA / "forecasts/257_candidate.parquet")


def sane(rows, which, name="218"):
    """Without markets whose price probably belongs to something else (325). Says so when it happens."""
    r = pb.prices(which)
    bad = mended.strange(r[r.match_key.isin(set(rows.match_key))].reset_index(drop=True), own(name))
    if bad:
        print(f"VARNING: pris på fel marknad, räknas inte: {sorted(bad)}")
    return rows[np.array([k not in bad for k in zip(rows.match_key, rows.stat)], bool)]


def slope(r):
    """What happened on our gap to the price without margin, with one level per statistic and scope. Errors clustered on day."""
    gap = np.log(e218.average(r, e218.CHOSEN) / r.fair.to_numpy())
    level = pd.get_dummies(r.stat + r.scope).to_numpy(float)
    b, v = e231.fit(np.column_stack([gap, level]), (r.actual / r.fair - 1).to_numpy(), (r.fair / r.spread).to_numpy(), r.start // core.DAY)
    return float(b[0]), float(np.sqrt(v[0, 0]))


def report(begin=BEGIN):
    out = dict(at=datetime.now(UTC).isoformat(timespec="minutes"))
    coming = set(bench.load("matches").query("source == 'coming'").match_key)
    for which in ("first", "last"):
        model = pd.read_parquet(pb.FOLDER / f"218_mean3_{which}.parquet")
        rows = bench.load(f"rows_{which}").dropna(subset=["blend"]).query("start >= @begin and match_key not in @coming").merge(model[[*pb.KEY, "probability"]], on=pb.KEY)
        r = sane(pb.prices(which).query("start >= @begin and stat in @SHOTS and match_key not in @coming"), which).reset_index(drop=True)
        out[which] = dict(matcher=int(r.match_key.nunique()))
        if r.match_key.nunique() < 10:
            print(f"{which}: {r.match_key.nunique()} nya matcher med pris på skott, för få")
            continue
        b, e = slope(r)
        out[which].update(lutning=b, fel=e)
        print(f"{which}: {r.match_key.nunique()} nya matcher | lutning på skott och skott på mål {b:+.2f} ± {e:.2f} (z {b / e:+.1f})")
        for name, d in (("alla tre", rows), *((bench.SHORT[s], rows[rows.stat == s]) for s in core.STATS)):
            loss = {k: core.binary_loss(d.y, d[c]) for k, c in (("218", "probability"), ("kontroll", "control"), ("135", "blend"), ("pris", "price"))}
            text = [f"mot {k} {pb.text((loss['218'] - loss[k]).groupby(d.match_key).mean())}" for k in ("kontroll", "135", "pris")]
            out[which][name] = text
            print(f"   {name}: " + ", ".join(text))
    r = e323.rows({"218": mix.mix(e218.CHOSEN)}).query("start >= @begin and stat in @SHOTS and match_key not in @coming")
    if r.match_key.nunique() >= 10:
        b, e = e323.share(r)  # the pull of the first price held apart (323)
        out["rörelse"] = dict(matcher=int(r.match_key.nunique()), andel=float(b), fel=float(e))
        print(f"prisets rörelse på {r.match_key.nunique()} nya matcher med två avläsningar: {b:.0%} av vägen mot 218 (z {b / e:+.1f})")
    quotes = sane(e230.quotes().query("start >= @begin and match_key not in @coming and (start < @BEGIN or start - hours * 3600 >= @SAVED)"), "first")
    bets = e230.best(e230.priced(quotes, pd.read_parquet(pb.FOLDER / "218_mean3_first.parquet"))).query("ev > 0")
    for name, b in (("spel enligt regeln (över på skott och skott på mål)", bets.query("stat in @SHOTS and side == 'over'")), ("hörnor, spelas inte", bets.query("stat not in @SHOTS"))):
        out[name] = dict(antal=len(b), väntat=float(b.ev.mean()) if len(b) else None, utfall=float(b.profit.mean()) if len(b) else None)
        print(f"{name}: {len(b)}" + (f", väntat {b.ev.mean():+.1%}, utfall {e230.interval(b.profit, b.match_key)}" if len(b) else ""))
    return out


def cautious(bets, which="last", trust=.75):
    """What each bet is worth if the truth lies only three quarters of the way from the price to us. Written down beside the bet, decides nothing (327)."""
    b = bets.merge(pb.prices(which)[["match_key", "stat", "scope", "fair"]], on=["match_key", "stat", "scope"], how="left")
    mean = np.exp(trust * np.log(b["mean"]) + (1 - trust) * np.log(b.fair))
    return b.assign(safe=core.over(b.line.to_numpy(), mean.to_numpy(), b.spread.to_numpy()) * b.odds - 1)


def tips(now, folder=TIPS, name="218_mean3"):
    """Counts, probabilities and bets for matches that have not started, saved with the time and the commit."""
    m = bench.load("matches").query("source == 'coming'").set_index("match_key")
    names = bench.load("fixtures").set_index("match_key")
    model = pd.read_parquet(pb.FOLDER / f"{name}_last.parquet").query("match_key in @m.index and start > @now")
    q = sane(ladder.quotes().query("period == 'ALL' and is_last and match_key in @m.index and start > @now"), "last", name)
    bets = cautious(e230.best(e230.priced(q, model)).query("stat in @SHOTS and side == 'over' and ev > 0"))
    clock = lambda t: datetime.fromtimestamp(t, UTC).isoformat(timespec="minutes")
    out = dict(made=clock(now), commit=subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=bench.ROOT).stdout.strip(), matches=[])
    for key, d in model.groupby("match_key", sort=False):
        out["matches"].append(dict(match_key=key, start=clock(m.start[key]), league=m.league[key], home=names.home_name[key], away=names.away_name[key], price_seen=clock(q[q.match_key == key].observed.max()),
                                   expected={f"{r.stat} {r.scope}": round(r.mean_, 2) for r in d.rename(columns=dict(mean="mean_")).itertuples()},
                                   bets=[dict(stat=b.stat, scope=b.scope, over=b.line, odds=b.odds, probability=round(b.p, 4), value=round(b.ev, 4), safe=round(b.safe, 4)) for b in bets[bets.match_key == key].itertuples()]))
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{datetime.fromtimestamp(now, UTC):%Y%m%dT%H%M}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"sparat före avspark: {len(out['matches'])} matcher, {len(bets)} spel")
    for x in out["matches"]:
        for b in x["bets"]:
            print(f"   {x['start']} {x['home']} - {x['away']}: {bench.SHORT[b['stat']]} {b['scope']} över {b['over']} till {b['odds']}, sannolikhet {b['probability']:.0%}, värde {b['value']:+.1%} ({b['safe']:+.1%} om tre fjärdedelar är sant)")


if __name__ == "__main__":
    task = sys.argv[1] if len(sys.argv) > 1 else "report"
    if task != "report":
        same_code()
        empty()
        (read if task == "refresh" else copy)()
        if task == "pretend":
            blank(PRETEND)
        chain()
    if task == "pretend":
        verify(PRETEND)
        tips(PRETEND, bench.DATA / "tips_pretend")
    elif task == "check":
        verify()
        print("rapporten på gamla matcher, från juli 2026, bara för att se att den fungerar:")
        report(bench.SHIFT)
    else:
        if task == "refresh":
            tips(time.time())
        result = report()
        with open(bench.DATA / "forward.jsonl", "a", encoding="utf-8") as file:  # every look is kept
            file.write(json.dumps(result, ensure_ascii=False) + "\n")
