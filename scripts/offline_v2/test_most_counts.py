"""Which team gets the most corners, shots, tackles and so on: is the chance fair? Read only.

Forecast for each team as on the pages: league mean at the venue, plus the team's own gap, plus the gap the opponent draws, with the
weights in teamprofiles/habits.py unchanged. The difference between the teams is taken as normal around the difference of the forecasts,
with variance = c * (sum of the forecasts), rounded to whole numbers. c is the only number fitted, on matches before 2026-09-15.
Gate, set before the first run, on the later matches, for each statistic on its own:
  1. lower log loss of home most / level / away most than the league means with their own c, z >= 3;
  2. the chance of home most, and of away most, at most 5 points off in every fifth of the forecasts;
  3. level at most 3 points off over all matches.
With --odds, corners only (the one that passed): our chance against Unibet's last stored price for most corners before kickoff, margin taken
out in proportion. Gate, set before that run: value may be claimed only if picks with chance * odds > 1.05 number 100 or more and return above
0 with z >= 2. The log losses of the two are printed so that the page can say which one is closer.
Usage: python scripts/offline_v2/test_most_counts.py [--odds]
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import UTC
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

import test_match_counts as counts  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.support.added_leagues import ADDED_LEAGUES  # noqa: E402
from ullebets_v2.teamprofiles.habits import NEXT_COUNTS, NOT_SHOWN, STAT_HABITS  # noqa: E402

FROM_HABITS = ("totalShots", "shotsOnGoal", "cornerKicks")
STATS = ("cornerKicks",) if "--odds" in sys.argv else (*FROM_HABITS, *NEXT_COUNTS)
MOST_CORNERS = 1001159807


def three_way(home: np.ndarray, away: np.ndarray, c: float) -> np.ndarray:
    """Chance of home most, level, away most."""
    gap, sd = home - away, np.sqrt(c * (home + away))
    more, less = norm.sf((.5 - gap) / sd), norm.cdf((-.5 - gap) / sd)
    return np.column_stack([more, 1 - more - less, less])


def loss(home: np.ndarray, away: np.ndarray, c: float, result: np.ndarray) -> np.ndarray:
    return -np.log(np.clip(three_way(home, away, c)[np.arange(len(result)), result], 1e-9, 1))


def fit(home: np.ndarray, away: np.ndarray, result: np.ndarray) -> float:
    return float(minimize_scalar(lambda c: loss(home, away, c, result).sum(), bounds=(.1, 10), method="bounded").x)


def last_price(database, match_key: str, start) -> list[float] | None:
    """Decimal odds for home most, level, away most in the last stored answer before kickoff that has the offer open."""
    rows = database.raw_odds_kambi.aggregate([
        {"$match": {"match_key": match_key, "payload_kind": "event_odds", "source_provider": "kambi", "fetched_at": {"$lt": start}}},
        {"$sort": {"fetched_at": -1}}, {"$limit": 5},
        {"$project": {"_id": 0, "home": {"$first": "$payload.events.homeName"},
                      "offers": {"$filter": {"input": "$payload.betOffers", "as": "o", "cond": {"$eq": ["$$o.criterion.id", MOST_CORNERS]}}}}},
    ], maxTimeMS=20000)
    for row in rows:
        for offer in row["offers"]:
            sides = {p.get("type"): p for p in offer.get("outcomes", [])}
            if (offer["criterion"].get("lifetime") == "FULL_TIME" and offer["betOfferType"]["id"] == 2 and set(sides) == {"OT_ONE", "OT_CROSS", "OT_TWO"}
                    and all(p.get("status") == "OPEN" and (p.get("odds") or 0) > 1000 for p in sides.values())
                    and (not row.get("home") or sides["OT_ONE"].get("participant") in (None, row["home"]))):
                return [sides[k]["odds"] / 1000 for k in ("OT_ONE", "OT_CROSS", "OT_TWO")]
    return None


def against_odds(database, chosen: list[dict], home: np.ndarray, chance: np.ndarray, result: np.ndarray) -> None:
    found = [(i, last_price(database, chosen[int(n)]["key"], chosen[int(n)]["start"])) for i, n in enumerate(home[:, 0])]
    keep = [i for i, odds in found if odds]
    odds, chance, result = np.array([o for _, o in found if o]), chance[keep], result[keep]
    price = 1 / odds / (1 / odds).sum(1, keepdims=True)
    row = np.arange(len(result))
    ours, theirs = -np.log(chance[row, result]), -np.log(price[row, result])
    gain = theirs - ours
    print(f"  Unibet: {len(result)} of {len(home)} matches with odds, margin {100 * ((1 / odds).sum(1).mean() - 1):.1f} %, log loss ours {ours.mean():.4f} "
          f"Unibet {theirs.mean():.4f}, z for ours {gain.mean() / gain.std(ddof=1) * np.sqrt(len(gain)):.2f}")
    back = np.where(np.arange(3) == result[:, None], odds, 0) - 1
    picks = back[chance * odds > 1.05]
    if len(picks) > 1:
        z = picks.mean() / picks.std(ddof=1) * np.sqrt(len(picks))
        print(f"  picks {len(picks)}, return {100 * picks.mean():+.1f} %, z {z:.2f} | value {'PASSED' if len(picks) >= 100 and picks.mean() > 0 and z >= 2 else 'failed'}"
              f" | every bet blind {100 * back.mean():+.1f} %")


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    found: dict[str, dict] = defaultdict(dict)
    for r in database.match_stats_canonical.find({"stat_key": {"$in": list(STATS)}, "period": "ALL", "scope": {"$in": ["home", "away"]}},
                                                 {"_id": 0, "match_key": 1, "stat_key": 1, "scope": 1, "actual_value": 1}):
        if r["actual_value"] is not None:
            found[r["match_key"]][r["stat_key"], r["scope"]] = float(r["actual_value"])
    fields = {"_id": 0, "match_key": 1, "league_key": 1, "home_team_key": 1, "away_team_key": 1, "start_time": 1}
    matches = sorted(({"key": r["match_key"], "league": r["league_key"], "home": r["home_team_key"], "away": r["away_team_key"],
                       "start": r["start_time"].replace(tzinfo=r["start_time"].tzinfo or UTC), **found[r["match_key"]]}
                      for r in database.match_results_canonical.find({}, fields)
                      if r.get("start_time") and r.get("home_team_key") and r["match_key"] in found), key=lambda m: m["start"])
    for stat in STATS:
        chosen = [m for m in matches if (stat, "home") in m and (stat, "away") in m and (m["league"], stat) not in NOT_SHOWN]
        weights = {whose: trust for key, whose, trust in STAT_HABITS.values() if key == stat}
        counts.TRUST[stat] = NEXT_COUNTS.get(stat) or (weights["for"], weights["against"])
        data = counts.rows_for(chosen, stat)
        home, away = data[::2], data[1::2]
        late, added = home[:, 1] == 1, np.array([chosen[int(n)]["league"] in ADDED_LEAGUES for n in home[:, 0]])
        h, a = (np.clip(x[:, 2:5].sum(1), .2, None) for x in (home, away))
        result = 1 - np.sign(home[:, 5] - away[:, 5]).astype(int)
        c, plain = fit(h[~late], a[~late], result[~late]), fit(home[~late, 2], away[~late, 2], result[~late])
        gain = loss(home[late, 2], away[late, 2], plain, result[late]) - loss(h[late], a[late], c, result[late])
        z = gain.mean() / gain.std(ddof=1) * np.sqrt(len(gain))
        chance, real = three_way(h[late], a[late], c), result[late]
        off, shown = [], []
        for side in (0, 2):
            for i in np.array_split(np.argsort(chance[:, side]), 5):
                off.append(100 * ((real[i] == side).mean() - chance[i, side].mean()))
                shown.append(f"{100 * chance[i, side].mean():.0f}/{100 * (real[i] == side).mean():.0f}")
        level = 100 * ((real == 1).mean() - chance[:, 1].mean())
        passed = z >= 3 and max(map(abs, off)) <= 5 and abs(level) <= 3
        print(f"{stat} {counts.TRUST[stat]}: {(~late).sum()} matches to fit, {late.sum()} to check ({(late & added).sum()} in the two new leagues), c {c:.3f}, z {z:.2f}")
        print(f"  home most chance/real {' '.join(shown[:5])} | away most {' '.join(shown[5:])} | worst {max(map(abs, off)):.1f} | level {level:+.1f} | "
              f"favourite right {100 * (np.where(chance[:, 0] > chance[:, 2], 0, 2) == real).mean():.0f} % | {'PASSED' if passed else 'failed'}")
        if "--odds" in sys.argv:
            against_odds(database, chosen, home[late], chance, real)


if __name__ == "__main__":
    main()
