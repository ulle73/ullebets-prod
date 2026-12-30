"""The corner lines of corner_lines_model.py with a chance that adjusts itself, and stakes by value. Paper bets only. Standard library only.

Written on 30 December 2026 before the first decision. Research test 392 the same day played five copies of the corner rule through 2,579 old matches.
None guessed surely better than the locked rule, so the test said that none should be built. This is the one that came closest: it guessed as well as the
locked one (z -0.2) and its 1,095 bets gave +5.2 percent +- 3.6 against +4.3 +- 3.2. The owner wants to follow it. Nothing here is proven.
  chance   Pinnacle's chance + level + trust * (Pinnacle's chance - bet365's chance), all of over, both without their margins. With trust 0 it is
           Pinnacle's and with -1 bet365's. A line that bet365 does not sell both sides of has no chance of its own there, and is left out as in the test
  learns   from odds and never from who won: how far Pinnacle itself has moved from the first price both had to its last within an hour of kickoff.
           If Pinnacle comes back towards bet365, the model trusts it less. A match counts once, however many lines it has. Every match weighs the same,
           so it moves slowly: START holds the matches of the test, and new ones are added the night after they are played
  held     to 0, with a spread of .02 for the level and .5 for the trust, as if one match told NOISE. All as in the test
  bets     as in corner_lines_model.py: the first time a line is worth at least 2 percent more than it costs, odds 1.5 to 4, one a match
  stake    value_stakes.py: 1 unit for every 10 percent the bet is worth, at most 3. The best of the ways to stake in test 388. Topplistan counts 1 unit
           a bet, as for every other model
  judged   at 300 bets, and in Topplistan. Most of its bets are also those of corner_lines_v1, so the two are not two proofs
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from ullebets_v2.ev_model import goals_model as gm, value_stakes
from ullebets_v2.ev_model.corner_lines_model import STAT, bet365_prices, pinnacle_prices

__all__ = ["STAT", "VERSION", "adjust", "bet365_prices", "known_from", "learned", "lesson", "pinnacle_prices"]
VERSION = "adaptive_corners_v1"
LEVEL, TRUST, NOISE = .02, .5, .03
SUMS = ("weight", "x", "xx", "move", "x_move")
START = dict(matches=2535, weight=2535., x=22.702068989692727, xx=2.8912231432027733, move=-2.964183105315365, x_move=-.2650461193084759)
SINCE = datetime(2026, 12, 30, 12, tzinfo=UTC)  # the last match in START had kicked off by then
LAST, RELEASE = timedelta(hours=1), timedelta(hours=3)


def known_from(start: datetime) -> datetime:
    """The midnight (UTC) from which a match may be learned from."""
    day = (start + RELEASE).replace(hour=0, minute=0, second=0, microsecond=0)
    return day if day == start + RELEASE else day + timedelta(days=1)


def lesson(moves: list[tuple[float, float]]) -> dict:
    """One match. moves: for every line, how far Pinnacle was from bet365 at first, and how far Pinnacle itself moved until its last price."""
    n = len(moves)
    return dict.fromkeys(SUMS, 0.) if not n else dict(weight=1., x=sum(x for x, _ in moves) / n, xx=sum(x * x for x, _ in moves) / n, move=sum(m for _, m in moves) / n, x_move=sum(x * m for x, m in moves) / n)


def learned(lessons: list[dict]) -> dict:
    """level and trust from START and the lessons: a straight line through the moves, held towards nothing."""
    s = {k: (START[k] + sum(r[k] for r in lessons)) / NOISE ** 2 for k in SUMS}
    a, b, d = s["weight"] + LEVEL ** -2, s["x"], s["xx"] + TRUST ** -2
    size = a * d - b * b
    return dict(level=(d * s["move"] - b * s["x_move"]) / size, trust=(a * s["x_move"] - b * s["move"]) / size, matches=START["matches"] + sum(r["weight"] > 0 for r in lessons))


def adjust(found: list[dict], prices: list[dict], said: dict) -> list[dict]:
    """The compared prices with the model's own chance and a stake. found: from goals_model.compared, with Pinnacle's chance. prices: bet365's."""
    ours, out = gm.by_line(prices), []
    for o in found:
        fair = gm.chances(o["scope"], ours.get((o["scope"], o["line"])) or {})
        if fair is None:
            continue
        over = o["probability"] if o["side"] == "over" else 1 - o["probability"]
        over = min(max(over + said["level"] + said["trust"] * (over - fair["over"]), .01), .99)
        chance = over if o["side"] == "over" else 1 - over
        ev = chance * o["odds"] - 1
        out.append({**o, "pinnacle_chance": o["probability"], "probability": chance, "fair_odds": 1 / chance, "ev": ev, "stake": value_stakes.stake(ev)})
    return out
