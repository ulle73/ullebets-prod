"""Read local historical receipts only. Fit once per chronological panel."""

import argparse
import hashlib
import joblib
from collections import defaultdict
from datetime import datetime
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from ullebets_v2.odds.market_evidence import excluded_snapshot_keys

BASE = ROOT / "data/v2/clv"
KEY = ["source", "mid", "event", "start", "stat", "period", "scope", "line", "side"]
BAD = excluded_snapshot_keys()


def ts(t):
    return round(datetime.fromisoformat(t).timestamp(), 3)


def inputs():
    data = []
    histories = defaultdict(list)
    scores = {}
    identity = {}
    for number in (81, 82):
        raw = json.loads((BASE / f"rebuilt_{number}/input.json").read_bytes())
        for r in raw["counts"]:
            if number == 82 and r["period"] == "ALL":
                continue
            for team, count in (("home", "h"), ("away", "a")):
                histories[r[team], r["stat"], r.get("period", "ALL")].append(
                    (max(r["available"], r["start"] + 7200), r[count], r["match_key"])
                )
        for r in raw["prices"]:
            if number == 82 and r["period"] == "ALL":
                continue
            snap = r["key"].split("|", 1)[1].rsplit("|", 1)[0]
            if snap in BAD:
                continue
            identity[r["match_key"]] = r["home"], r["away"]
            scores[snap] = r
    for rows in histories.values():
        rows.sort()
    official = {}
    for r in json.loads((BASE / "closing_lines.json").read_bytes()):
        if (
            r["closing_is_official"]
            and r["closing_quality"] == "t10"
            and r["closing_snapshot_label"] == "T_MINUS_10M"
            and r.get("eligible_for_promotion_clv", True)
        ):
            for side in ("over", "under"):
                official[
                    r["match_key"],
                    str(r["event_id"]),
                    r["offer_key"],
                    ts(r["match_start_time"]),
                    ts(r["closing_snapshot_time"]),
                    side,
                ] = r["closing_" + side + "_odds"]
    full = BASE / "all-v2.json"
    snaps = json.loads((full if full.exists() else BASE / "market_snapshots.json").read_bytes())
    league = {r["match_key"]: r["league_key"] for r in snaps}
    events = defaultdict(set)
    for r in snaps:
        events[r["match_key"]].add((str(r["event_id"]), ts(r["match_start_time"])))
    for r in snaps:
        mid, event = r["match_key"], str(r["event_id"])
        start, t = ts(r["match_start_time"]), ts(r["snapshot_time"])
        snap = r["snapshot_key"]
        if (
            snap in BAD
            or r["invalid_for_model"]
            or len(events[mid]) != 1
            or r["source_provider"] != "kambi"
            or t >= start
        ):
            continue
        model = scores.get(snap)
        if model and (model["observed"], model["start"], model["odds"], model["under"]) != (
            t,
            start,
            r["over_odds"],
            r["under_odds"],
        ):
            model = None
        for side in ("over", "under"):
            price = r[side + "_odds"]
            if not price or price <= 1:
                continue
            ok = official.get((mid, event, r["offer_key"], start, t, side)) == price
            data.append(
                (
                    "V2",
                    mid,
                    event,
                    start,
                    r["stat_key"],
                    r["period"],
                    r["scope"],
                    r["line"],
                    side,
                    t,
                    price,
                    ok,
                    r["league_key"],
                    model["created"] if model else np.nan,
                    (model["v6"] if side == "over" else 1 - model["v6"]) if model else np.nan,
                )
            )
    # Local-only fallback for older receipts absent from the three-checkpoint export.
    # Require unique fixture/event/kickoff linkage to V2. Never infer a different line.
    if not full.exists():
        verified = {}
        for file in sorted((BASE / "gaps").glob("*.json")):
            item = json.loads(file.read_bytes())
            mid = item["matchKey"]
            ids = {str(event) for _, event in item["offers"] if event}
            if len(ids) != 1 or mid in events:
                continue
            events[mid].add((ids.pop(), ts(item["startTime"])))
            league[mid] = item["leagueKey"]
            verified[mid] = (
                {offer for offer, _ in item["offers"]},
                {ts(t) for t in item["checkpoints"]},
                {
                    (stat, scope, period, line, side, ts(t), odds)
                    for stat, scope, period, line, side, t, odds in item["quotes"]
                },
            )
        for snap, r in scores.items():
            mid = r["match_key"]
            if len(events[mid]) != 1 or snap.endswith(("T_MINUS_2H", "T_MINUS_30M", "T_MINUS_10M")):
                continue
            ((event, start),) = events[mid]
            if start != r["start"]:
                continue
            for side, price in (("over", r["odds"]), ("under", r["under"])):
                if mid in verified:
                    offers, times, quotes = verified[mid]
                    key = (
                        r["stat"],
                        "total" if r["scope"] == "all" else r["scope"],
                        r.get("period", "ALL"),
                        r["line"],
                        side,
                        r["observed"],
                        price,
                    )
                    if r["offer"] not in offers or r["observed"] not in times or key not in quotes:
                        continue
                if price and price > 1:
                    data.append(
                        (
                            "V2",
                            mid,
                            event,
                            start,
                            r["stat"],
                            r.get("period", "ALL"),
                            "total" if r["scope"] == "all" else r["scope"],
                            r["line"],
                            side,
                            r["observed"],
                            price,
                            False,
                            league[mid],
                            r["created"],
                            r["v6"] if side == "over" else 1 - r["v6"],
                        )
                    )
    frame = pd.DataFrame(
        data, columns=KEY + ["time", "price", "official", "league", "created", "v6"]
    )
    if (BASE / "archive.parquet").exists():
        old = pd.read_parquet(BASE / "archive.parquet")
        frame = pd.concat([old[~old.mid.isin(frame.mid)], frame], ignore_index=True)
    return frame, histories, identity


def clean(frame):
    good = (
        frame[
            (frame.time < frame.start)
            & (frame.price > 1)
            & np.isfinite(frame.price)
            & (frame.line > 0)
            & (frame.line % 1 == 0.5)
        ]
        .dropna(subset=KEY)
        .copy()
    )
    ambiguous = good.groupby(KEY + ["time"]).price.transform("nunique").ne(1)
    return good[~ambiguous].sort_values("time").drop_duplicates(KEY + ["time"])


def decisions(q, panel):
    pool = q.copy()
    pool["ready"] = pool.time
    if panel == "v6":
        pool = pool[pool.v6.between(0, 1) & pool.created.between(pool.time, pool.time + 300)].copy()
        pool["ready"] = pool.created
    pool = pool[pool.start - pool.ready >= 3600].copy()
    pool["offer"] = pool.groupby(KEY[:-1]).ngroup()
    group = pool.groupby(["mid", "time"])
    pool = pool[group.offer.transform("nunique") >= 2].copy()
    pool = pool[pool.time == pool.groupby("mid").time.transform("min")].copy()
    pool["ready"] = pool.groupby("mid").ready.transform("max")
    return pool.reset_index(drop=True)


def settle(pool, q):
    # All rows at the decision are already fixed. A missing match is never replaced.
    last = q.sort_values(["official", "time"]).drop_duplicates(KEY, keep="last")
    a = pool.merge(
        last[KEY + ["price", "time", "official"]],
        how="left",
        on=KEY,
        suffixes=("", "_end"),
        validate="one_to_one",
    )
    valid = (a.time_end > a.ready) & (a.time_end < a.start)
    # A decision after an official receipt can only be graded against a later quote.
    if (~valid & a.official_end).any():
        final = q.sort_values("time").drop_duplicates(KEY, keep="last")
        later = pool[KEY].merge(final[KEY + ["time", "price"]], on=KEY, how="left")
        use = (~valid) & (later.time > a.ready) & (later.time < a.start)
        a.loc[use, "time_end"] = later.time[use]
        a.loc[use, "price_end"] = later.price[use]
        a.loc[use, "official_end"] = False
        valid = valid | use
    a["clv"] = (100 * (a.price / a.price_end - 1)).where(valid)
    a["kind"] = np.where(~valid, "missing", np.where(a.official_end, "official", "last"))
    a["minutes"] = ((a.start - a.time_end) / 60).where(valid)
    return a


def features(a, histories, identity, panel):
    x = a[["stat", "scope", "period", "side", "league", "source"]].copy()
    x["prob"] = 1 / a.price
    x["line"] = a.line
    x["horizon"] = np.log1p((a.start - a.time) / 3600)
    x["odds"] = a.price
    x["hour"] = a.start // 3600 % 24
    x["weekday"] = a.start // 86400 % 7
    x["margin"] = x.prob.groupby(a.offer).transform("sum") - 1
    x["fair"] = x.prob / (x.margin + 1)
    groups = a.groupby(["mid", "stat", "period", "scope", "side"])
    x["n"] = groups.price.transform("size")
    x["rank"] = groups.price.rank(pct=True)
    x["distance"] = a.line - groups.line.transform("median")
    x["balance"] = abs(1 / a.price - 0.5)
    x["market"] = a.stat + "_" + a.period + "_" + a.scope + "_" + a.side
    if panel == "v6":
        x["model"] = a.v6
        x["gap"] = a.v6 - x.fair
        x["edge"] = a.v6 * a.price - 1
    form = []
    for r in a.itertuples():
        teams = identity.get(r.mid, ())
        recent = [
            [v for t, v, m in histories[team, r.stat, r.period] if t < r.time and m != r.mid][-10:]
            for team in teams
        ]
        if len(recent) != 2:
            form.append([0, 0, 0])
            continue
        samples = recent if r.scope == "total" else [recent[int(r.scope == "away")]]
        n = min(map(len, samples))
        diff = (sum(np.mean(z) for z in samples) - r.line) if n else 0
        form.append(
            [n, diff if r.side == "over" else -diff, sum(np.std(z) for z in samples) if n else 0]
        )
    x[["history_n", "line_gap", "dispersion"]] = form
    return x


def split(a):
    games = a.drop_duplicates("mid").sort_values("start")
    days = games.start // 86400
    t1, t2 = [days.iloc[int(len(days) * p)] * 86400 for p in (0.6, 0.8)]
    valid = (a.start >= t1) & (a.start < t2)
    test = a.start >= t2
    train = (a.start < t1) & (a.start + 7200 < a.loc[valid, "time"].min())
    valid &= a.start + 7200 < a.loc[test, "time"].min()
    return train, valid, test


def pick(a, score):
    return (
        a.assign(score=score)
        .sort_values(["mid", "score"] + KEY[4:], ascending=[True, False] + [True] * 5)
        .drop_duplicates(["mid", "offer"])
        .groupby("mid")
        .head(2)
    )


def metric(p):
    ok = p.clv.notna()
    return dict(
        n=len(p),
        pairs=int(ok.sum()),
        coverage=float(ok.mean()),
        mean=p.clv.mean(),
        official=int(p.kind.eq("official").sum()),
        t10=p.loc[p.kind == "official", "clv"].mean(),
        proxy=p.loc[p.kind == "last", "clv"].mean(),
        median_minutes=p.minutes.median(),
        complete=int(p.groupby("mid").clv.count().eq(2).sum()),
    )


def run(q, histories, identity, panel, folder):
    pool = decisions(q, panel)
    x = features(pool, histories, identity, panel)
    a = settle(pool, q)
    train, valid, test = split(a)
    print(
        panel,
        "fixtures",
        a.mid.nunique(),
        "eligible pairs",
        a.clv.count(),
        "of",
        len(a),
        "split",
        [(a.loc[m, "mid"].nunique(), int(a.loc[m, "clv"].count())) for m in (train, valid, test)],
    )
    print(pd.crosstab(a.start.map(lambda t: pd.Timestamp(t, unit="s").strftime("%Y-%m")), a.kind))
    if min(len(a[m]) for m in (train, valid, test)) == 0:
        raise ValueError("Insufficient independent dates")
    fit = train & a.clv.notna()
    cols = pd.get_dummies(x.loc[fit], dtype=float).columns
    xx = pd.get_dummies(x, dtype=float).reindex(columns=cols, fill_value=0).to_numpy(float)
    y = a.loc[fit, "clv"].to_numpy()
    weights = (1 / a.loc[fit].groupby("mid").mid.transform("size")).to_numpy()
    weights /= weights.mean()
    scores = {
        "highest": a.price,
        "favorite": -a.price,
        "balanced": -x.balance,
        "order": np.zeros(len(a)),
        "random": pd.util.hash_pandas_object(a[KEY], index=False).to_numpy(),
        "away_half": (
            (a.stat == "cornerKicks")
            & (a.scope == "away")
            & (a.side == "over")
            & a.period.isin(["1ST", "2ND"])
        ).astype(int),
    }
    if panel == "v6":
        scores["V6"] = x.edge
    ridge = make_pipeline(StandardScaler(), Ridge(alpha=200))
    ridge.fit(xx[fit], y, ridge__sample_weight=weights)
    scores["ridge"] = ridge.predict(xx)
    tree = HistGradientBoostingRegressor(
        max_iter=80,
        max_leaf_nodes=9,
        learning_rate=0.06,
        min_samples_leaf=60,
        l2_regularization=10,
        early_stopping=False,
        random_state=2312,
    )
    tree.fit(xx[fit], y, sample_weight=weights)
    scores["trees"] = tree.predict(xx)
    validation = {k: metric(pick(a[valid], np.asarray(v)[valid])) for k, v in scores.items()}
    ranked = sorted(
        (k for k, m in validation.items() if m["coverage"] >= 0.7 and m["pairs"] >= 30),
        key=lambda k: (-validation[k]["mean"], k),
    )
    winner = ranked[0] if ranked else None
    print("validation selection", winner)
    picks = {k: pick(a[test], np.asarray(v)[test]) for k, v in scores.items()}
    pairs = pd.DataFrame(
        {
            k: g.groupby("mid").clv.mean().where(g.groupby("mid").clv.count() == 2)
            for k, g in picks.items()
        }
    )
    joint = pairs.dropna()
    summary = pd.DataFrame({k: metric(g) for k, g in picks.items()}).T
    summary["validation"] = [validation[k]["mean"] for k in summary.index]
    summary["joint"] = joint.mean()
    print("joint matches", len(joint))
    diagnostic = winner or max(validation, key=lambda k: validation[k]["mean"])
    print("contrast reference", diagnostic, "diagnostic only" if not winner else "validation")
    if diagnostic:
        for k in scores:
            z = (pairs[diagnostic] - pairs[k]).dropna().to_numpy()
            if len(z):
                boot = np.random.default_rng(2312).choice(z, (5000, len(z))).mean(axis=1)
                summary.loc[k, ["paired_n", "delta", "lo", "hi"]] = [
                    len(z),
                    z.mean(),
                    *np.quantile(boot, [0.025, 0.975]),
                ]
    print(summary.round(3).to_string())
    folder.mkdir(exist_ok=True, parents=True)
    joblib.dump({"columns":list(cols), "ridge":ridge, "trees":tree,
                 "validation_choice":winner, "diagnostic_reference":diagnostic},
                folder / f"{panel}-models.joblib", compress=3)
    summary.to_csv(folder / f"{panel}.csv")
    pd.DataFrame(validation).T.to_csv(folder / f"{panel}-validation.csv")
    pd.concat(picks, names=["rule"]).reset_index().to_parquet(folder / f"{panel}-picks.parquet")
    a.assign(
        stage=np.select([train, valid, test], ["train", "validation", "test"], "purged")
    ).to_parquet(folder / f"{panel}-panel.parquet")
    return winner, summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not args.out.resolve().is_relative_to((ROOT / "data/v2").resolve()):
        parser.error("Use a new private data/v2 output folder")
    args.out.mkdir(exist_ok=False, parents=True)
    with threadpool_limits(limits=1):
        quotes, histories, identity = inputs()
        q = clean(quotes)
        normalized = q.sort_values(KEY+["time"]).reset_index(drop=True)
        digest = hashlib.sha256(pd.util.hash_pandas_object(normalized,index=False).values.tobytes()).hexdigest()
        print("normalized price digest",digest)
        (args.out/"prices.sha256").write_text(digest+"\n",encoding="ascii")
        print("clean", len(q), q.mid.nunique(), q.groupby("source").mid.nunique().to_dict())
        for panel in ("prices", "v6"):
            run(q, histories, identity, panel, args.out)
