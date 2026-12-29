"""Paper bets at bet365 on a line that has stood still while bet365's own goal odds have moved. Standard library only.

Written on 29 December 2026, when no result of any match it looks at had been read for it. Nothing here is proven.
  why      Unibet works out shots, shots on target and corners again the moment its goal odds change (test 286). bet365 does not: on its stored answers
           the goal odds had moved the expected count by two percent or more 141 times, and 111 times line and odds were exactly the same (test 383).
           On 577 old matches the counts did move with the goal odds. The same rule on Unibet's first line, had it stood still, gave 126 bets (test 384)
  since    the first stored answer where a team's or the total's lines and odds were what they are now, without a change in between
  count    what the odds point at, moved by what 218 has learned that goals mean for the count: FORM is own goals and the other team's, in logs
  bets     over or under, odds 1.5 to 4, worth at least 2 percent more than they cost. The one worth most, once per match and statistic, the first time
           there is one. It is never changed
  answers  the source fetches the parts of an answer at different times. One where the lines and the goal odds are more than ten minutes apart is left
           out, since a line that only the source is slow with cannot be bought
  worth    by Unibet's last odds, which follow the goal odds (test 383: never still after a move). bet365's own last odds would say nothing, since a line
           that stands still until kickoff is the last one too. unibet_says below: the same line, over, without the fee in leaderboard_rules.py.
           Unibet sells no under on shots, so the chance of an under is what the over leaves
  judged   by that worth and the profit as every model on the leaderboard, and by its own profit at 300 bets
"""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from math import exp, log

from ullebets_v2.ev_model import average_model as am
from ullebets_v2.ev_model.bet365_model import BOOK, market_mean, spread_of
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.ev_model.leaderboard_rules import FEE
from ullebets_v2.ev_model.other_books_model import two_sided
from ullebets_v2.odds.book_comparison import STATS
from ullebets_v2.odds.other_books_format import from_bet365

VERSION = "standing_line_v1"
FORM = {"totalShots": (.406, -.071), "shotsOnGoal": (.515, -.035), "cornerKicks": (.368, -.125)}  # the middle of 218's own on 29 December 2026
PART = {"totalShots": "other", "shotsOnGoal": "other", "cornerKicks": "corners"}  # where in the answer the lines are
SCOPES = ("all", "away", "home")
SOURCE = 600  # seconds
FRESH = timedelta(minutes=30)  # an answer older than this is not bought on
WORTH, NEEDED = .02, 300


def goals(event: dict) -> tuple[float, float] | None:
    """Expected goals in bet365's own 1X2 and goal lines."""
    markets, three, lines = (event.get("main") or {}).get("sp") or {}, {}, defaultdict(dict)
    for o in (markets.get("full_time_result") or {}).get("odds") or []:
        try:
            three["X" if o["name"] == "Draw" else o["name"]] = float(o["odds"])
        except (KeyError, TypeError, ValueError):
            continue
    for name in ("goals_over_under", "alternative_total_goals"):
        for o in (markets.get(name) or {}).get("odds") or []:
            try:
                lines[float(o["name"])][o["header"]] = float(o["odds"])
            except (KeyError, TypeError, ValueError):
                continue
    return am.goals_from_odds(three, [(line, v.get("Over"), v.get("Under")) for line, v in sorted(lines.items())])


def read(payload: dict) -> dict | None:
    """One stored answer: the goal odds and, for each statistic fetched beside them, its lines."""
    event = next(iter(payload.get("results") or []), None)
    found = goals(event) if isinstance(event, dict) else None
    if not found:
        return None
    at, ladders = lambda name: int((event.get(name) or {}).get("updated_at") or 0), (from_bet365(payload, 0) or {}).get("ladders") or {}  # noqa: E731
    return dict(goals=found, ladders={s: ladders[s] for s in STATS if ladders.get(s) and at(PART[s]) and abs(at(PART[s]) - at("main")) <= SOURCE})


def moved(stat: str, before: tuple[float, float], after: tuple[float, float]) -> dict:
    """scope -> how far the count should have moved, in logs."""
    own, other = FORM[stat]
    count = lambda g: (g[0] ** own * g[1] ** other, g[1] ** own * g[0] ** other)  # noqa: E731
    a, b = count(before), count(after)
    return dict(home=log(b[0] / a[0]), away=log(b[1] / a[1]), all=log(sum(b) / sum(a)))


def unibet_says(stat: str, bet: dict, last: float | None) -> dict | None:
    """The chance of a graded bet by Unibet's last odds on over at the same line, without its fee."""
    if not last:
        return None
    above = 1 / last - FEE["unibet", stat]
    return dict(odds=last, chance=round(above if bet["side"] == "over" else 1 - above, 4))


def _price(rows: list[dict], scope: str) -> list[tuple]:
    return sorted((r["line"], r["over"], r.get("under") or 0.) for r in rows if r["scope"] == scope)


def decide(stat: str, readings: list[dict], learned: dict) -> dict:
    """readings: the answers of one match in order, as read() gives them with at. The bet is on the last one."""
    seen = [r for r in readings if r["ladders"].get(stat)]
    out = dict(quotes=[], bet=None)
    if not seen or seen[-1] is not readings[-1]:
        return out
    now, options = seen[-1], []
    for scope in SCOPES:
        price = _price(now["ladders"][stat], scope)
        rows = [r for r in two_sided(now["ladders"][stat]) if r["scope"] == scope and r["line"] % 1 == .5]
        market = market_mean(rows, learned, scope) if rows else None
        if market is None:
            continue
        since = now
        for r in reversed(seen[:-1]):
            if _price(r["ladders"][stat], scope) != price:
                break
            since = r
        shift = moved(stat, since["goals"], now["goals"])[scope]
        mean = market * exp(shift)
        for r in rows:
            chance = over(r["line"], mean, spread_of(learned, scope))
            quote = dict(scope=scope, line=float(r["line"]), over=float(r["over"]), under=float(r["under"]), market_mean=market, blend_mean=mean, blend=chance,
                         since=since["at"], goals_since=dict(home=since["goals"][0], away=since["goals"][1]))
            out["quotes"].append(quote)
            for side, p in (("over", chance), ("under", 1 - chance)):
                if am.ODDS[0] <= quote[side] <= am.ODDS[1] and p * quote[side] - 1 >= WORTH:
                    options.append(dict(scope=scope, side=side, line=quote["line"], book=BOOK, odds=quote[side], probability=p, ev=p * quote[side] - 1, expected=mean,
                                        market_expected=market, since=since["at"], goals_since=quote["goals_since"], goals_now=dict(home=now["goals"][0], away=now["goals"][1])))
    return dict(out, bet=min(options, key=lambda o: (-o["ev"], o["scope"], o["line"], o["side"])) if options else None)
