"""test_shooter_prices.py once more, now that minutes are stored and void bets are known. Read only.

Same rule, same split and the same gate as then, unchanged: chance x odds > 1.05 on over 0.5, at least 300 bets a market, a return above zero and z >= 2 with the match
as the unit. The only difference: a bet counts when the player came on and is void otherwise, instead of a span between "strict" and "kind".
Beside it, without a gate: what came back by odds for those who started and those who came on, for shots, shots on target and goals.
TEST STARTS, written after the lines above had been seen but before its own run: the chance to score of a player who starts, a curve on log(odds - 1) as in
test_scorer_odds.py with the same limits. Fitted on the earlier half of the matches, checked on the later: at most 3 points off in every fifth and in the top
twentieth, and better than one chance for all with z >= 3.
Usage: python scripts/offline_v2/test_shooter_prices_exact.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from player_bet_returns import count  # noqa: E402
from test_player_fouls import by_match, loss, rule, who  # noqa: E402
from test_scorer_odds import prices as scorer_prices  # noqa: E402
from test_shooter_prices import MARKETS, chances, last_prices  # noqa: E402
from test_team_habits import SPLIT, load, logistic  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

FIELDS = ("minutesPlayed", "goals", "onTargetScoringAttempt", "shotOffTarget", "blockedScoringAttempt", "totalShots")


def back(rows: np.ndarray) -> tuple[float, float]:
    """Of 100, and its standard error with the match as the unit."""
    gain = rows[:, 1] * rows[:, 2]
    each = [(gain[rows[:, 0] == m].sum(), (rows[:, 0] == m).sum()) for m in np.unique(rows[:, 0])]
    mean = gain.mean()
    return 100 * mean, 100 * sum((s - mean * n) ** 2 for s, n in each) ** 0.5 / len(gain)


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    shots, _, results, _ = load(database)
    fields = {f"{side}.{f}": 1 for side in ("home", "away") for f in ("player_id", "name", "substitute", *(f"statistics.{x}" for x in FIELDS))}
    squads = {r["match_key"]: r for r in database.raw_player_stats.find({}, {"_id": 0, "match_key": 1, **fields})}
    number = {key: i for i, key in enumerate(sorted(squads))}
    quoted = last_prices(database)
    everything = {market: {key: q for (key, name), (_, q) in quoted.items() if name == market and key in squads} for market in MARKETS}
    everything["goals"] = scorer_prices(database, {k: r for k, r in results.items() if k in squads and r.get("start_time")})
    for market, matches in everything.items():
        what = {"shot": "shots"}.get(market, market)
        ours = chances(shots, results, market) if market in MARKETS else {}
        rows, picks = [], []
        for key, quotes in matches.items():
            for name, odds in quotes.items():
                if p := who(name, [*squads[key]["home"], *squads[key]["away"]]):
                    hit = count(p["statistics"], what) > 0.5
                    rows.append((number[key], odds, hit, not p.get("substitute")))
                    known = ours.get((key, p["player_id"]))
                    if known and results[key]["start_time"] >= SPLIT and known[0] * odds > 1.05:
                        picks.append((number[key], odds, hit, not p.get("substitute"), known[0]))
        a = np.array(rows, float)
        print(f"\n{market} over 0.5: {len(np.unique(a[:, 0]))} matches")
        for low, high in ((1, 1000), (1, 1.5), (1.5, 2), (1, 3), (2, 3), (3, 1000)):
            r = a[(a[:, 1] >= low) & (a[:, 1] < high)]
            if len(r) >= 200:
                print(f"  odds {low}-{high}:", " | ".join(f"{name} {len(q)} bets, back {back(q)[0]:.1f} +- {1.96 * back(q)[1]:.1f}" for name, q in
                      (("all", r), ("started", r[r[:, 3] > 0]), ("came on", r[r[:, 3] == 0])) if len(q) >= 50))
        if market == "goals":
            order = {key: i for i, key in enumerate(sorted(squads, key=lambda k: results[k]["start_time"] if k in results else SPLIT))}
            when = np.array([order[key] for key in sorted(squads)])
            s = a[a[:, 3] > 0]
            t = when[s[:, 0].astype(int)]
            cut = np.median(np.unique(t))
            x, y, early = np.log(s[:, 1:2] - 1), s[:, 2], t < cut
            p, later = rule(x[early], y[early])(x[~early]), y[~early]
            by = np.argsort(p)
            off = [(100 * p[i].mean(), 100 * later[i].mean()) for i in [*np.array_split(by, 5), by[-len(by) // 20:]]]
            worst = max(abs(q - w) for q, w in off)
            z = by_match(loss(np.full(len(later), y[early].mean()), later) - loss(p, later), t[~early])
            print("  TEST STARTS", int(early.sum()), len(later), "| curve", np.round(logistic(x[early], y[early]), 4), "| forecast/real", " ".join(f"{q:.1f}/{w:.1f}" for q, w in off),
                  "| worst", round(worst, 1), "| z", round(z, 2), "|", "PASSED" if worst <= 3 and z >= 3 else "FAILED")
        if picks:
            k = np.array(picks, float)
            mean, error = back(k)
            z = (mean - 100) / error
            print(f"  TEST picks {len(k)} | our chance {100 * k[:, 4].mean():.1f} real {100 * k[:, 2].mean():.1f} | back {mean:.1f} | z {z:.2f} |",
                  "PASSED" if len(k) >= 300 and mean > 100 and z >= 2 else "FAILED")
            s = k[k[:, 3] > 0]
            print(f"  of them started, no gate: {len(s)} | chance {100 * s[:, 4].mean():.1f} real {100 * s[:, 2].mean():.1f} | back {back(s)[0]:.1f} +- {1.96 * back(s)[1]:.1f}")


if __name__ == "__main__":
    main()
