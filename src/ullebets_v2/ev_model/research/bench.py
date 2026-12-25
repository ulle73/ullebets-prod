"""Shared bench for experiments 137 and later. See docs/research/BÄNK.md.

Three reports, always on the same matches as 135:
  count_report  how well are the team counts forecast (window "dev" for choosing, "test" once per finished idea)
  price_report  what do count forecasts add to the bookmaker's price (same daily refits as 135)
  prob_report   the same comparison for probabilities you made yourself
Every look at the test period is written to data/v2/research/ledger.jsonl, so nobody has to remember how many were tried.
"""
from __future__ import annotations

from datetime import UTC, datetime
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from ullebets_v2.ev_model.research import core
from ullebets_v2.ev_model.research.core import DAY, RELEASE, SCOPES, STATS

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / os.environ.get("RESEARCH_DATA", "data/v2/research")  # forward.py works in a folder of its own
ARCHIVE = DATA / "training" if "RESEARCH_DATA" in os.environ else ROOT / "data/v2/training"
SETTINGS = json.loads(Path(__file__).with_name("settings_135.json").read_text(encoding="utf-8"))  # 135 as it was frozen
stamp = lambda *d: datetime(*d, tzinfo=UTC).timestamp()
DEV, TEST = (stamp(2025, 3, 1), stamp(2025, 11, 28)), (stamp(2025, 11, 28), np.inf)
SHIFT = stamp(2026, 7, 1)  # shots per match rose from here
KEYS = ["match_key", "day", "stat"]
SHORT = dict(cornerKicks="hörnor", shotsOnGoal="skott på mål", totalShots="skott")


def load(name: str) -> pd.DataFrame:
    """matches, jobs, baseline, rows_last, rows_first, captures, stats, shots, incidents, ref_odds, fixtures, meta."""
    return pd.read_parquet(DATA / f"{name}.parquet")


def load_kambi(columns=None) -> pd.DataFrame:
    return pd.concat([pd.read_parquet(f, columns=columns) for f in sorted(DATA.glob("kambi_*.parquet"))], ignore_index=True)


def load_prices() -> pd.DataFrame:
    """All 512,417 stored quotes. Use ladder_ok and observed <= start - 300."""
    return pd.read_parquet(ARCHIVE / "prices.parquet")


def spread(stat: str, scope: str = "home") -> float:
    return SETTINGS[stat]["total_spread" if scope == "all" else "team_spread"]


def compare(difference, draws=5000) -> dict:
    """Mean of a paired match-level difference with 95% bootstrap interval, z and two-sided p. Negative is better."""
    d = np.asarray(difference, float)
    d = d[np.isfinite(d)]
    if len(d) < 10:
        return dict(n=len(d), diff=np.nan, low=np.nan, high=np.nan, z=np.nan, p=np.nan)
    rng = np.random.default_rng(137)
    boot = np.array([d[rng.integers(len(d), size=len(d))].mean() for _ in range(draws)])
    z = d.mean() / (d.std(ddof=1) / np.sqrt(len(d))) if d.std() > 0 else 0.
    return dict(n=len(d), diff=float(d.mean()), low=float(np.quantile(boot, .025)), high=float(np.quantile(boot, .975)), z=float(z), p=float(2 * norm.sf(abs(z))))


def _text(c):
    return f"{c['diff']:+.5f} [{c['low']:+.5f}, {c['high']:+.5f}] z={c['z']:+.2f} n={c['n']}"


def _ledger(number, name, kind, result):
    with open(DATA / "ledger.jsonl", "a", encoding="utf-8") as file:
        file.write(json.dumps(dict(at=datetime.now(UTC).isoformat(timespec="seconds"), number=str(number), name=name, kind=kind, result=result),
                              ensure_ascii=False, default=float) + "\n")


def looks(kind: str | None = None) -> int:
    """How many different models have been judged on the test period so far, all experiments together."""
    path = DATA / "ledger.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    return len({(r["number"], r["name"]) for r in rows if kind in (None, r["kind"])})


def _check(forecasts):
    f = forecasts[[*KEYS, "h", "a"]]
    if f.duplicated(KEYS).any() or not np.isfinite(f[["h", "a"]].to_numpy(float)).all() or (f[["h", "a"]] <= 0).any().any():
        raise ValueError("Forecasts need one positive finite mean per match, day and statistic")
    return f


def count_report(forecasts, number, name, window="dev", leagues=False, quiet=False) -> dict:
    """Team count log loss at the kickoff day against 135 and the league mean. Lower is better."""
    f = _check(forecasts)
    jobs, table, base = load("jobs"), load("matches"), load("baseline")
    low, high = DEV if window == "dev" else TEST
    target = jobs[jobs.kickoff & jobs.named & (jobs.start >= low) & (jobs.start < high)][["match_key", "day", "start", "league"]]
    target = target.merge(base[base.games >= 5], on=["match_key", "day"]).merge(f, on=KEYS, how="left", suffixes=("_135", "")).merge(
        table.set_index("match_key")[[f"{x}_{s}_ALL" for x in "ha" for s in STATS]], left_on="match_key", right_index=True)
    result = {}
    for stat in [s for s in STATS if s in set(f.stat)]:
        r = target[target.stat == stat]
        wanted, r = len(r), r.dropna(subset=["h", "a"])
        yh, ya = r[f"h_{stat}_ALL"].to_numpy(float), r[f"a_{stat}_ALL"].to_numpy(float)
        team = lambda h, a: (core.log_loss(yh, r[h], spread(stat)) + core.log_loss(ya, r[a], spread(stat))) / 2
        total = lambda h, a: core.log_loss(yh + ya, r[h] + r[a], spread(stat, "all"))
        mine, old, league = team("h", "a"), team("h_135", "a_135"), team("h_league", "a_league")
        out = dict(matches=len(r), wanted=wanted, model=float(mine.mean()), m135=float(old.mean()), league=float(league.mean()), vs135=compare(mine - old),
                   total_vs135=compare(total("h", "a") - total("h_135", "a_135")), bias=float((yh + ya).sum() / (r.h + r.a).sum()), bias135=float((yh + ya).sum() / (r.h_135 + r.a_135).sum()))
        late = (r.start >= SHIFT).to_numpy()
        if late.any() and (~late).any():
            out["before_july"], out["since_july"] = compare((mine - old)[~late]), compare((mine - old)[late])
        if leagues:
            out["leagues"] = {k: compare((mine - old)[(r.league == k).to_numpy()])["diff"] for k in sorted(r.league.unique())}
        result[stat] = out
        if not quiet:
            print(f"[{number} {name}] {window} {SHORT[stat]}: {len(r)}/{wanted} matcher, förlust {out['model']:.4f} mot 135 {out['m135']:.4f} liga {out['league']:.4f} | "
                  f"lag mot 135 {_text(out['vs135'])} | totalt {_text(out['total_vs135'])} | utfall/prognos {out['bias']:.3f} (135 {out['bias135']:.3f})"
                  + (f" | före juli {out['before_july']['diff']:+.5f}, efter {out['since_july']['diff']:+.5f}" if "since_july" in out else "")
                  + (f" | ligor { {k: round(v, 4) for k, v in out['leagues'].items()} }" if leagues else ""), flush=True)
    if window != "dev":
        _ledger(number, name, "count", result)
    return result


def _judge(rows, number, name, kind, quiet=False, best=None):
    """rows: the evaluated 135 rows of one statistic plus column `mine` (probability of over)."""
    loss = pd.DataFrame({k: core.binary_loss(rows.y, rows[c]) for k, c in (("mine", "mine"), ("price", "price"), ("control", "control"), ("m135", "blend"))}).groupby(rows.match_key).mean()
    source = rows.groupby("match_key").source.first()
    out = dict(matches=len(loss), rows=len(rows), loss={k: float(v) for k, v in loss.mean().items()}, vs_control=compare(loss.mine - loss.control), vs_price=compare(loss.mine - loss.price),
               vs_135=compare(loss.mine - loss.m135), by_source={k: compare((loss.mine - loss.control)[source == k]) for k in ("app", "v2")})
    if "mine_mean" in rows:
        size = {c: pd.Series(core.log_loss(rows.actual, rows[c], rows.spread), rows.index).groupby(rows.match_key).mean() for c in ("mine_mean", "control_mean", "blend_mean")}
        out["count_vs_control"], out["count_vs_135"] = compare(size["mine_mean"] - size["control_mean"]), compare(size["mine_mean"] - size["blend_mean"])
    sides = pd.concat([rows.assign(win=rows.y, odds=rows.over, ev=rows.mine * rows.over - 1), rows.assign(win=1 - rows.y, odds=rows.under, ev=(1 - rows.mine) * rows.under - 1)]).dropna(subset=["odds"])
    picked = sides[sides.ev > 0].sort_values("ev", ascending=False).drop_duplicates("match_key")
    profit = compare(picked.win * picked.odds - 1)
    out["bets"] = dict(n=len(picked), expected=float(picked.ev.mean()) if len(picked) else None, roi=profit["diff"], low=profit["low"], high=profit["high"])
    if not quiet:
        l = out["loss"]
        print(f"[{number} {name}] pris {SHORT[rows.stat.iloc[0]]}: {len(loss)} matcher, log loss {l['mine']:.5f} | kontroll {l['control']:.5f} 135 {l['m135']:.5f} pris {l['price']:.5f}\n"
              f"   mot kontroll {_text(out['vs_control'])} | mot 135 {_text(out['vs_135'])} | app {out['by_source']['app']['diff']:+.5f} v2 {out['by_source']['v2']['diff']:+.5f}\n"
              + (f"   antal mot kontroll {_text(out['count_vs_control'])} | mot 135 {_text(out['count_vs_135'])}\n" if "mine_mean" in rows else "")
              + (f"   spel {out['bets']['n']}, väntat {out['bets']['expected']:+.3f}, utfall {out['bets']['roi']:+.3f} [{out['bets']['low']:+.3f}, {out['bets']['high']:+.3f}]" if len(picked) else "   inga spel"), flush=True)
    return out


def price_report(forecasts, number, name, which="last", quiet=False, ledger=True) -> dict:
    """What the means add to the price. Same rows, days, minimum history and correction as 135."""
    f = _check(forecasts)
    rows, result = load(f"rows_{which}"), {}
    for stat in [s for s in STATS if s in set(f.stat)]:
        r = rows[rows.stat == stat].merge(f.rename(columns=dict(h="fh", a="fa")), on=KEYS, how="left")
        r["new"] = np.select([r.scope == "home", r.scope == "away"], [r.fh, r.fa], r.fh + r.fa)
        r["new"] = r.new.fillna(r["mean"])  # without a forecast 135 is used
        done = core.walk_forward_counts(r.drop(columns=["control", "blend", "weight", "control_mean", "blend_mean"]), column="new")
        mine = done.set_index(["match_key", "scope"])[["blend", "blend_mean", "weight"]].rename(columns=dict(blend="mine", blend_mean="mine_mean", weight="mine_weight"))
        judged = r.dropna(subset=["blend"]).join(mine, on=["match_key", "scope"])
        result[stat] = _judge(judged, number, name, which, quiet)
        result[stat]["weight"], result[stat]["covered"] = float(done.sort_values("day").weight.iloc[-1]), float(judged.fh.notna().mean())
        if not quiet:
            print(f"   slutvikt {result[stat]['weight']:.2f}, egna prognoser på {result[stat]['covered']:.0%} av raderna", flush=True)
    if ledger:
        _ledger(number, name, f"price_{which}", result)
    return result


def prob_report(probabilities, number, name, which="last", quiet=False, ledger=True) -> dict:
    """Judge your own probability of over (columns match_key, stat, scope, probability) on the 135 rows. Missing rows get the control."""
    p = probabilities[["match_key", "stat", "scope", "probability"]]
    if p.duplicated(["match_key", "stat", "scope"]).any():
        raise ValueError("One probability per match, statistic and scope")
    rows, result = load(f"rows_{which}").dropna(subset=["blend"]), {}
    for stat in [s for s in STATS if s in set(p.stat)]:
        r = rows[rows.stat == stat].merge(p, on=["match_key", "stat", "scope"], how="left")
        covered = float(r.probability.notna().mean())
        result[stat] = _judge(r.assign(mine=r.probability.fillna(r.control).clip(core.CLIP, 1 - core.CLIP)), number, name, which, quiet)
        result[stat]["covered"] = covered
        if not quiet:
            print(f"   egna sannolikheter på {covered:.0%} av raderna", flush=True)
    if ledger:
        _ledger(number, name, f"prob_{which}", result)
    return result


def level_correct(forecasts, half_life=30, matches=20, begin=stamp(2025, 1, 1)) -> pd.DataFrame:
    """135's level correction for any forecasts: recent actual over forecast total in the seven leagues, known before the day."""
    f = _check(forecasts).copy()
    jobs, table = load("jobs"), load("matches").set_index("match_key")
    for stat, part in f.groupby("stat"):
        past = part.merge(jobs[jobs.kickoff & jobs.named & (jobs.start >= begin)][["match_key", "day", "start"]], on=["match_key", "day"])
        past = past.assign(forecast=past.h + past.a, actual=past.match_key.map(table[f"h_{stat}_ALL"] + table[f"a_{stat}_ALL"])).sort_values("start")
        start, made, real = past.start.to_numpy(), past.forecast.to_numpy(), past.actual.to_numpy(float)
        for day, index in part.groupby("day").groups.items():
            n = np.searchsorted(start, day - RELEASE)
            if n:
                w = np.exp2((start[:n] - day) / (half_life * DAY))
                prior = matches * made[:n].mean()
                f.loc[index, ["h", "a"]] *= (w @ real[:n] + prior) / (w @ made[:n] + prior)
    return f


def history(day: float, table: pd.DataFrame) -> pd.DataFrame:
    """Matches whose result was known before the day. Use this for everything you train on."""
    return table[table.start + RELEASE < day]
