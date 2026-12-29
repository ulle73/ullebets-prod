"""Paper bets on shots on target at Unibet in two leagues 218 does not know: Scottish Premiership and Primeira Liga. Standard library only.

Written on 29 December 2026, before a bet of it had been worked out. No old prices exist for these leagues, so nothing is known about profit.
Why these two: how the teams play said most beyond the goal odds there, of the leagues not followed (test 382). The order between leagues holds
badly over time, so they are worth trying and no more than that.

  forecast  the shots on target of each team = the league's level * what the goal odds say * how the two teams play.
            How they play is twelve ratios: the team's own attack and the opponent's defence, in shots, shots on target and corners, remembered over 10
            and 40 matches. Their weights were learned on 18 leagues up to the summer of 2026 and stand still in style_model.json, together with where
            every team stood that summer. From there the season is counted on from the results at football-data.co.uk, only days before the match
  price     what Unibet's ladder says without the fee. Unibet sells no under here, so the fee cannot be seen: FEE is what 218 has learned in its leagues.
            If the fee is another in these leagues the bets are wrong by as much. It is the weakest point of the model
  mean      halfway between our forecast and Unibet's, in logarithm. Test 378: such a forecast was worse than 218 with the same odds, so it is not trusted alone
  bet       rule 230: only over, odds 1.5 to 4, the highest expected value above zero. One bet a match at most, home, away or whole match
  when      once a match, at the first reading of Unibet from 36 hours to 10 minutes before kickoff that has lines for the match and both teams.
            From 150 minutes before, whatever lines there are. The decision is stored also when it is no bet, and never changed
  nothing   is decided, and it is tried again next time, while either team has fewer than GAMES matches this season in the file, the league's last match in it is
            more than OLD days ago, a team's name is not known, or the goal odds are missing
  left out  home, away or whole match when we and Unibet are more than FAR apart on it: then something is probably wrong with the data
  counted   only matches from the first run on. Grading with SofaScore's counts, last odds from Unibet 5 to 150 minutes before kickoff
  judged    on Topplistan as the others, at 100 and at 300 graded bets: leaderboard_rules.py. Not before, and nothing here is changed on the way.
            Dropped there: the model stops. Promising there: it goes on and is not proven. After the summer of 2027 it needs a new start, so it stops then
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from functools import cache
import json
from math import exp, log
from pathlib import Path

from ullebets_v2.ev_model.average_model import choose, fair_mean
from ullebets_v2.ev_model.count_math import over

VERSION = "style_leagues_v1"
STAT = "shotsOnGoal"
STATS = ("totalShots", "shotsOnGoal", "cornerKicks")  # the order of the weights
MEMORY = (10, 40)
SEASON = 2026
PRIOR = 5.                                            # average matches every team starts with
SUMMER = {"totalShots": .6, "shotsOnGoal": 1., "cornerKicks": 1.}
LEVEL = {"totalShots": 240, "shotsOnGoal": 480, "cornerKicks": 480}  # matches in the league after which a result counts half
FEE = .07
SHARE = .5
FAR = 1.5
GAMES, OLD = 5, timedelta(days=21)
AHEAD = timedelta(hours=36), timedelta(minutes=10)
CLOSE = timedelta(minutes=150)
SCOPES = ("home", "away", "all")


@cache
def frozen() -> dict:
    return json.loads(Path(__file__).with_name("style_model.json").read_text(encoding="utf-8"))


def base(stat: str, goals: tuple[float, float], shape: dict) -> tuple[float, float]:
    """What the expected goals of both teams say about the count, for a league at level one."""
    x, (a, b) = shape[stat], (log(g) for g in goals)
    return exp(x[0] * a + x[1] * b + x[2] + x[3] * a * a), exp(x[0] * b + x[1] * a + x[3] * b * b)


def blank() -> dict:
    """What is remembered of a league: for every statistic and memory its level, and what each team got and was expected to get."""
    return dict(season=None, stats={f"{stat}|{m}": dict(level=None, attack={}, defence={}) for stat in STATS for m in MEMORY})


def _ratio(store: dict, team: str, prior: float) -> float:
    got, expected = store.get(team, (0., 0.))
    return (got + prior) / (expected + prior)


def look(state: dict, home: str, away: str, goals: tuple[float, float], learned: dict) -> dict:
    """Before the match, for every statistic and memory: base, level, and the ratios of both teams."""
    out = {}
    for stat in STATS:
        b, prior = base(stat, goals, learned["shape"]), PRIOR * learned["mean"][stat]
        for m in MEMORY:
            mine = state["stats"][f"{stat}|{m}"]
            level = mine["level"] or [learned["mean"][stat] * 20, sum(b) / 2 * 20]
            out[stat, m] = dict(base=b, level=level[0] / level[1], attack=[_ratio(mine["attack"], t, prior) for t in (home, away)],
                                defence=[_ratio(mine["defence"], t, prior) for t in (home, away)])
    return out


def play(state: dict, matches: list[dict], learned: dict) -> dict:
    """The matches of one day, all read before any of them is counted. matches: season, home, away, goals and counts {stat: (home, away)}."""
    seen = [(m, look(_summer(state, m["season"]), m["home"], m["away"], m["goals"], learned)) for m in matches]
    for m, before in seen:
        for (stat, memory), x in before.items():
            mine, y, team = state["stats"][f"{stat}|{memory}"], m["counts"][stat], .5 ** (1 / memory)
            plain, keep = [v * x["level"] for v in x["base"]], .5 ** (1 / LEVEL[stat])
            (ah, aa), (dh, da) = x["attack"], x["defence"]
            effect = (plain[0] * ah * da + plain[1] * aa * dh) / sum(plain)
            level = mine["level"] or [learned["mean"][stat] * 20, sum(x["base"]) / 2 * 20]
            mine["level"] = [level[0] * keep + sum(y), level[1] * keep + sum(x["base"]) * effect]
            for name, store, got, expected in ((m["home"], "attack", y[0], plain[0] * da), (m["away"], "attack", y[1], plain[1] * dh),
                                               (m["away"], "defence", y[0], plain[0] * ah), (m["home"], "defence", y[1], plain[1] * aa)):
                old = mine[store].get(name, (0., 0.))
                mine[store][name] = [old[0] * team + got, old[1] * team + expected]
    return state


def _summer(state: dict, season: int) -> dict:
    if state["season"] not in (None, season):
        for name, mine in state["stats"].items():
            if mine["level"]:
                mine["level"] = [v * SUMMER[name.split("|")[0]] for v in mine["level"]]
    state["season"] = season
    return state


def signals(before: dict) -> list[list[float]]:
    """For the home and the away team, in the order of the weights: own attack and the opponent's defence, in logarithm."""
    return [[log(v) for stat in STATS for m in MEMORY for v in (before[stat, m]["attack"][i], before[stat, m]["defence"][1 - i])] for i in (0, 1)]


def follow(league: str, matches: list[dict], until: date, learned: dict | None = None) -> dict:
    """The league as it stood when `until` began. matches: this season's, with day."""
    learned = learned or frozen()
    state, days = json.loads(json.dumps(learned["start"][league])), {}
    for m in matches:
        if m["day"] < until:
            days.setdefault(m["day"], []).append(m)
    for day in sorted(days):
        play(state, sorted(days[day], key=lambda m: m["home"]), learned)
    return state


def forecast(state: dict, home: str, away: str, goals: tuple[float, float], learned: dict | None = None) -> dict:
    """Expected shots on target of both teams, and of the odds and the level alone."""
    learned = learned or frozen()
    before = look(state, home, away, goals, learned)
    plain = [v * before[STAT, MEMORY[-1]]["level"] for v in before[STAT, MEMORY[-1]]["base"]]
    h, a = (p * exp(sum(w * x for w, x in zip(learned["weights"], row))) for p, row in zip(plain, signals(before)))
    return dict(home=h, away=a, all=h + a, plain=plain)


def missing(home: str | None, away: str | None, matches: list[dict], kickoff: datetime) -> str | None:
    """Why the match cannot be judged, or nothing."""
    if home is None or away is None:
        return "unknown_team"
    earlier = [m for m in matches if m["day"] < kickoff.date()]
    if not earlier or kickoff.date() - max(m["day"] for m in earlier) > OLD or any(m["season"] != SEASON for m in earlier):
        return "old_results"
    return "too_few_matches" if any(sum(t in (m["home"], m["away"]) for m in earlier) < GAMES for t in (home, away)) else None


def ready(scopes: set[str], left: timedelta) -> bool:
    """Whether a reading of Unibet is the one to decide on."""
    return AHEAD[1] <= left <= AHEAD[0] and (set(SCOPES) <= scopes or bool(scopes) and left <= CLOSE)


def decide(rows: list[dict], expected: dict, learned: dict | None = None) -> dict:
    """rows: scope, line, over. expected: from forecast."""
    learned, ladders, quotes = learned or frozen(), {}, []
    for r in rows:
        if r["line"] % 1 == .5 and r["over"] and r["over"] > 1:
            ladders.setdefault(r["scope"], []).append(r)
    for scope in SCOPES:
        ladder, spread = sorted(ladders.get(scope, []), key=lambda r: r["line"]), learned["spread"]["total" if scope == "all" else "team"]
        market = fair_mean([dict(line=r["line"], over=r["over"]) for r in ladder], FEE, spread)
        if market is None:
            continue
        mean, far = exp(SHARE * log(expected[scope]) + (1 - SHARE) * log(market)), abs(log(expected[scope] / market)) > log(FAR)
        quotes += [dict(scope=scope, line=float(r["line"]), over=float(r["over"]), under=None, market_mean=market, mean=expected[scope], blend_mean=mean,
                        blend=over(r["line"], mean, spread), far=far) for r in ladder]
    bet = choose(STAT, [q for q in quotes if not q["far"]])
    return dict(quotes=quotes, bet=dict(bet, book="unibet") if bet else None, reason=None if quotes else "no_lines")
