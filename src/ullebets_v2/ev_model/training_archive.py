"""Combine legacy `app` and V2 history into one leakage-aware training archive.

Pure functions only. Ambiguous evidence is excluded and counted, never repaired.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from fractions import Fraction
import math

import numpy as np
import pandas as pd

from ullebets_v2.ev_model.archive_integrity import PERIODS, _read_copy
from ullebets_v2.ev_model.team_strength import STATS
from ullebets_v2.ev_model.training_receipts import stat_items
from ullebets_v2.settlement.common import normalize_scope

MARKET = ["match_key", "stat", "period", "scope"]
# The legacy job labelled every other snapshot type after the fact.
LEGACY_TYPES = ("forward", "closing")
LAST_PRICE = (4.5, 30.5)


def epoch(value):
    if value is None:
        return None
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if value.tzinfo is None:
        raise ValueError("Naive source time")
    return value.timestamp()


def _consistent(shown):
    return (all(shown[s, "1ST"][i] + shown[s, "2ND"][i] == shown[s, "ALL"][i] for s in STATS for i in (0, 1))
            and all(shown["shotsOnGoal", p][i] <= shown["totalShots", p][i] for p in PERIODS for i in (0, 1)))


def legacy_matches(rows):
    """Resolve repeated team files to one verified record per fixture."""
    copies, matches, audit = defaultdict(list), {}, Counter()
    for row in rows:
        if row.get("matchId") is not None:
            copies[f"sofascore:{row['matchId']}"].append(row)
    for key, group in copies.items():
        identities = {(str(r["homeTeamId"]), str(r["awayTeamId"]), int(r["timestamp"])) for r in group
                      if r.get("homeTeamId") and r.get("awayTeamId") and r.get("timestamp")}
        if len(identities) != 1:
            audit["identity"] += 1
            continue
        evidence, verified, conflict = None, set(), False
        for row in group:
            items = stat_items(row.get("matchDetails"))
            if not items:
                continue
            shown, clean = _read_copy([i for i in items if i[1] in PERIODS])
            if not shown or (evidence is not None and shown != evidence):
                conflict = True
                break
            evidence = shown
            verified |= clean
        extra = any(i[1] not in PERIODS for r in group for i in stat_items(r.get("matchDetails")))
        status = ("extra_time" if extra else "ambiguous" if conflict else "no_statistics" if evidence is None
                  else "uncorroborated" if verified != set(STATS)
                  else "verified" if _consistent(evidence) else "contradiction")
        audit[status] += 1
        if status == "verified":
            home, away, start = identities.pop()
            saved = [epoch(r["savedAt"]) for r in group if r.get("savedAt")]
            matches[key] = dict(home=home, away=away, start=float(start), counts=evidence,
                                saved=min(saved) if saved else None)
    return matches, dict(audit)


def v2_matches(results, stats):
    values, conflicts = defaultdict(dict), set()
    for row in stats:
        scope, value = normalize_scope(row["scope"]), row.get("actual_value")
        if value is None or row["period"] not in PERIODS or scope not in ("home", "away"):
            continue
        side = values[row["match_key"]].setdefault((row["stat_key"], row["period"]), {})
        if side.setdefault(scope, value) != value:
            conflicts.add(row["match_key"])
    matches, audit = {}, Counter()
    for row in results:
        key, sides = row["match_key"], values.get(row["match_key"], {})
        ids = [str(row.get(f"{side}_team_key") or "").partition(":")[2] for side in ("home", "away")]
        start, fetched = row.get("start_time"), row.get("fetched_at")
        complete = {(s, p) for s in STATS for p in PERIODS} <= sides.keys() and all(len(v) == 2 for v in sides.values())
        if key in conflicts or key in matches:
            audit["ambiguous"] += 1
        elif row.get("home_score") is None or row.get("away_score") is None:
            audit["unfinished"] += 1
        elif not all(ids) or not start or not fetched or fetched <= start:
            audit["identity"] += 1
        elif not complete:
            audit["no_statistics"] += 1
        else:
            shown = {k: (v["home"], v["away"]) for k, v in sides.items()}
            if not _consistent(shown):
                audit["contradiction"] += 1
                continue
            audit["verified"] += 1
            matches[key] = dict(home=ids[0], away=ids[1], start=epoch(start), counts=shown, saved=epoch(fetched))
    return matches, dict(audit)


def combine_matches(legacy, live):
    """Agreeing sources become one match. Disagreement removes the match entirely."""
    combined, conflicts = {}, Counter()
    for key in sorted(legacy.keys() | live.keys()):
        old, new = legacy.get(key), live.get(key)
        if old and new:
            same = (old["home"], old["away"]) == (new["home"], new["away"])
            if not same or old["start"] != new["start"] or old["counts"] != new["counts"]:
                reason = "teams" if not same else "kickoff" if old["start"] != new["start"] else "counts"
                conflicts[reason] += 1
                continue
        chosen = new or old
        saved = [m["saved"] for m in (old, new) if m and m["saved"]]
        combined[key] = {**chosen, "saved": min(saved) if saved else None,
                         "source": "both" if old and new else "v2" if new else "app"}
    return combined, dict(conflicts)


def count_frame(matches, leagues):
    rows = []
    for key, match in matches.items():
        shared = leagues.get(match["home"], set()) & leagues.get(match["away"], set())
        league = next(iter(shared)) if len(shared) == 1 else None
        for (stat, period), (h, a) in match["counts"].items():
            rows.append(dict(match_key=key, league=league, start=match["start"], home=match["home"],
                             away=match["away"], stat=stat, period=period, h=int(h), a=int(a),
                             source=match["source"], saved=match["saved"]))
    return pd.DataFrame(rows).sort_values(["start", "match_key", "stat", "period"]).reset_index(drop=True)


def legacy_prices(docs):
    rows, audit = [], Counter()
    for doc in docs:
        for snapshot in doc.get("snapshots") or []:
            if snapshot.get("type") not in LEGACY_TYPES:
                audit["other_snapshot_type"] += 1
                continue
            observed = epoch(snapshot.get("fetchedAt"))
            if observed is None:
                audit["missing_time"] += 1
                continue
            for line in snapshot.get("lines") or []:
                stat, scope = line.get("statKey"), normalize_scope(line.get("scope"))
                if stat not in STATS or line.get("period") not in PERIODS:
                    continue
                condition = str(line.get("condition")).lower()
                if condition not in ("över", "over", "under") or scope not in ("home", "away", "all"):
                    audit["unknown_market"] += 1
                    continue
                rows.append((f"sofascore:{doc.get('matchId')}", str(doc.get("eventId")), stat, line["period"], scope,
                             line.get("line"), "under" if condition == "under" else "over", line.get("odds"),
                             observed, "app"))
    return rows, dict(audit)


def v2_prices(docs, excluded):
    rows, audit = [], Counter()
    for doc in docs:
        if excluded(doc) or doc.get("invalid_for_model"):
            audit["excluded"] += 1
            continue
        for side in ("over", "under"):
            if doc.get(f"{side}_odds") is not None:
                rows.append((doc["match_key"], str(doc.get("event_id")), doc["stat_key"], doc["period"],
                             normalize_scope(doc["scope"]), doc["line"], side, doc[f"{side}_odds"],
                             epoch(doc["snapshot_time"]), "v2"))
    return rows, dict(audit)


def price_frame(rows, matches):
    """One row per market, line and capture time. `ladder_ok` marks internally consistent quotes."""
    audit = {}
    names = [*MARKET[:1], "event", *MARKET[1:], "line", "side", "odds", "observed", "source"]
    frame = pd.DataFrame(rows, columns=names)
    audit["rows"] = len(frame)
    frame["start"] = frame.match_key.map({k: m["start"] for k, m in matches.items()})
    audit["without_verified_match"] = int(frame.start.isna().sum())
    frame = frame[frame.start.notna()]
    late = frame.observed >= frame.start
    audit["at_or_after_kickoff"] = int(late.sum())
    frame = frame[~late]
    for column in ("line", "odds"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    valid = frame.line.gt(0) & (frame.line % 1 == .5) & np.isfinite(frame.odds) & frame.odds.gt(1)
    audit["invalid_line_or_odds"] = int((~valid).sum())
    frame = frame[valid]
    events = frame.groupby(["source", "match_key"]).event.transform("nunique")
    audit["several_events"] = int(events.gt(1).sum())
    frame = frame[events.eq(1)]
    key = [*MARKET, "line", "side", "observed", "source"]
    grouped = frame.groupby(key, sort=False).odds.agg(["min", "max"]).reset_index()
    conflict = grouped["min"] != grouped["max"]
    audit["conflicting_odds"] = int(conflict.sum())
    audit["repeated"] = int(len(frame) - len(grouped))
    grouped = grouped[~conflict].rename(columns={"min": "odds"})
    wide = grouped.pivot(index=[*MARKET, "line", "observed", "source"], columns="side", values="odds").reset_index()
    wide = wide.reindex(columns=[*MARKET, "line", "observed", "source", "over", "under"])
    ladder = [*MARKET, "observed", "source"]
    wide = wide.sort_values([*ladder, "line"]).reset_index(drop=True)
    # A higher line can never be an easier over or a harder under. Mixed-in
    # minute intervals and wrong team scopes break this order.
    groups = wide.groupby(ladder, sort=False)
    bad = (wide.over < groups.over.transform(lambda s: s.ffill().cummax())
           ) | (wide.under > groups.under.transform(lambda s: s.ffill().cummin()))
    wide["ladder_ok"] = ~bad.groupby([wide[c] for c in ladder]).transform("any")
    audit["ladder_conflict_rows"] = int((~wide.ladder_ok).sum())
    wide["start"] = wide.match_key.map({k: m["start"] for k, m in matches.items()})
    wide["minutes_before"] = (wide.start - wide.observed) / 60
    wide["last_price"] = wide.minutes_before.between(*LAST_PRICE)

    def actual(row):
        h, a = matches[row.match_key]["counts"][row.stat, row.period]
        return int({"home": h, "away": a, "all": h + a}[row.scope])

    wide["actual"] = [actual(row) for row in wide.itertuples()]
    return wide, audit


def reference_corners(rows, matches):
    """First and last full-time corner price from the bookmaker SofaScore shows."""
    found, conflicts = {}, set()
    for row in rows:
        key = f"sofascore:{row.get('matchId')}"
        markets = (row.get("odds") or {}).get("markets") or [] if isinstance(row.get("odds"), dict) else []
        for market in markets:
            if (key not in matches or market.get("marketName") != "Corners 2-Way" or market.get("isLive")
                    or market.get("marketPeriod") != "Full-time"):
                continue
            prices = {}
            for choice in market.get("choices") or []:
                for field, name in (("initialFractionalValue", "first"), ("fractionalValue", "last")):
                    try:
                        prices[f"{str(choice['name']).lower()}_{name}"] = float(1 + Fraction(choice[field]))
                    except (KeyError, TypeError, ValueError, ZeroDivisionError):
                        pass
            if set(prices) != {"over_first", "over_last", "under_first", "under_last"}:
                continue
            identity = key, float(market["choiceGroup"])
            if found.setdefault(identity, prices) != prices:
                conflicts.add(identity)
    return pd.DataFrame([dict(match_key=k, line=line, **v) for (k, line), v in sorted(found.items())
                         if (k, line) not in conflicts and math.isfinite(line)],
                        columns=["match_key", "line", "over_first", "over_last", "under_first", "under_last"])


def summary(counts, prices):
    clean = prices[prices.ladder_ok]
    markets = []
    for (stat, period), group in clean.groupby(["stat", "period"]):
        side = group.melt([*MARKET, "line", "observed", "last_price"], ["over", "under"], "side", "odds").dropna(subset=["odds"])
        exact = [*MARKET, "line", "side"]
        flags = side.groupby(exact).agg(last=("last_price", "any"), early=("last_price", lambda s: (~s).any()))
        paired = flags[flags["last"] & flags["early"]].reset_index()
        markets.append(dict(stat=stat, period=period, matches=int(group.match_key.nunique()), quotes=len(side),
                            matches_with_last_price=int(group[group.last_price].match_key.nunique()),
                            exact_early_and_last=len(paired), exact_pair_matches=int(paired.match_key.nunique())))
    return dict(matches=int(counts.match_key.nunique()), matches_by_source=counts.drop_duplicates("match_key").source.value_counts().to_dict(),
                first=float(counts.start.min()), last=float(counts.start.max()),
                matches_with_clean_prices=int(clean.match_key.nunique()),
                matches_with_last_price=int(clean[clean.last_price].match_key.nunique()), markets=markets)
