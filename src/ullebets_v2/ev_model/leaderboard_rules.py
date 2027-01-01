"""How the paper models are compared with each other. Standard library only. Places no bets and stops no model.

Written on 29 December 2026 before the first match it counts had started. The old bets of 218 and the count model had been seen, so they are left out.
  matches  verdict and place: kickoff from BEGIN on, the same for every model. Bets marked placed_late never count
           The figures on the page show the graded bets before that too, since the owner wants to see them. They decide nothing
  bets     218 and the count model bet on the same thing at several times. Only their first bet on a match and statistic counts, as for the others
  worth    what a bet is worth by the last odds before kickoff at the same bookmaker, without its fee: odds * (1 / last odds - fee) - 1.
           To beat the last odds is not enough, since they hold the fee (test 369: 218 beat them and was still worth less than it cost).
           FEE is in chance. Unibet's on shots are what 218 had learned that day, since Unibet sells no under there. The others are half of what
           the two sides add up to over 1 on stored odds: 4.5 on 1,613 prices at Unibet, 4.0 on 360 at bet365.
           When bet365 has moved its line there are no last odds on ours. Then the chance comes from the line it moved to (on_our_line in bet365_model.py).
           Added later on 29 December, when no bet at bet365 had been graded, since those bets are the ones where the price moved most
           Linor som står still is measured by Unibet's last odds, since bet365's last odds are the line it says is wrong (standing_line_model.py)
           Mål på bet365, Asiatiska hörnor, Alla hörnlinor, Flera hörnspel and Hörnor med lagform are measured by bet365's last odds on every side of the same line, so its margin is taken out and not estimated (goals_model.py)
           Skott med lagform and Skott på mål med lagform are measured by bet365's last odds without its margin too, worked out from the line it has when ours is gone (team_shots_model.py, team_target_model.py)
           Mål med färska odds is measured by Pinnacle's last odds, since bet365 is not read again near kickoff (fresh_goals_model.py)
           Hörnor per halvlek has no last odds at all, so it can be dropped here but not be promising. Its own demands are in corner_halves_model.py
           Lås om oddset rör sig is measured as in lock_model.py: a locked bet by its safe profit
  verdict  read twice, on the first 100 and the first 300 graded bets, and never in between. Matches are the unit, since bets on one match win together
             promising  worth is surely above zero, and the profit is above zero too
             drop       worth is surely below zero and the profit is not above it, or the profit is surely below zero
             even       neither
           Surely: LIMIT standard errors. With MODELS models read twice, there is then at most a 5 percent risk that any one worth nothing is called promising.
           Worth counts only when at least half of the bets have last odds
  place    from 30 bets with last odds, by worth less its uncertainty, so that a few lucky bets do not lead
Tipsterkopian has four rows, one for each of its tests, and a verdict of its own on its page (tipster_copy_model.py). Every bet in A is in B too.
Promising is not proven. Each model's own rule, written in its own file, still stands.
"""
from __future__ import annotations

from datetime import UTC, datetime
from math import sqrt
from statistics import NormalDist, mean

BEGIN = datetime(2026, 12, 29, 12, tzinfo=UTC)
LOOKS = (100, 300)
PLACED = 30
MODELS = 26  # 9 until the evening of 29 December, 12 after that night, 13 to 18 on 30 December and 19 to 25 on 31 December and 26 on 1 January, when no model had been read. The copy of a tipster has a row for each of its four tests. More models mean a stricter limit
LIMIT = NormalDist().inv_cdf(1 - .05 / (MODELS * len(LOOKS)))
FEE = {("unibet", "totalShots"): .12, ("unibet", "shotsOnGoal"): .07, ("unibet", "cornerKicks"): .045,
       **{("bet365", stat): .04 for stat in ("totalShots", "shotsOnGoal", "cornerKicks")}}


def worth(book: str, stat: str, odds: float, last: float | None) -> float | None:
    return odds * (1 / last - FEE[book, stat]) - 1 if last else None


def measured(rows: list[dict], field: str) -> tuple[int, float | None, float | None]:
    """How many bets have the field, its mean, and the standard error with the match as the unit."""
    known = [r for r in rows if r[field] is not None]
    if not known:
        return 0, None, None
    average, matches = mean(r[field] for r in known), {}
    for r in known:
        matches[r["match"]] = matches.get(r["match"], 0.) + r[field] - average
    n = len(matches)
    return len(known), average, sqrt(n / (n - 1) * sum(x * x for x in matches.values())) / len(known) if n > 1 else None


def verdict(rows: list[dict], limit: float = LIMIT) -> dict:
    """rows: graded bets with match, start, id, profit and worth. limit: standard errors. The one list of daily_list.py has its own."""
    look = max((n for n in LOOKS if len(rows) >= n), default=None)
    if look is None:
        return dict(status="early", bets=None)
    first = sorted(rows, key=lambda r: (r["start"], r["id"]))[:look]
    _, profit, wide = measured(first, "profit")
    known, value, narrow = measured(first, "worth")
    judged = 2 * known >= look and narrow is not None
    if judged and value - limit * narrow > 0 and profit > 0:
        status = "promising"
    elif (judged and value + limit * narrow < 0 and profit <= 0) or profit + limit * wide < 0:
        status = "drop"
    else:
        status = "even"
    return dict(status=status, bets=look)


def order(models: list[dict]) -> list[dict]:
    """The careful value first. Those with too few bets come after, without a place, the one with most graded bets first."""
    ready = [m for m in models if m["since"]["bets"] >= PLACED and m["since"]["spread"] is not None]
    ready.sort(key=lambda m: m["since"]["spread"] - m["since"]["average"])
    rest = sorted((m for m in models if m not in ready), key=lambda m: -m["settled"])
    return [{**m, "place": i} for i, m in enumerate(ready, 1)] + [{**m, "place": None} for m in rest]
