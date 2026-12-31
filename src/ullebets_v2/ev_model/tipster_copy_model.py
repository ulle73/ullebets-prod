"""Paper bets by a copy of a tipster's way of counting shots. Four tests, locked as lhd_copy_v1 in research test 403. Standard library only.

Written on 31 December 2026 before the first match it counts had started. Nothing here is proven: the weights were fitted to the bets the tipster chose on old
matches, and by bet365's last odds those bets were worth less than they cost.
  count    the league's level this season, at home or away, times how much more the team makes, times how much more the other team lets through.
           The two last seasons count less (SEASONS), a match in another league less still (OTHER), and every team is pulled towards one by PULL matches
  sees     only matches that began at least SEEN before the odds were read. Both teams need LEAST matches this season
  line     bet365: the line where over and under cost most nearly the same, and the side worth most. Unibet, which sells no under: the line nearest NEAR
  when     the first stored odds within the last BEFORE before kickoff, once per market. Later odds never add or change a bet
  bets     every market it looks at is kept, with the tests it was a bet in. bet is empty when it was none
  tests    each is judged by itself, on its first bets in the order the matches begin (verdict). Bets that were written down after kickoff follow the same rule on
           odds stored before it, so they count in the test. Alla modeller leaves them out, as for every model
tipster_counts.json holds what the two last seasons say about each team and this season's matches up to the day it was made, since our own database lacks many of
them. Made by scripts/research/lhd_app.py in the research branch. Matches after that come from our own results. A new season needs a new file, so it ends at UNTIL.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import cache
import json
from math import sqrt
from pathlib import Path

from ullebets_v2.ev_model.count_math import implied_mean, over
from ullebets_v2.ev_model.leaderboard_rules import FEE

VERSION = "tipster_copy_v1"
FROM, UNTIL = datetime(2027, 1, 1, tzinfo=UTC), datetime(2027, 7, 1, tzinfo=UTC)
LEAGUES = ("premier-league", "championship", "la-liga", "serie-a", "bundesliga", "ligue-1")
STATS = ("totalShots", "shotsOnGoal")
SCOPES = ("home", "away", "all")
SEASONS, OTHER, PULL = (.20, .34, 1.), .30, 1.09
SPREAD = {"totalShots": {"one": 1.36, "all": 1.06}, "shotsOnGoal": {"one": 1.001, "all": 1.001}}
BEFORE, SEEN = timedelta(hours=24), timedelta(hours=6)
LEAST, LEVEL = 3, 20  # matches: this season for a team, and for a league's level
NEAR, UNIBET_ODDS = 1.85, (1.6, 2.5)
SURE = 2.25  # errors above zero


@dataclass(frozen=True)
class Test:
    book: str
    stat: str
    value: float  # odds times chance
    needed: int


TESTS = {"A": Test("bet365", "totalShots", 1.1666, 100), "B": Test("bet365", "totalShots", 1.09, 200),
         "C": Test("bet365", "shotsOnGoal", 1.1666, 100), "D": Test("unibet", "shotsOnGoal", 1.1666, 100)}
MARKETS = tuple(dict.fromkeys((t.book, t.stat, scope) for t in TESTS.values() for scope in SCOPES))


@cache
def frozen() -> dict:
    return json.loads(Path(__file__).with_name("tipster_counts.json").read_text(encoding="utf-8"))


def pair(match: dict) -> tuple[str, str, str]:
    """Two teams meet once a season at each ground, so this is one match."""
    return match["league"], match["home"], match["away"]


@cache
def known() -> frozenset:
    return frozenset(pair(m) for m in _season())


def _season() -> list[dict]:
    return [dict(start=start, league=league, home=home, away=away, counts=dict(totalShots=shots, shotsOnGoal=target)) for start, league, home, away, shots, target in frozen()["season"]]


class Counts:
    """matches: this season's matches that are not in the file. league, home, away, start in seconds, and counts: stat -> what home and away got."""

    def __init__(self, matches: list[dict] = ()):
        self.leagues, self.teams, self.levels = defaultdict(list), defaultdict(list), {}
        new = {pair(m): m for m in matches if pair(m) not in known()}
        for m in sorted([*_season(), *new.values()], key=lambda m: m["start"]):
            self.leagues[m["league"]].append(m)
            self.teams[m["home"]].append((m, 0))
            self.teams[m["away"]].append((m, 1))

    def level(self, league: str, side: int, stat: str, cut: float) -> float | None:
        """What a home (0) or away (1) team gets on average this season."""
        key = league, side, stat, cut
        if key not in self.levels:
            got = [m["counts"][stat][side] for m in self.leagues[league] if m["start"] < cut and stat in m["counts"]]
            self.levels[key] = sum(got) / len(got) if len(got) >= LEVEL else None
        return self.levels[key]

    def ratio(self, team: str, stat: str, lets: bool, league: str, cut: float) -> tuple[float, int]:
        """How much more or less than the level the team makes, or lets through, and its matches this season."""
        total = weight = PULL
        for played, sums in frozen()["before"].get(team, {}).items():  # both sums hold the weight of the season already
            w, (got, of) = 1. if played == league else OTHER, sums[stat][2 * lets:2 * lets + 2]
            total, weight = total + w * got, weight + w * of
        n = 0
        for m, side in self.teams[team]:
            shooter = 1 - side if lets else side
            level = self.level(m["league"], shooter, stat, cut) if m["start"] < cut and stat in m["counts"] else None
            if level is not None:
                w = SEASONS[2] * (1. if m["league"] == league else OTHER)
                total, weight, n = total + w * m["counts"][stat][shooter] / level, weight + w, n + 1
        return total / weight, n

    def expected(self, league: str, home: str, away: str, stat: str, scope: str, when: datetime) -> float | None:
        """None when a team or the league has too few matches this season."""
        cut, total = (when - SEEN).timestamp(), 0.
        for side in (0, 1) if scope == "all" else (SCOPES.index(scope),):
            level = self.level(league, side, stat, cut)
            (makes, n), (lets, m) = self.ratio((home, away)[side], stat, False, league, cut), self.ratio((home, away)[1 - side], stat, True, league, cut)
            if level is None or min(n, m) < LEAST:
                return None
            total += level * makes * lets
        return total


def look(book: str, stat: str, scope: str, lines: list[tuple], expected: float | None) -> dict | None:
    """lines: (line, over, under) of one market at one time. The bet it would make there, worth it or not. None when it does not look at all."""
    if not lines or expected is None:
        return None
    spread = SPREAD[stat]["all" if scope == "all" else "one"]
    if book == "bet365":
        line, high, low = min(lines, key=lambda x: (abs(x[1] - x[2]), x[0]))
        chance = over(line, expected, spread)
        value, side, odds, p = max((high * chance, "over", high, chance), (low * (1 - chance), "under", low, 1 - chance))
        market = 1 / high / (1 / high + 1 / low)
    else:
        line, high, low = min(lines, key=lambda x: (abs(x[1] - NEAR), x[0]))
        if not UNIBET_ODDS[0] <= high <= UNIBET_ODDS[1]:
            return None
        chance = over(line, expected, spread)
        value, side, odds, p, market = high * chance, "over", high, chance, 1 / high - FEE[book, stat]
    return dict(scope=scope, side=side, line=line, book=book, odds=odds, probability=p, ev=value - 1, expected=expected, market_expected=implied_mean(line, market, spread), over=high, under=low)


def tests_of(stat: str, found: dict) -> list[str]:
    return [name for name, t in TESTS.items() if (t.book, t.stat) == (found["book"], stat) and found["ev"] + 1 >= t.value]


def _return(rows: list[dict]) -> tuple[float, float]:
    """The profit per bet and its error. The match is the unit, since bets on one match win together."""
    average, matches = sum(r["profit"] for r in rows) / len(rows), defaultdict(float)
    for r in rows:
        matches[r["match"]] += r["profit"] - average
    return average, sqrt(sum(x * x for x in matches.values())) / len(rows)


def verdict(rows: list[dict], needed: int) -> dict:
    """rows: the graded bets of one test with match, start, id and profit. Read at needed, and once more at twice that if it was open. Nothing is said in between."""
    done, out = sorted(rows, key=lambda r: (r["start"], r["id"])), dict(status="early", bets=None, roi=None, error=None, next=needed)
    for bets, after in ((needed, 2 * needed), (2 * needed, None)):
        if len(done) < bets:
            break
        roi, error = _return(done[:bets])
        status = "yes" if roi >= SURE * error else "no" if roi < 0 else "open"
        out = dict(status=status, bets=bets, roi=roi, error=error, next=after if status == "open" else None)
        if status != "open":
            break
    return out
