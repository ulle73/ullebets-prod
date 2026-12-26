"""Can Unibet's 1X2 and total goals say what every other goal bet on the same match ought to pay? Read only.

Written before the only run.
  Prices   the last stored reading 0 to 84 hours before kickoff.
  Scores   a grid of scores from the two bets Unibet charges least for, its fee taken off evenly: home, draw, away and the total goals line
           with the most even odds. Two goal rates and the Dixon-Coles tie of the low scores, fitted to those prices. No result is used.
  Bets     total goals on other lines, one team's goals, both teams to score, double chance, draw no bet, handicap with three outcomes,
           Asian handicap, correct score, win to nil, win and both to score. 1X2 and the fitted line are only the yardstick.
  Test 1   CHANCE, for each kind: in every fifth of the forecasts at most 5 points off what happened, and the log score no worse than Unibet's
           own odds on that kind with the fee taken off evenly (z above -2, the match as the unit). Only kinds that pass may show a chance.
  Test 2   PRICE, all kinds that passed: worth = chance x odds. The fifth of the bets in each match with the highest worth against the fifth with
           the lowest: the mean difference in what came back needs z >= 3 and the same sign in the earlier and later half.
           Bets of 20 and more are left out here, for a single one of them would decide the outcome.
  Profit   a kind or fifth that gave more than was staked is called profit only with z >= 3 and both halves above 100. Anything else is not.
Changed after the first run: single suspended scores no longer throw away the whole correct score bet (114 matches became nearly all). The limits
are the same. Added then too, and therefore only a check: test 2 inside bands of odds, the better half of the bets in a match against the other.
Usage: python scripts/offline_v2/test_goal_bets.py
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src")]

from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

WRONG = {"sofascore:16421065"}
TOP, LONG = 13, 20
H, A = np.meshgrid(np.arange(TOP), np.arange(TOP), indexing="ij")
FACT = np.cumprod([1.0, *range(1, TOP)])
FIELDS = {"_id": 0, "match_key": 1, "payload.events.homeName": 1, "payload.events.awayName": 1,
          **{f"payload.betOffers.{f}": 1 for f in ("criterion.englishLabel", "outcomes.odds", "outcomes.line", "outcomes.type", "outcomes.status", "outcomes.label")}}


def grid(home: float, away: float, tie: float) -> np.ndarray:
    n = np.arange(TOP)
    g = np.outer(np.exp(-home) * home**n / FACT, np.exp(-away) * away**n / FACT)
    g[0, 0] *= 1 - home * away * tie
    g[0, 1] *= 1 + home * tie
    g[1, 0] *= 1 + away * tie
    g[1, 1] *= 1 - tie
    g = g.clip(0)
    return g / g.sum()


def fit(three: np.ndarray, line: float, over: float) -> np.ndarray | None:
    def off(x: np.ndarray) -> list[float]:
        g = grid(np.exp(x[0]), np.exp(x[1]), x[2])
        return [g[H > A].sum() - three[0], g[H == A].sum() - three[1], g[H + A > line].sum() - over]
    r = least_squares(off, [0.3, 0.1, 0.0], bounds=([-3, -3, -0.3], [2, 2, 0.3]))
    return grid(np.exp(r.x[0]), np.exp(r.x[1]), r.x[2]) if np.abs(r.fun).max() < 0.02 else None


def fair(odds: list[float]) -> np.ndarray:
    p = 1 / np.array(odds)
    return p / p.sum()


def asian(margin: np.ndarray, line: float) -> np.ndarray:
    """What comes back per unit of the odds (won share) and of the stake (returned share), quarter lines split in two."""
    parts = [line] if line * 2 == round(line * 2) else [line - 0.25, line + 0.25]
    won = sum((margin + x > 0).astype(float) for x in parts) / len(parts)
    back = sum((margin + x == 0).astype(float) for x in parts) / len(parts)
    return np.stack([won, back])


def offers(payload: dict) -> list[tuple[str, str, list[tuple[float, np.ndarray, np.ndarray]]]]:
    """(kind, name, sides). A side: odds, share won and share returned for every score."""
    event = (payload.get("events") or [{}])[0]
    names = {event.get("homeName"): 1, event.get("awayName"): -1}
    zero = np.zeros((TOP, TOP))
    out = []
    for offer in payload.get("betOffers") or []:
        label = (offer.get("criterion") or {}).get("englishLabel") or ""
        sides = offer.get("outcomes") or []
        if label == "Correct Score":
            sides = [s for s in sides if s.get("status") == "OPEN"]
        if not sides or any(s.get("status") != "OPEN" or (s.get("odds") or 0) <= 1000 for s in sides):
            continue
        by = {s.get("type"): s for s in sides}
        plain = lambda wins: [(by[t]["odds"] / 1000, w.astype(float), zero) for t, w in wins.items()]  # noqa: E731
        base, _, team = label.partition(" by ")
        line = (sides[0].get("line") or 0) / 1000
        if label == "Full Time" and set(by) == {"OT_ONE", "OT_CROSS", "OT_TWO"}:
            out.append(("1X2", label, plain({"OT_ONE": H > A, "OT_CROSS": H == A, "OT_TWO": H < A})))
        elif base == "Total Goals" and (not team or team in names) and set(by) == {"OT_OVER", "OT_UNDER"} and line % 1 == 0.5:
            goals = H + A if not team else H if names[team] == 1 else A
            out.append(("total goals" if not team else "team goals", f"{label} {line}", plain({"OT_OVER": goals > line, "OT_UNDER": goals < line})))
        elif label == "Both Teams To Score" and set(by) == {"OT_YES", "OT_NO"}:
            both = (H > 0) & (A > 0)
            out.append(("both score", label, plain({"OT_YES": both, "OT_NO": ~both})))
        elif label == "Double Chance" and len(by) == 3:
            out.append(("double chance", label, plain({"OT_ONE_OR_CROSS": H >= A, "OT_ONE_OR_TWO": H != A, "OT_CROSS_OR_TWO": H <= A})))
        elif label == "Draw No Bet" and set(by) == {"OT_ONE", "OT_TWO"}:
            draw = (H == A).astype(float)
            out.append(("draw no bet", label, [(by["OT_ONE"]["odds"] / 1000, (H > A).astype(float), draw), (by["OT_TWO"]["odds"] / 1000, (H < A).astype(float), draw)]))
        elif label == "3-Way Handicap" and set(by) == {"OT_ONE", "OT_CROSS", "OT_TWO"}:
            m = H - A + line
            out.append(("handicap 3", f"{label} {line}", plain({"OT_ONE": m > 0, "OT_CROSS": m == 0, "OT_TWO": m < 0})))
        elif label == "Asian Handicap" and len(sides) == 2 and {s.get("label") for s in sides} == set(names):
            out.append(("asian handicap", f"{label} {line}", [(s["odds"] / 1000, *asian(names[s["label"]] * (H - A), s["line"] / 1000)) for s in sides]))
        elif label == "Correct Score":
            scores = [(s["odds"] / 1000, re.fullmatch(r"(\d+)-(\d+)", s.get("label") or "")) for s in sides]
            if all(m and max(int(m[1]), int(m[2])) < TOP for _, m in scores):
                out.append(("correct score", label, [(o, ((H == int(m[1])) & (A == int(m[2]))).astype(float), zero) for o, m in scores]))
        else:
            for ending, kind in ((" to Win to Nil", "win to nil"), (" to Win and Both Teams To Score", "win and both score")):
                if label.endswith(ending) and label[:-len(ending)] in names and "OT_YES" in by:
                    m = names[label[:-len(ending)]] * (H - A)
                    other = np.minimum(H, A) == 0 if kind == "win to nil" else np.minimum(H, A) > 0
                    out.append((kind, label, [(by["OT_YES"]["odds"] / 1000, ((m > 0) & other).astype(float), zero)]))
    return out


def z(values: list[float]) -> float:
    x = np.array(values, float)
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x)))


def read(database) -> tuple[dict, dict, dict]:
    score, start, last = {}, {}, {}
    for r in database.match_results_canonical.find({"start_time": {"$type": "date"}}, {"_id": 0, "match_key": 1, "start_time": 1, "home_score": 1, "away_score": 1}):
        if r["match_key"] not in WRONG and None not in (r.get("home_score"), r.get("away_score")):
            score[r["match_key"]], start[r["match_key"]] = (int(r["home_score"]), int(r["away_score"])), r["start_time"]
    keys = sorted(start)
    for i in range(0, len(keys), 100):
        for r in database.raw_odds_kambi.find({"match_key": {"$in": keys[i:i + 100]}, "payload_kind": "event_odds"}, {"_id": 1, "match_key": 1, "fetched_at": 1}):
            hours = (start[r["match_key"]] - r["fetched_at"]).total_seconds() / 3600
            if 0 < hours <= 84 and (r["match_key"] not in last or hours < last[r["match_key"]][0]):
                last[r["match_key"]] = (hours, r["_id"])
    ids, payloads = [i for _, i in last.values()], {}
    for i in range(0, len(ids), 40):
        for row in database.raw_odds_kambi.find({"_id": {"$in": ids[i:i + 40]}}, FIELDS):
            payloads[row["match_key"]] = offers(row.get("payload") or {})
    return score, start, payloads


def main() -> None:
    score, start, found = read(get_database(V2Config.from_env(ROOT)))
    order = sorted(found, key=lambda k: start[k])
    middle = start[order[len(order) // 2]]
    chance, gain, prices, used, fees = defaultdict(list), defaultdict(list), {}, 0, defaultdict(list)
    for key in order:
        bets = found[key]
        three = next((s for kind, _, s in bets if kind == "1X2"), None)
        lines = [(abs(s[0][0] - s[1][0]), name, s) for kind, name, s in bets if kind == "total goals"]
        if not three or not lines:
            continue
        _, fitted, pair = min(lines, key=lambda x: x[0])
        g = fit(fair([s[0] for s in three]), float(fitted.split()[-1]), float(fair([s[0] for s in pair])[0]))
        if g is None:
            continue
        used += 1
        h, a = score[key]
        prices[key], mine = [], defaultdict(list)
        for kind, name, sides in bets:
            said = np.array([(g * won).sum() / max(1 - (g * back).sum(), 1e-9) for _, won, back in sides])
            worth = [float((g * won).sum() * odds + (g * back).sum()) for odds, won, back in sides]
            real = [(float(won[min(h, TOP - 1), min(a, TOP - 1)]), float(back[min(h, TOP - 1), min(a, TOP - 1)])) for _, won, back in sides]
            prices[key] += [(kind if name != fitted else "fitted line", odds, w, won * odds + back) for (odds, _, _), w, (won, back) in zip(sides, worth, real)]
            fees[kind if name != fitted else "fitted line"].append(100 * (1 - np.mean(worth)))
            if kind == "asian handicap" or name == fitted or kind == "1X2" or (kind == "draw no bet" and h == a):
                continue  # half won bets have no single chance; the asian handicap is judged by the price only
            chance[kind] += [(p, won) for p, (won, _) in zip(said, real)]
            if len(sides) > 1:
                own = fair([o for o, _, _ in sides]) if kind != "double chance" else 2 * fair([o for o, _, _ in sides])
                hit = [i for i, (won, _) in enumerate(real) if won]
                if kind == "double chance":  # two of three go in: the one that did not
                    hit, said, own = [next(i for i, (won, _) in enumerate(real) if not won)], 1 - said, 1 - own
                if hit:
                    mine[kind].append(np.log(max(said[hit[0]], 1e-6) / max(own[hit[0]], 1e-6)))
        for kind, values in mine.items():
            gain[kind].append(np.mean(values))
    print("matches with odds and a result", len(order), "| fitted", used, "| from", start[order[0]], "to", start[order[-1]])
    passed = {"asian handicap", "1X2", "fitted line"}
    print("\nTEST 1\nkind | bets | forecast % | came in % | fifths forecast/real | worst | log score against own odds, z")
    for kind, rows in sorted(chance.items()):
        t = np.array(rows, float)
        parts = [(100 * t[i, 0].mean(), 100 * t[i, 1].mean()) for i in np.array_split(np.argsort(t[:, 0], kind="stable"), 5)]
        worst = max(abs(x - y) for x, y in parts)
        against = z(gain[kind]) if gain[kind] else None
        good = worst <= 5 and (against is None or against > -2)
        passed |= {kind} if good else set()
        print(kind, "|", len(t), "|", round(100 * t[:, 0].mean(), 1), "|", round(100 * t[:, 1].mean(), 1), "|", " ".join(f"{x:.1f}/{y:.1f}" for x, y in parts), "|", round(worst, 1),
              "|", "one side only" if against is None else round(against, 2), "|", "PASSED" if good else "FAILED")
    print("\nTEST 2, odds below", LONG)
    ends = []
    fifths = defaultdict(list)
    for key, rows in prices.items():
        rows = sorted((r for r in rows if r[0] in passed and r[1] < LONG), key=lambda r: r[2])
        if len(rows) < 20:
            continue
        parts = np.array_split(np.array([r[1:] for r in rows]), 5)
        for i, part in enumerate(parts):
            fifths[i].append((100 * part[:, 1].mean(), 100 * part[:, 2].mean(), start[key] < middle))
        ends.append((100 * (parts[4][:, 2].mean() - parts[0][:, 2].mean()), start[key] < middle))
    for i, rows in fifths.items():
        t = np.array(rows, float)
        early = t[:, 2] == 1
        print("fifth", i + 1, "| expected back", round(t[:, 0].mean(), 1), "| real", round(t[:, 1].mean(), 1), "| halves", round(t[early, 1].mean(), 1), round(t[~early, 1].mean(), 1),
              "| z against 100", round(z(list(t[:, 1] - 100)), 1))
    d = np.array(ends, float)
    halves = [d[d[:, 1] == 1, 0].mean(), d[d[:, 1] == 0, 0].mean()]
    print("highest minus lowest", round(d[:, 0].mean(), 1), "z", round(z(list(d[:, 0])), 2), "halves", np.round(halves, 1), "| matches", len(d), "|",
          "PASSED" if z(list(d[:, 0])) >= 3 and min(halves) > 0 else "FAILED")
    print("\nCHECK, better half against the other, same size of odds")
    for low, high in ((1.2, 1.6), (1.6, 2.2), (2.2, 3.5), (3.5, 7), (7, 20)):
        rows = []
        for key, bets in prices.items():
            t = np.array(sorted((r[1:] for r in bets if r[0] in passed and low <= r[1] < high), key=lambda r: r[1]))
            if len(t) >= 6:
                worse, better = t[:len(t) // 2], t[-(len(t) // 2):]
                rows.append((100 * better[:, 2].mean(), 100 * worse[:, 2].mean(), better[:, 0].mean(), worse[:, 0].mean(), start[key] < middle))
        t = np.array(rows, float)
        d, early = t[:, 0] - t[:, 1], t[:, 4] == 1
        print(low, high, "| matches", len(t), "| back", round(t[:, 0].mean(), 1), round(t[:, 1].mean(), 1), "| mean odds", np.round(t[:, 2:4].mean(0), 2), "| z", round(z(list(d)), 1),
              "| halves", round(d[early].mean(), 1), round(d[~early].mean(), 1))
    print("\nkind | bets a match | fee by the grid | back of 100, one match one vote | halves | z against 100")
    for kind in sorted(fees):
        rows = [(100 * np.mean([r[3] for r in rs if r[0] == kind]), start[k] < middle, sum(r[0] == kind for r in rs)) for k, rs in prices.items() if any(r[0] == kind for r in rs)]
        t = np.array(rows, float)
        print(kind, "|", round(t[:, 2].mean(), 1), "|", round(np.mean(fees[kind]), 1), "|", round(t[:, 0].mean(), 1), "|", round(t[t[:, 1] == 1, 0].mean(), 1), round(t[t[:, 1] == 0, 0].mean(), 1), "|",
              round(z(list(t[:, 0] - 100)), 1), "| matches", len(t))


if __name__ == "__main__":
    main()
