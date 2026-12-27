"""Can Unibet's most even corner lines say what every other corner bet on the match ought to pay? Read only. Follows test_goal_bets.py.

Written before the only run.
  Prices   the last stored reading 0 to 84 hours before kickoff, fee taken off evenly.
  Corners  the total is negative binomial with its mean fitted to the most even line on total corners. Each corner goes to the home team with a chance fitted
           to the most even line of each team, spread as a beta-binomial. Every corner falls before the break with ONE chance, the same in all matches: the
           share in the matches played before the first match with odds.
  Spread   the two spreads (total, share) are chosen by the likelihood of the real corners on one half of the matches by date and used on the other half,
           both ways, so that no match is judged with spreads it helped to choose.
  Bets     total corners and one team's corners on other lines, most corners, handicap with three outcomes, and total, one team and most in each half.
           The fitted lines are not judged.
  Test     for each kind, the limits of test_goal_bets.py: every fifth of the forecasts at most 5 points off what happened, and the log score no worse than
           Unibet's own odds on that kind with the fee taken off evenly (z above -2, the match as the unit). Only kinds that pass may show a chance.
  Told     without a rule: what the model says Unibet keeps, and what came back of 100. No group is called profit.
Usage: python scripts/offline_v2/test_corner_bets.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.special import betaln, gammaln
from scipy.stats import binom

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

import test_goal_bets as goals  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

TOP = 31
H, A = np.meshgrid(np.arange(TOP), np.arange(TOP), indexing="ij")
T = H + A
CHOOSE = gammaln(T + 1) - gammaln(H + 1) - gammaln(A + 1)
SPREADS = [(total, share) for total in (1e-4, .01, .02, .04, .06) for share in (1000, 100, 50, 25, 15)]


def total_pmf(mean: float, spread: float) -> np.ndarray:
    n, size = np.arange(2 * TOP - 1), 1 / spread
    return np.exp(gammaln(n + size) - gammaln(size) - gammaln(n + 1) + size * np.log(size / (size + mean)) + n * np.log(mean / (size + mean)))


def joint(total: np.ndarray, share: float, weight: float) -> np.ndarray:
    a, b = share * weight, (1 - share) * weight
    return total[T] * np.exp(CHOOSE + betaln(H + a, A + b) - betaln(a, b))


def solve(f, low: float, high: float) -> float:
    """f rises. The place where it crosses zero, or the nearest end."""
    for _ in range(28):
        middle = (low + high) / 2
        low, high = (middle, high) if f(middle) < 0 else (low, middle)
    return (low + high) / 2


def fit(anchor: dict, spreads: tuple[float, float]) -> np.ndarray:
    (line, over), home, away = anchor["all"], anchor["home"], anchor["away"]
    n = np.arange(2 * TOP - 1)
    total = total_pmf(solve(lambda m: total_pmf(m, spreads[0])[n > line].sum() - over, 3, 22), spreads[0])

    def off(share: float) -> float:
        g = joint(total, share, spreads[1])
        return (g[H > home[0]].sum() - home[1]) - (g[A > away[0]].sum() - away[1])
    g = joint(total, solve(off, .08, .92), spreads[1])
    return g / g.sum()


def offers(payload: dict) -> list[tuple[str, str, float, list[tuple[float, str]]]]:
    """(kind, whose or which half, line, sides with odds and type)."""
    event = (payload.get("events") or [{}])[0]
    names = {side: str(event.get(f"{side}Name") or "").strip() for side in ("home", "away")}
    out = []
    for offer in payload.get("betOffers") or []:
        label = ((offer.get("criterion") or {}).get("englishLabel") or "").replace(" By ", " by ")
        sides = offer.get("outcomes") or []
        if "Corners" not in label or not sides or any(s.get("status") != "OPEN" or (s.get("odds") or 0) <= 1000 for s in sides):
            continue
        by = [(s["odds"] / 1000, s.get("type")) for s in sides]
        types, line = {t for _, t in by}, (sides[0].get("line") or 0) / 1000
        base, half = label, ""
        for ending, name in ((" - 1st Half", "1"), (" - 2nd Half", "2")):
            if label.endswith(ending):
                base, half = label.removesuffix(ending), name
        if base.startswith("Total Corners") and types == {"OT_OVER", "OT_UNDER"} and line % 1 == .5:
            team = base.removeprefix("Total Corners").removeprefix(" by ").strip()
            whose = [side for side, name in names.items() if name and team.startswith(name)] if team else ["all"]
            if len(whose) == 1:
                out.append(("total" if whose == ["all"] else "team", whose[0] + half, line, by))
        elif base == "Most Corners" and types == {"OT_ONE", "OT_CROSS", "OT_TWO"}:
            out.append(("most", half, 0, by))
        elif base == "Corners 3-Way Handicap" and not half and types == {"OT_ONE", "OT_CROSS", "OT_TWO"}:
            out.append(("handicap", "", line, by))
    return out


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    goals.offers = offers
    _, start, found = goals.read(database)
    raw: dict = defaultdict(dict)
    for r in database.match_stats_canonical.find({"stat_key": "cornerKicks", "scope": {"$in": ["home", "away"]}}, {"_id": 0, "match_key": 1, "period": 1, "scope": 1, "actual_value": 1}):
        raw[r["match_key"]][r["scope"], r["period"]] = r["actual_value"]
    periods = {p for v in raw.values() for _, p in v}
    first_name, second_name = (next(p for p in periods if str(p).startswith(n)) for n in ("1", "2"))
    real = {}
    for key, v in raw.items():
        n = [v.get((side, p)) for p in (first_name, second_name) for side in ("home", "away")]
        whole = [v.get((side, "ALL")) for side in ("home", "away")]
        if None not in n and None not in whole and n[0] + n[2] == whole[0] and n[1] + n[3] == whole[1]:
            real[key] = [int(x) for x in n]
    begin = min(start[k] for k in found)
    old = [real[k] for k in real if k in start and start[k] < begin]
    early = sum(n[0] + n[1] for n in old) / sum(map(sum, old))
    thin = binom.pmf(np.arange(TOP)[None, :], np.arange(TOP)[:, None], early)
    anchors = {}
    for key, bets in found.items():
        if key not in real:
            continue
        a = {}
        for whose in ("all", "home", "away"):
            lines = [(abs(by[0][0] - by[1][0]), line, by) for kind, w, line, by in bets if kind in ("total", "team") and w == whose]
            if lines:
                _, line, by = min(lines, key=lambda x: x[:2])
                a[whose] = (line, float(goals.fair([o for o, _ in by])[[t for _, t in by].index("OT_OVER")]))
        if len(a) == 3:
            anchors[key] = a
    order = sorted(anchors, key=lambda k: (start[k], k))
    parts = [order[:len(order) // 2], order[len(order) // 2:]]
    grids, chosen = {}, []
    for learn, judge in (parts, parts[::-1]):
        score = {s: sum(np.log(max(fit(anchors[k], s)[real[k][0] + real[k][2], real[k][1] + real[k][3]], 1e-12)) for k in learn) for s in SPREADS}
        best = max(score, key=score.get)
        chosen.append(best)
        grids |= {k: fit(anchors[k], best) for k in judge}
    print(f"share before the break {early:.3f} from {len(old)} matches before {begin:%Y-%m-%d} | {len(order)} matches judged | spreads chosen {chosen}")
    late = binom.pmf(np.arange(TOP)[None, :], np.arange(TOP)[:, None], 1 - early)
    chance, gain, back = defaultdict(list), defaultdict(list), defaultdict(list)
    for key in order:
        g, n = grids[key], real[key]
        view = {"": (g, n[0] + n[2], n[1] + n[3]), "1": (thin.T @ g @ thin, n[0], n[1]), "2": (late.T @ g @ late, n[2], n[3])}
        mine, money = defaultdict(list), defaultdict(list)
        for kind, whose, line, by in found[key]:
            half = whose[-1:] if whose[-1:] in ("1", "2") else ""
            p, h, a = view[half]
            who = whose.removesuffix(half) if half else whose
            if not half and kind in ("total", "team") and anchors[key][who][0] == line:
                continue
            if kind in ("total", "team"):
                c, x = (T, h + a) if who == "all" else (H, h) if who == "home" else (A, a)
                wins = {"OT_OVER": (c > line, x > line), "OT_UNDER": (c < line, x < line)}
            else:
                m, x = H - A + line, h - a + line
                wins = {"OT_ONE": (m > 0, x > 0), "OT_CROSS": (m == 0, x == 0), "OT_TWO": (m < 0, x < 0)}
            said, won, odds = np.array([p[wins[t][0]].sum() for _, t in by]), np.array([wins[t][1] for _, t in by]), np.array([o for o, _ in by])
            name = kind + (" in a half" if half else "")
            chance[name] += list(zip(said, won))
            money[name] += list(zip(said * odds, won * odds))
            if won.any():
                i = int(np.argmax(won))
                mine[name].append(np.log(max(said[i], 1e-6) / goals.fair(list(odds))[i]))
        for name, values in mine.items():
            gain[name].append(np.mean(values))
        for name, values in money.items():
            back[name].append(100 * np.mean(values, axis=0))
    print("kind | matches | bets | fifths forecast/real | worst | log score against own odds, z | verdict | Unibet keeps by the model | came back of 100")
    for name, rows in sorted(chance.items()):
        t = np.array(rows, float)
        fifths = [(100 * t[i, 0].mean(), 100 * t[i, 1].mean()) for i in np.array_split(np.argsort(t[:, 0], kind="stable"), 5)]
        worst, against, b = max(abs(x - y) for x, y in fifths), goals.z(gain[name]), np.array(back[name])
        print(name, "|", len(b), "|", len(t), "|", " ".join(f"{x:.1f}/{y:.1f}" for x, y in fifths), "|", round(worst, 1), "|", round(against, 2), "|",
              "PASSED" if worst <= 5 and against > -2 else "FAILED", "|", round(100 - b[:, 0].mean(), 1), "|", round(b[:, 1].mean(), 1))


if __name__ == "__main__":
    main()
