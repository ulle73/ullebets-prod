"""Do even matches, weekday matches and evening matches have more of something than the two teams usually have together? Read only.

Written before the numbers were seen. Each match is compared with what the two teams were expected to have together from earlier matches only
(add_expected in test_bets_together.py), so that a kind of match played by certain teams does not decide.
  even      goal difference expected before the match (the strength from test_live_goals.py, xG share 0.8 and trust 6 as on the site): the third of
            the matches with the smallest against the third with the largest.
  weekday   Monday to Thursday against Friday to Sunday, local time.
  evening   kickoff 19:30 or later against earlier, local time.
Counted: goals, shots, corners and yellow cards of both teams. Twelve questions, so
  TRUE   the 99.6 % interval of the difference (matches drawn again) leaves out zero, and the sign is the same before and after 2026-09-15
  NO     otherwise, if the whole 95 % interval lies within 8 % of the usual number
  OPEN   anything else
Beside it, not a test: what even and uneven matches have as they are, and who gets the cards in the uneven ones.
Usage: python scripts/offline_v2/measure_match_kinds.py
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from measure_match_beliefs import ZONES  # noqa: E402
from test_bets_together import SPLIT, add_expected, matches  # noqa: E402
from test_live_goals import before  # noqa: E402
from test_team_habits import load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

PLACES = {**ZONES, "brasileirao-serie-a": "America/Sao_Paulo", "a-league-men": "Australia/Sydney"}
COUNTS = ("goals", "shots", "corners", "cards")
RNG = np.random.default_rng(1)


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    rows = matches(database)
    for m in rows:  # a match without a yellow card has no row for it
        if ("fouls", "home") in m["real"]:
            for side in ("home", "away"):
                m["real"].setdefault(("cards", side), 0.0)
    add_expected(rows)
    shots, _, results, _ = load(database)
    results = {k: r for k, r in results.items() if r.get("home_score") is not None and r.get("away_score") is not None}
    strength = before(sorted(results, key=lambda k: results[k]["start_time"]), results, shots, 0.8, 6)
    kinds: dict = {"even": [], "weekday": [], "evening": []}
    gaps = {m["key"]: strength[m["key"]][0][0] - strength[m["key"]][0][1] for m in rows if m["key"] in strength}
    small, large = np.quantile(np.abs(list(gaps.values())), [1 / 3, 2 / 3])
    print(f"{len(rows)} matches, {len(gaps)} with a strength; even up to {small:.2f} goals, uneven from {large:.2f}")
    for m in rows:
        if m["key"] in gaps and not small < abs(gaps[m["key"]]) < large:
            kinds["even"].append((m, abs(gaps[m["key"]]) <= small))
        if m["league"] in PLACES:
            start = datetime.fromisoformat(m["at"].replace("Z", "+00:00").replace(" ", "T", 1))
            start = (start if start.tzinfo else start.replace(tzinfo=ZoneInfo("UTC"))).astimezone(ZoneInfo(PLACES[m["league"]]))
            kinds["weekday"].append((m, start.weekday() < 4))
            kinds["evening"].append((m, start.hour * 60 + start.minute >= 1170))
    for name, found in kinds.items():
        for what in COUNTS:
            data = np.array([(sum(m["real"][what, s] for s in ("home", "away")), sum(m["expected"][what, s] for s in ("home", "away")), hit, m["day"] >= SPLIT)
                             for m, hit in found if (what, "home") in m["expected"] and (what, "home") in m["real"] and (what, "away") in m["real"]], float)
            hit, late, over = data[:, 2] > 0, data[:, 3] > 0, data[:, 0] - data[:, 1]
            one, other = over[hit], over[~hit]
            again = [RNG.choice(one, len(one)).mean() - RNG.choice(other, len(other)).mean() for _ in range(6000)]
            far_low, low, high, far_high = np.percentile(again, [.2, 2.5, 97.5, 99.8])
            gap, usual = one.mean() - other.mean(), data[:, 0].mean()
            halves = [over[hit & part].mean() - over[~hit & part].mean() for part in (~late, late)]
            verdict = "TRUE" if (far_low > 0 or far_high < 0) and min(np.sign(halves)) == max(np.sign(halves)) else "NO" if max(-low, high) <= .08 * usual else "OPEN"
            print(f"{name}, {what}: {data[hit, 0].mean():.2f} against {data[~hit, 0].mean():.2f} as they are; {gap:+.2f} [{low:+.2f}, {high:+.2f}] beyond the teams' own, "
                  f"halves {halves[0]:+.2f} {halves[1]:+.2f}, {hit.sum()} / {(~hit).sum()} matches -> {verdict}")
    for label, use in (("even", lambda g: abs(g) <= small), ("uneven", lambda g: abs(g) >= large)):
        both = [(m["real"]["cards", "home" if gaps[m["key"]] > 0 else "away"], m["real"]["cards", "away" if gaps[m["key"]] > 0 else "home"])
                for m in rows if m["key"] in gaps and use(gaps[m["key"]]) and ("cards", "home") in m["real"]]
        print(label, "cards favourite, other:", np.round(np.mean(both, axis=0), 2), len(both))


if __name__ == "__main__":
    main()
