"""Who gives the next assist, and what are Unibet's odds on assists worth? Read only.

Written before the only run. Two bets that the site has nothing on: "to give an assist" and "to score or give an assist".
  Players  those who came on in the match and in at least five of the team's earlier stored matches (void otherwise), goalkeepers left out.
  Halves   fitted on matches before 2026-09-15, every number under TEST comes from matches after it.
  History  the last ten matches he played in: assists, expected assists, key passes (passes that led to a shot), goals and expected goals per match.
  Test 1   LASTS, for each bet: a logistic rule on position, minutes and the history against the same rule without the history. Needs z >= 3 with the
           match as the unit, at most 1.5 points off in every fifth and at most 3 in the top twentieth (assists are rare, so 3 points would say little).
  Test 1b  which history: assists alone, expected assists alone and key passes alone, each against position and minutes. Shown is the best of them
           only if it beats the assists alone with z >= 2, otherwise the assists.
  Test 1c  added after the lines above had been seen, before its own run: do key passes last? Over 0.5, 1.5 and 2.5, with the rule and the gate that fouls and
           tackles had in test_player_fouls.py: z >= 3 and at most 3 points off in every fifth, lines between 3 and 97 %.
  Test 2   ODDS, for a player who starts: a curve on log(odds - 1), fitted on the earlier half of the priced matches and checked on the later. Needs at
           most 3 points off in every fifth and in the top twentieth, and better than one chance for all with z >= 3. That is the chance to show.
  Test 3   PROFIT: our chance from test 1 x odds > 1.05. Needs at least 300 bets, a return above zero and z >= 2 with the match as the unit.
  Price    what came back of 100, by odds, for those who started and those who came on. No gate.
Usage: python scripts/offline_v2/test_assists.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_player_fouls import by_match, fifths, loss, rule, who  # noqa: E402
from test_shooter_prices_exact import back  # noqa: E402
from test_team_habits import SPLIT, logistic  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

BETS = {"assist": "To give an assist (Settled using Opta data)", "goal or assist": "To score or give an assist (Settled using Opta data)"}
HISTORY = ("goalAssist", "expectedAssists", "keyPass", "goals", "expectedGoals")
BANDS = ((1, 2), (2, 3), (3, 5), (5, 10), (10, 1000), (1, 1000))


def odds_on(database, starts: dict) -> dict:
    """bet -> match -> name -> odds in the last stored reading before kickoff."""
    last: dict = {}
    keys = sorted(starts)
    for i in range(0, len(keys), 100):
        for r in database.raw_odds_kambi.find({"match_key": {"$in": keys[i:i + 100]}, "payload_kind": "event_odds"}, {"match_key": 1, "fetched_at": 1}):
            hours = (starts[r["match_key"]] - r["fetched_at"]).total_seconds() / 3600
            if 0 < hours <= 84 and (r["match_key"] not in last or hours < last[r["match_key"]][0]):
                last[r["match_key"]] = (hours, r["_id"])
    names = {label: bet for bet, label in BETS.items()}
    out: dict = {bet: defaultdict(dict) for bet in BETS}
    ids = [i for _, i in last.values()]
    for i in range(0, len(ids), 40):
        for row in database.raw_odds_kambi.aggregate([{"$match": {"_id": {"$in": ids[i:i + 40]}}}, {"$project": {"_id": 0, "match_key": 1, "offers": {"$filter": {
                "input": "$payload.betOffers", "as": "o", "cond": {"$in": ["$$o.criterion.englishLabel", list(names)]}}}}}]):
            for o in row["offers"] or []:
                for x in o.get("outcomes") or []:
                    if x.get("type") == "OT_YES" and x.get("participant") and x.get("status") == "OPEN" and (x.get("odds") or 0) > 1000:
                        out[names[o["criterion"]["englishLabel"]]][row["match_key"]][x["participant"]] = x["odds"] / 1000
    return out


def curve_check(p: np.ndarray, y: np.ndarray) -> tuple[str, float, float]:
    text, worst = fifths(p, y)
    top = np.argsort(p)[-max(1, len(p) // 20):]
    a, b = 100 * p[top].mean(), 100 * y[top].mean()
    return f"{text} | top twentieth {a:.1f}/{b:.1f}", worst, abs(a - b)


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    fields = {f"{side}.{f}": 1 for side in ("home", "away") for f in ("player_id", "name", "position", "substitute", "statistics.minutesPlayed", *(f"statistics.{x}" for x in HISTORY))}
    documents = sorted(database.raw_player_stats.find({}, {"_id": 0, "match_key": 1, "start_time": 1, "league_key": 1, "home_team_key": 1, "away_team_key": 1, **fields}),
                       key=lambda r: (r["start_time"], r["match_key"]))
    starts = {r["match_key"]: r["start_time"] for r in documents}
    coverage = defaultdict(Counter)
    history: dict = defaultdict(list)
    rows, ids = [], {}
    for match, r in enumerate(documents):
        for side in ("home", "away"):
            for p in r.get(side) or []:
                s = p.get("statistics") or {}
                if not (minutes := int(s.get("minutesPlayed") or 0)):
                    continue
                coverage[r["league_key"]].update(players=1, xa="expectedAssists" in s, assists=int(s.get("goalAssist") or 0), goals=int(s.get("goals") or 0))
                now = [float(s.get(f) or 0) for f in HISTORY]
                past = history[r[f"{side}_team_key"], p["player_id"]]
                if len(past) >= 5 and p.get("position") != "G":
                    ten = np.array(past[-10:], float)
                    ids[r["match_key"], p["player_id"]] = len(rows)
                    rows.append((match, r["start_time"] >= SPLIT, p.get("position") == "D", p.get("position") == "M", np.log1p(ten[:, 0].mean()), (ten[-3:, 0] >= 60).mean(),
                                 *np.log1p(ten[:, 1:].mean(0)), now[0] > 0, now[0] + now[3] > 0, now[2]))
                past.append((minutes, *now))
    for league, c in sorted(coverage.items()):
        print(f"{league}: {c['players']} players, expected assists on {100 * c['xa'] / c['players']:.0f} %, assists {c['assists']}, goals {c['goals']}")
    t = np.array(rows, float)
    late = t[:, 1] > 0
    print("matches", len(documents), "| players in a match", len(t), "| fitted on", int((~late).sum()), "| checked on", int(late.sum()), "in", len(np.unique(t[late, 0])), "matches")
    base, chance = [2, 3, 4, 5], {}
    fit = lambda use, y: rule(t[~late][:, use], y[~late])(t[:, use])  # noqa: E731
    for bet, column, more in (("assist", 11, [6, 7, 8]), ("goal or assist", 12, [6, 7, 8, 9, 10])):
        y = t[:, column]
        p0, p1 = fit(base, y), fit(base + more, y)
        z = by_match(loss(p0[late], y[late]) - loss(p1[late], y[late]), t[late, 0])
        text, worst, top = curve_check(p1[late], y[late])
        chance[bet] = p1
        print(f"\nTEST 1 {bet} | share {100 * y[late].mean():.1f} % | z {z:.1f} | {text} | worst {worst:.1f} |", "PASSED" if z >= 3 and worst <= 1.5 and top <= 3 else "FAILED")
    y = t[:, 11]
    alone = {name: fit([*base, 6 + i], y) for i, name in enumerate(HISTORY[:3])}
    print("\nTEST 1b against position and minutes:", " | ".join(f"{name} z {by_match(loss(fit(base, y)[late], y[late]) - loss(p[late], y[late]), t[late, 0]):.1f}" for name, p in alone.items()))
    print("  against assists alone:", " | ".join(f"{name} z {by_match(loss(alone['goalAssist'][late], y[late]) - loss(alone[name][late], y[late]), t[late, 0]):.1f}" for name in HISTORY[1:3]))
    print("  top fifth by each: gave an assist in the match", " | ".join(f"{name} {100 * y[late][np.argsort(p[late])[-late.sum() // 5:]].mean():.1f} %" for name, p in alone.items()))

    print("\nTEST 1c key passes over")
    for line in (0.5, 1.5, 2.5):
        y = (t[:, 13] > line).astype(float)
        if 0.03 <= y[late].mean() <= 0.97:
            p0, p1 = fit(base, y), fit([*base, 8], y)
            z = by_match(loss(p0[late], y[late]) - loss(p1[late], y[late]), t[late, 0])
            text, worst = fifths(p1[late], y[late])
            print(f"  {line} | {100 * y[late].mean():.0f} % | z {z:.1f} | {text} | worst {worst:.1f} |", "PASSED" if z >= 3 and worst <= 3 else "FAILED")

    squads = {r["match_key"]: [*(r.get("home") or []), *(r.get("away") or [])] for r in documents}
    number = {r["match_key"]: i for i, r in enumerate(documents)}
    for bet, matches in odds_on(database, starts).items():
        status, bets = Counter(), []
        for key, quotes in matches.items():
            for name, odds in quotes.items():
                p = who(name, squads[key])
                s = (p or {}).get("statistics") or {}
                if not s.get("minutesPlayed"):
                    status["void" if p else "no one name"] += 1
                    continue
                status["played"] += 1
                hit = int(s.get("goalAssist") or 0) + (int(s.get("goals") or 0) if bet != "assist" else 0) > 0
                row = ids.get((key, p["player_id"]))
                bets.append((number[key], odds, hit, not p.get("substitute"), chance[bet][row] if row is not None and late[row] else np.nan))
        b = np.array(bets, float)
        print(f"\nPRICE {bet} {dict(status)} | matches {len(np.unique(b[:, 0]))}")
        for low, high in BANDS:
            r = b[(b[:, 1] >= low) & (b[:, 1] < high)]
            print(f"  odds {low}-{high}:", " | ".join(f"{name} {len(q)}, hit {100 * q[:, 2].mean():.1f} %, back {back(q)[0]:.1f} +- {1.96 * back(q)[1]:.1f}" for name, q in
                  (("all", r), ("started", r[r[:, 3] > 0]), ("came on", r[r[:, 3] == 0])) if len(q) >= 50))
        s = b[b[:, 3] > 0]
        early = s[:, 0] < np.median(np.unique(s[:, 0]))
        x, y = np.log(s[:, 1:2] - 1), s[:, 2]
        p, after = rule(x[early], y[early])(x[~early]), y[~early]
        text, worst, top = curve_check(p, after)
        z = by_match(loss(np.full(len(after), y[early].mean()), after) - loss(p, after), s[~early, 0])
        print(f"TEST 2 {bet}, starts | {early.sum()} {len(after)} | curve {np.round(logistic(x[early], y[early]), 4)} | {text} | worst {max(worst, top):.1f} | z {z:.2f} |",
              "PASSED" if max(worst, top) <= 3 and z >= 3 else "FAILED")
        k = b[~np.isnan(b[:, 4])]
        k = k[k[:, 4] * k[:, 1] > 1.05]
        if len(k) > 1:
            mean, error = back(k)
            print(f"TEST 3 {bet} | {len(k)} bets | our chance {100 * k[:, 4].mean():.1f} real {100 * k[:, 2].mean():.1f} | back {mean:.1f} | z {(mean - 100) / error:.2f} |",
                  "PASSED" if len(k) >= 300 and mean > 100 and (mean - 100) / error >= 2 else "FAILED")


if __name__ == "__main__":
    main()
