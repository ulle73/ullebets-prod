"""Can Unibet's 1X2 and total goals also say what the bets on each half ought to pay? Read only. Follows test_goal_bets.py.

Written before the only run.
  Prices   the last stored reading 0 to 84 hours before kickoff.
  Scores   the grid of test_goal_bets.py, two goal rates and a tie of the low scores, fitted to 1X2 and the most even line on total goals. Each rate is
           split in two halves by ONE number, the same for every match and both teams: the share of all goals that came before the break in the matches
           played before the first match with odds. The halves are independent apart from the tie. No result from the judged matches is used.
  First    the first goal is the home team's in the share its rate has of both, when there is a goal at all.
  Bets     result at the break, break and full time, result of the second half, goals in a half, one team's goals in a half, both teams to score in a half,
           score at the break, a goal in both halves, a team to win at least one half, first goal.
  Test     for each kind, the same limits as in test_goal_bets.py: every fifth of the forecasts at most 5 points off what happened, and the log score no
           worse than Unibet's own odds on that kind with the fee taken off evenly (z above -2, the match as the unit). Only kinds that pass may show a chance.
  Told     without a rule: what the grid says Unibet keeps, and what came back of 100. No group is called profit.
Usage: python scripts/offline_v2/test_half_goal_bets.py
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

import test_goal_bets as goals  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

N = 9  # goals per team and half
H1, A1, H2, A2 = np.meshgrid(*[np.arange(N)] * 4, indexing="ij")
H, A = H1 + H2, A1 + A2
FACT = np.cumprod([1.0, *range(1, N)])
SIGN = {"ONE": 1, "CROSS": 0, "TWO": -1}


def rates(three: np.ndarray, line: float, over: float) -> tuple[float, float, float] | None:
    """The three numbers behind goals.fit, which gives only its grid."""
    seen = []
    plain = goals.grid
    goals.grid = lambda h, a, t: seen.append((h, a, t)) or plain(h, a, t)
    try:
        return seen[-1] if goals.fit(three, line, over) is not None else None
    finally:
        goals.grid = plain


def split(home: float, away: float, tie: float, share: float) -> np.ndarray:
    n = np.arange(N)
    p = [np.exp(-r) * r**n / FACT for r in (home * share, away * share, home * (1 - share), away * (1 - share))]
    g = np.einsum("i,j,k,l->ijkl", *p)
    for (h, a), factor in {(0, 0): 1 - home * away * tie, (0, 1): 1 + home * tie, (1, 0): 1 + away * tie, (1, 1): 1 - tie}.items():
        g[(H == h) & (A == a)] *= factor
    g = g.clip(0)
    return g / g.sum()


def half_offers(payload: dict) -> list[tuple[str, list[tuple[float, object]]]]:
    """(kind, sides). A side: odds and the scores that win, or 1, 0, -1 for the first goal."""
    event = (payload.get("events") or [{}])[0]
    names = {event.get("homeName"): 1, event.get("awayName"): -1}
    out = []
    for offer in payload.get("betOffers") or []:
        label = (offer.get("criterion") or {}).get("englishLabel") or ""
        sides = offer.get("outcomes") or []
        if label == "Correct Score - 1st Half":
            sides = [s for s in sides if s.get("status") == "OPEN"]
        if not sides or any(s.get("status") != "OPEN" or (s.get("odds") or 0) <= 1000 for s in sides):
            continue
        by = {s.get("type"): s["odds"] / 1000 for s in sides}
        add = lambda kind, wins: out.append((kind, [(by[t], w) for t, w in wins.items()]))  # noqa: E731
        three = lambda m: {f"OT_{t}": np.sign(m) == v for t, v in SIGN.items()}  # noqa: E731
        base, _, half = label.rpartition(" - ")
        h, a = (H1, A1) if half == "1st Half" else (H2, A2)
        line = (sides[0].get("line") or 0) / 1000
        if label in ("Half Time", "2nd Half") and len(by) == 3:
            add("result at the break" if label == "Half Time" else "result of the second half", three(H1 - A1 if label == "Half Time" else H2 - A2))
        elif label == "Half Time/Full Time" and len(by) == 9:
            add("break and full time", {f"OT_{x}_{y}": (np.sign(H1 - A1) == v) & (np.sign(H - A) == w) for x, v in SIGN.items() for y, w in SIGN.items()})
        elif label == "First Goal (Draw: No Goals)" and len(by) == 3:
            out.append(("first goal", [(by[f"OT_{t}"], v) for t, v in SIGN.items()]))
        elif label == "Goal in Both Halves" and len(by) == 2:
            both = (H1 + A1 > 0) & (H2 + A2 > 0)
            add("goal in both halves", {"OT_YES": both, "OT_NO": ~both})
        elif label.endswith(" to Win At Least One Half") and label[:-len(" to Win At Least One Half")] in names and len(by) == 2:
            s = names[label[:-len(" to Win At Least One Half")]]
            won = (s * (H1 - A1) > 0) | (s * (H2 - A2) > 0)
            add("win at least one half", {"OT_YES": won, "OT_NO": ~won})
        elif half not in ("1st Half", "2nd Half"):
            continue
        elif base == "Both Teams To Score" and len(by) == 2:
            both = (h > 0) & (a > 0)
            add("both score in a half", {"OT_YES": both, "OT_NO": ~both})
        elif base == "Correct Score":
            scores = [(s["odds"] / 1000, re.fullmatch(r"(\d+)-(\d+)", s.get("label") or "")) for s in sides]
            if all(m and max(int(m[1]), int(m[2])) < N for _, m in scores):
                out.append(("score at the break", [(o, (h == int(m[1])) & (a == int(m[2]))) for o, m in scores]))
        elif base.partition(" by ")[0] == "Total Goals" and set(by) == {"OT_OVER", "OT_UNDER"} and line % 1 == 0.5:
            team = base.partition(" by ")[2]
            if not team or team in names:
                n = h + a if not team else h if names[team] == 1 else a
                add("goals in a half" if not team else "one team's goals in a half", {"OT_OVER": n > line, "OT_UNDER": n < line})
    return out


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    whole = goals.offers
    goals.offers = lambda payload: (whole(payload), half_offers(payload))
    score, start, found = goals.read(database)
    order = sorted((k for k in found if k in score), key=lambda k: start[k])
    begin = start[order[0]]
    pause, first = {}, {}
    for r in database.raw_incidents.find({}, {"_id": 0, "match_key": 1, "payload": 1}, batch_size=50):
        key, events = r["match_key"], r.get("payload")
        events = events.get("incidents") or [] if isinstance(events, dict) else events or []
        if key not in score:
            continue
        ht = next((e for e in events if e.get("incidentType") == "period" and e.get("text") == "HT"), None)
        scored = [(e["homeScore"], e["awayScore"]) for e in events if e.get("incidentType") == "goal" and None not in (e.get("homeScore"), e.get("awayScore"))]
        if ht and None not in (ht.get("homeScore"), ht.get("awayScore")) and ht["homeScore"] <= score[key][0] and ht["awayScore"] <= score[key][1]:
            pause[key] = (ht["homeScore"], ht["awayScore"])
            if (1, 0) in scored or (0, 1) in scored:
                first[key] = 1 if (1, 0) in scored else -1
            elif score[key] == (0, 0):
                first[key] = 0
    old = [k for k in pause if start[k] < begin]
    share = sum(sum(pause[k]) for k in old) / sum(sum(score[k]) for k in old)
    chance, gain, back, used = defaultdict(list), defaultdict(list), defaultdict(list), 0
    for key in order:
        bets, halves = found[key]
        three = next((s for kind, _, s in bets if kind == "1X2"), None)
        lines = [(abs(s[0][0] - s[1][0]), name, s) for kind, name, s in bets if kind == "total goals"]
        if not three or not lines or key not in pause:
            continue
        _, fitted, pair = min(lines, key=lambda x: x[0])
        r = rates(goals.fair([s[0] for s in three]), float(fitted.split()[-1]), float(goals.fair([s[0] for s in pair])[0]))
        if r is None:
            continue
        used += 1
        g = split(*r, share)
        h1, a1 = pause[key]
        real = tuple(min(x, N - 1) for x in (h1, a1, score[key][0] - h1, score[key][1] - a1))
        none, mine, money = g[0, 0, 0, 0], defaultdict(list), defaultdict(list)
        for kind, sides in halves:
            if kind == "first goal":
                if key not in first:
                    continue
                said = np.array([none if v == 0 else (1 - none) * r[0 if v == 1 else 1] / (r[0] + r[1]) for _, v in sides])
                won = np.array([v == first[key] for _, v in sides])
            else:
                said = np.array([g[w].sum() for _, w in sides])
                won = np.array([bool(w[real]) for _, w in sides])
            odds = np.array([o for o, _ in sides])
            chance[kind] += list(zip(said, won))
            money[kind] += [(p * o, w * o) for p, o, w in zip(said, odds, won)]
            if won.any():
                i = int(np.argmax(won))
                mine[kind].append(np.log(max(said[i], 1e-6) / goals.fair(list(odds))[i]))
        for kind, values in mine.items():
            gain[kind].append(np.mean(values))
        for kind, values in money.items():
            back[kind].append(100 * np.mean(values, axis=0))
    print(f"share of goals before the break {share:.3f} from {len(old)} matches before {begin:%Y-%m-%d} | judged on {used} matches")
    print("kind | matches | bets | fifths forecast/real | worst | log score against own odds, z | verdict | Unibet keeps by the grid | came back of 100")
    for kind, rows in sorted(chance.items()):
        t = np.array(rows, float)
        parts = [(100 * t[i, 0].mean(), 100 * t[i, 1].mean()) for i in np.array_split(np.argsort(t[:, 0], kind="stable"), 5)]
        worst, against, b = max(abs(x - y) for x, y in parts), goals.z(gain[kind]), np.array(back[kind])
        print(kind, "|", len(b), "|", len(t), "|", " ".join(f"{x:.1f}/{y:.1f}" for x, y in parts), "|", round(worst, 1), "|", round(against, 2), "|",
              "PASSED" if worst <= 5 and against > -2 else "FAILED", "|", round(100 - b[:, 0].mean(), 1), "|", round(b[:, 1].mean(), 1))


if __name__ == "__main__":
    main()
