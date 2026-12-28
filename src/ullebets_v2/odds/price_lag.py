"""Does bet365 follow Unibet, or Unibet bet365? Standard library only. Written on 28 December 2026, before the first match had been followed.

Three moments in a row where both were read within NEAR of each other. The count each one's odds point at stands for its opinion.
  first to second   one of them moves by at least MOVED. That is a move, counted once with each of them as the one that moved
  same_time         how much of the move the other one made meanwhile
  after             how much of it the other one made between the second and the third moment. 0: it never comes after. 1: all of it comes later
  goes_on           how much further the first one went itself. If prices drift the same way for hours, after is above zero without anyone being slow
A fee or a level that differs between them falls away, since only changes are used. Noise in the other one's odds cannot make it look slow, since the
move is measured on the first one alone. The matches decide the error, not the lines.
The test:
  bet365 is slow    after is above zero by at least NEEDED errors where Unibet moved, and larger than goes_on. Read at 100, 200 and 400 matches with a
                    move. Not there at 400: rejected
  it is no profit   a price that comes after can still be too low to win with. A model that bets on it gets a rule and a test of its own
"""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from math import log, sqrt

from ullebets_v2.ev_model import average_model as am
from ullebets_v2.ev_model.other_books_model import inner, two_sided
from ullebets_v2.odds.book_comparison import BOOKS, STATS, utc

NEAR = timedelta(minutes=20)
APART = timedelta(minutes=8)  # two moments closer than this are the same moment
MOVED = .01  # one percent of the count
READ_AT, NEEDED = (100, 200, 400), 2.3


def opinions(stat: str, unibet: dict, ladder: list[dict], learned: dict) -> dict:
    """scope -> log of the count at each book. unibet: (scope, line) -> over and under. The same fee for Unibet at every moment, so that it falls away."""
    out = {}
    for scope in ("all", "home", "away"):
        mine = [dict(line=line, **q) for (s, line), q in unibet.items() if s == scope and am.usable(stat, dict(line=line, **q))]
        theirs = [r for r in two_sided(ladder) if r["scope"] == scope and r["line"] % 1 == .5]
        means = am.fair_mean(mine, learned["stages"]["first"]["add"], inner(learned, scope)), am.fair_mean(theirs, None, inner(learned, scope))
        if all(means):
            out[scope] = dict(zip(BOOKS, map(log, means)))
    return out


def moments(readings: list[dict], unibet: dict, stats: dict) -> dict:
    """(match, stat) -> moments in order. readings: bet365's rows of any kind before kickoff. unibet: the answer of unibet_readings."""
    out = defaultdict(list)
    for r in sorted(readings, key=lambda r: utc(r["fetched_at"])):
        at = utc(r["fetched_at"])
        for stat in STATS:
            near = [u for u in unibet.get((r["match_key"], stat), []) if abs(u["at"] - at) <= NEAR]
            if not near or stat not in stats or not r["ladders"].get(stat):
                continue
            mine = min(near, key=lambda u: (abs(u["at"] - at), u["at"]))
            before = out[r["match_key"], stat]
            if before and (at - before[-1]["at"] < APART or before[-1]["unibet_at"] == mine["at"]):
                continue
            if found := opinions(stat, mine["rows"], r["ladders"][stat], stats[stat]):
                before.append(dict(at=at, unibet_at=mine["at"], scopes=found))
    return dict(out)


def moves(rows: dict) -> list[dict]:
    """Every move, and what both did next."""
    out = []
    for (match, stat), seen in rows.items():
        for a, b, c in zip(seen, seen[1:], seen[2:]):
            for scope in sorted(set(a["scopes"]) & set(b["scopes"]) & set(c["scopes"])):
                first, then = ({k: y["scopes"][scope][k] - x["scopes"][scope][k] for k in BOOKS} for x, y in ((a, b), (b, c)))
                for leader, other in (BOOKS, BOOKS[::-1]):
                    if abs(first[leader]) >= MOVED:
                        out.append(dict(match_key=match, stat_key=stat, scope=scope, leader=leader, move=first[leader], same_time=first[other], after=then[other], goes_on=then[leader]))
    return out


def share(rows: list[dict], name: str) -> dict:
    """What was done as a share of the move, larger moves counting more. The error is taken between matches."""
    per_match = defaultdict(lambda: [0., 0.])
    for r in rows:
        pair = per_match[r["match_key"]]
        pair[0], pair[1] = pair[0] + r["move"] * r[name], pair[1] + r["move"] ** 2
    n, size = len(per_match), sum(b for _, b in per_match.values())
    if n < 2:
        return dict(share=None, error=None)
    value = sum(a for a, _ in per_match.values()) / size
    return dict(share=round(value, 3), error=round(sqrt(n / (n - 1) * sum((a - value * b) ** 2 for a, b in per_match.values())) / size, 3))


def summary(rows: dict) -> dict:
    found, out = moves(rows), dict(matches_followed=len({m for (m, _), seen in rows.items() if len(seen) >= 3}))
    for leader in BOOKS:
        mine = [m for m in found if m["leader"] == leader]
        out[f"{leader}_moves"] = dict(matches=len({m["match_key"] for m in mine}), moves=len(mine), **{name: share(mine, name) for name in ("same_time", "after", "goes_on")})
    lead = out["unibet_moves"]
    n, after = lead["matches"], lead["after"]
    slow = n >= READ_AT[0] and after["error"] and after["share"] >= NEEDED * after["error"] and after["share"] > lead["goes_on"]["share"]
    return dict(out, next_reading=next((x for x in READ_AT if x > n), None), rule=f"read at {READ_AT} matches, after above {NEEDED} errors and above goes_on",
                bet365_is_slow="SEEN" if slow else "REJECTED" if n >= READ_AT[-1] else "UNPROVEN")
