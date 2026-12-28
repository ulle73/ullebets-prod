"""218. The average of three count forecasts inside the price model, beside the count model. Standard library only.

The night job stores, for every coming match, how the expected counts follow from the goal odds. That relation is exact:
all three forecasts are log-linear in the expected goals. So every capture is read with its own goal odds and its own ladder.
"""
from __future__ import annotations

from datetime import datetime
from math import exp, log

from ullebets_v2.ev_model.count_bet_rules import AVERAGE as VERSION, weights
from ullebets_v2.ev_model.count_math import implied_mean, over

MODEL_AGE = 3 * 86400
LATE = 12            # hours before kickoff from which the goal odds are used as they are, see research/odds_style.py
SANE = .15           # largest believable margin on 1X2, same place
ODDS = (1.5, 4.)     # the bet rule of experiment 230, frozen before the forward test
BET_STATS = ("shotsOnGoal", "totalShots")
TRUST = .75          # how much of our gap to the price has been true in ordinary months, experiments 254 and 327
MARKETS = {"Full Time": "Match", "Total Goals": "Over/Under"}


# --- Expected goals in the odds, the same steps as scripts/research/prepare_goals.py -------------------------------------

def _poisson_above(line: float, mean: float) -> float:
    return over(line, mean, 1.)


def _edge(home: float, away: float) -> float:
    """P(home win) - P(away win), up to twelve goals each."""
    h, a = [exp(-home)], [exp(-away)]
    for k in range(1, 13):
        h.append(h[-1] * home / k)
        a.append(a[-1] * away / k)
    return sum(h[i] * a[j] * ((i > j) - (i < j)) for i in range(13) for j in range(13))


def _bisect(high_when, low, high, steps):
    for _ in range(steps):
        middle = (low + high) / 2
        low, high = (low, middle) if high_when(middle) else (middle, high)
    return (low + high) / 2


def goals_from_odds(three: dict, totals: list[tuple]) -> tuple[float, float] | None:
    """three: odds for 1, X and 2. totals: (line, over, under). Expected goals home and away, or nothing if the odds are incomplete."""
    if any(not three.get(k) or three[k] <= 1 for k in "1X2"):
        return None
    raw = {k: 1 / three[k] for k in "1X2"}
    margin = sum(raw.values())
    if not 0 <= margin - 1 <= SANE:
        return None
    size = weighted = 0.
    for line, o, u in totals:
        if line % 1 != .5 or not o or not u or o <= 1 or u <= 1:
            continue
        p = (1 / o) / (1 / o + 1 / u)
        if not .12 <= p <= .88:
            continue
        mean = _bisect(lambda m: _poisson_above(line, m) > p, .05, 12., 50)
        size, weighted = size + p * (1 - p), weighted + p * (1 - p) * mean
    if not size:
        return None
    total, edge = weighted / size, (raw["1"] - raw["2"]) / margin
    share = _bisect(lambda s: _edge(total * s, total * (1 - s)) > edge, .02, .98, 40)
    return total * share, total * (1 - share)


def goals_from_payload(offers: list[dict]) -> tuple[float, float] | None:
    """Expected goals from the raw Kambi offers of one capture."""
    three, totals = {}, {}
    for offer in offers or []:
        name = (offer.get("criterion") or {}).get("englishLabel")
        if MARKETS.get(name) != (offer.get("betOfferType") or {}).get("englishName"):
            continue
        for o in offer.get("outcomes") or []:
            if o.get("odds") is None or o.get("status") not in (None, "OPEN"):
                continue
            if name == "Full Time":
                three.setdefault({"OT_ONE": "1", "OT_CROSS": "X", "OT_TWO": "2"}.get(o.get("type")), o["odds"] / 1000)
            elif o.get("line") is not None:
                totals.setdefault(o["line"] / 1000, {}).setdefault(o.get("type"), o["odds"] / 1000)
    return goals_from_odds(three, [(line, v.get("OT_OVER"), v.get("OT_UNDER")) for line, v in totals.items()])


# --- One capture of one statistic ----------------------------------------------------------------------------------------

def expected_counts(saved: dict, goals, hours: float) -> dict:
    """Home, away and total mean. goals: expected goals of both teams in the odds of the capture, or None."""
    if goals is None:
        h, a = saved["none"]
    else:
        h, a = (exp(c + own * log(goals[0]) + other * log(goals[1])) for c, own, other in saved["late" if hours <= LATE else "early"])
    return dict(home=h, away=a, all=h + a)


def fair_mean(rows: list[dict], add: float | None, inner: float) -> float | None:
    """The count the whole ladder points at without the margin. Lines that react most to the count weigh most."""
    size = total = 0.
    for r in rows:
        o, u = r["over"], r.get("under")
        extra = (1 / o + 1 / u - 1) / 2 if u and u > 1 else add
        if extra is None:
            continue
        m = implied_mean(r["line"], min(.99, max(.01, 1 / o - extra)), inner)
        slope = (over(r["line"], m * 1.01, inner) - over(r["line"], m, inner)) / (.01 * m)
        size, total = size + slope ** 2 + 1e-12, total + (slope ** 2 + 1e-12) * m
    return total / size if size else None


def scope_means(ladders: dict, saved: dict, learned: dict, goals, hours: float, stage: str) -> dict:
    """scope -> our corrected mean, the forecast alone and Unibet's mean. ladders: scope -> rows with line, over and under."""
    price, forecast, out = learned["stages"][weights(stage)], expected_counts(saved, goals, hours), {}
    for scope, rows in ladders.items():
        kind = "total" if scope == "all" else "team"
        market = fair_mean(rows, price["add"], learned[f"{kind}_inner"])
        if market is None:
            continue
        gap = log(forecast[scope] / market)
        shift = min(1., max(-.5, price["level"][scope] + price["weight"] * gap))
        out[scope] = dict(mean=market * exp(.5 * gap) * (1 + shift), forecast=forecast[scope], market=market, spread=learned[f"{kind}_spread"])
    return out


def usable(stat: str, row: dict) -> bool:
    """Half lines with odds. Corners always have both sides, so a missing one means a closed line."""
    line, o, u = row.get("line"), row.get("over"), row.get("under")
    return line is not None and line % 1 == .5 and bool(o) and o > 1 and (stat != "cornerKicks" or bool(u and u > 1))


def read_capture(stat: str, rows: list[dict], saved: dict, learned: dict, goals, hours: float, stage: str) -> list[dict]:
    """Every line of one capture with our chance of over."""
    ladders = {}
    for r in rows:
        if usable(stat, r):
            ladders.setdefault(r["scope"], []).append(r)
    means = scope_means(ladders, saved, learned, goals, hours, stage)
    out = []
    for scope in sorted(means):
        m = means[scope]
        for r in sorted(ladders[scope], key=lambda r: r["line"]):
            out.append(dict(scope=scope, line=float(r["line"]), over=float(r["over"]), under=float(r["under"]) if r.get("under") else None,
                            market_mean=m["market"], mean=m["forecast"], blend_mean=m["mean"], blend=over(r["line"], m["mean"], m["spread"])))
    return out


def plus_lines(stat: str, quotes: list[dict]) -> list[dict]:
    """Every line rule 230 would accept: only over on shots and shots on goal, odds 1.5 to 4, worth more than it costs."""
    options = [dict(scope=q["scope"], side="over", line=q["line"], odds=q["over"], probability=q["blend"], ev=q["blend"] * q["over"] - 1,
                    expected=q["blend_mean"], market_expected=q["market_mean"]) for q in quotes if ODDS[0] <= q["over"] <= ODDS[1]]
    return [o for o in options if o["ev"] > 0] if stat in BET_STATS else []


def choose(stat: str, quotes: list[dict]) -> dict | None:
    """Rule 230: the line with the highest expected value."""
    options = plus_lines(stat, quotes)
    return min(options, key=lambda o: (-o["ev"], o["scope"], o["line"])) if options else None


def safe_ev(bet: dict, spread: float) -> float:
    """What the bet is worth if the truth lies only three quarters of the way from the bookmaker's count to ours. A label, decides nothing (327)."""
    mean = exp(TRUST * log(bet["expected"]) + (1 - TRUST) * log(bet["market_expected"]))
    chance = over(bet["line"], mean, spread)
    return (1 - chance if bet.get("side") == "under" else chance) * bet["odds"] - 1


def current(model: dict | None, now: datetime) -> bool:
    return model is not None and model["version"] == VERSION and 0 <= now.timestamp() - model["cutoff"] <= MODEL_AGE


def decide(stat: str, rows: list[dict], match: dict, learned: dict, goals, hours: float, stage: str) -> dict:
    """Quotes, bet and reason. match: the stored relations of the match."""
    quotes = read_capture(stat, rows, match[stat], learned, goals, hours, stage)
    bet = choose(stat, quotes)
    if bet:
        bet["safe_ev"] = safe_ev(bet, learned["total_spread" if bet["scope"] == "all" else "team_spread"])
    return dict(quotes=quotes, bet=bet, reason=None if quotes else "too_few_matches_or_prices",
                goals=None if goals is None else dict(home=goals[0], away=goals[1]))
