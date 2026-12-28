"""218 told about the wind, the rain and a new coach. Paper bets only. Standard library only. 218 itself is not touched.

Written on 28 December 2026 before the first decision. The numbers come from tests 373 and 374 on old matches and are locked. Neither test passed,
both left a trace, so nothing here is proven.
  when     on the odds of a decision already stored: best_price_v1 for shots and shots on goal, bet365's own ladder for corners. Once per match and statistic
  weather  the forecast for the hour of kickoff and the two after it, at the stadium. Wind and rain against what is normal in the nearest city we have
           measured (NEAR), otherwise against the average of all. Rain counts up to 5 mm. No bookmaker's price was seen to move with it, so it moves
           the count after our forecast and the price have been weighed together, the same for both teams. Heat and cold are not used
  coach    shots only, matches 2 to 20 under a new coach, for a team with 10 matches before that. What the team has shot and allowed against 218 since
           the change, held back as if a change is usually 5 percent. It moves 218's forecast before it is weighed with the price, since the
           bookmakers may know it already
  bets     as in best_price_model.py: at most one per match and statistic, the one worth most, odds 1.5 to 4, worth more than it costs.
           Corners are counted without a bet, as in 218
  judged   counts first: log loss of home and away counts against 218 on the same matches, one value per match.
             weather  all matches with a decision, each statistic by itself, read at 300, 600 and 1,000 matches
             coach    shots in matches where a coach moved the count, at 300 such matches
           Passed at z under -2. Profit is shown from the start and judged at 300 bets. Bets on odds older than FRESH are marked placed_late and
           never counted in the profit
"""
from __future__ import annotations

from datetime import datetime, timedelta
from math import asin, cos, lgamma, log, radians, sin, sqrt
import unicodedata

from ullebets_v2.ev_model import average_model as am, best_price_model as bp, bet365_model
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.odds.book_comparison import BOOKS, SIDES

VERSION = "conditions_v1"
STATS = ("totalShots", "shotsOnGoal", "cornerKicks")
EFFECT = dict(totalShots=(-.013, .025), shotsOnGoal=(-.015, .014), cornerKicks=(-.016, .032))  # per 10 km/h of wind, per 2 mm of rain
RAIN_CAP = 5.
NEAR = 60.                # km to a city whose normal weather is used
COACH_STAT = "totalShots"
COACH_SD, COACH_MATCHES, COACH_BEFORE = .05, 20, 10
LIMITS = (.5, 2.)
FRESH = timedelta(minutes=30)
NEEDED = 300


# --- Weather -------------------------------------------------------------------------------------------------------------

def distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Kilometres between two places given as latitude and longitude."""
    (p, q), (r, s) = (map(radians, x) for x in (a, b))
    return 12742 * asin(sqrt(sin((r - p) / 2) ** 2 + cos(p) * cos(r) * sin((s - q) / 2) ** 2))


def normal_at(place: tuple[float, float], normals: dict) -> dict:
    """The usual wind and rain there. normals: average, and cities with lat, lon, wind and rain."""
    nearest = min(normals["cities"], key=lambda c: distance(place, (c["lat"], c["lon"])))
    found = nearest if distance(place, (nearest["lat"], nearest["lon"])) <= NEAR else normals["average"]
    return dict(wind=found["wind"], rain=found["rain"])


def weather_factor(stat: str, weather: dict, normal: dict) -> float:
    """1.03 is three percent more than on a normal day there. normal's rain is the average of rain that has been capped the same way."""
    wind, rain = EFFECT[stat]
    return 1 + wind * (weather["wind"] - normal["wind"]) / 10 + rain * (min(RAIN_CAP, weather["rain"]) - normal["rain"]) / 2


# --- A new coach ---------------------------------------------------------------------------------------------------------

def _plain(name: str) -> list[str]:
    return "".join(c for c in unicodedata.normalize("NFKD", name.replace("ø", "o").replace("Ø", "O")) if not unicodedata.combining(c)).lower().replace("-", " ").split()


def same_person(a: str, b: str) -> bool:
    """Two sources spell names differently. The last name decides."""
    a, b = _plain(a), _plain(b)
    return bool(a and b) and (a[-1] == b[-1] or set(a) <= set(b) or set(b) <= set(a))


def coach_since(coach: dict | None, seen: list[dict], known: dict | None) -> float | None:
    """When the coach took over, or None when we do not know of a change.

    seen: the team's earlier matches read by us, with at (kickoff) and coach (id). known: the last change in the list from test 374."""
    if not coach:
        return None
    others = [s["at"] for s in seen if s["coach"] != coach["id"]]
    if others:
        return max(others) + 1
    return known["since"] if known and same_person(known["coach"], coach["name"]) else None


def coach_shift(rows: list, since: float | None, before: float, spread: float) -> dict | None:
    """How far the team has been from 218 under its new coach, for and against. rows: kickoff, shots, forecast, shots against, forecast against."""
    if since is None:
        return None
    rows = [r for r in rows if r[0] < before]
    spell = [r for r in rows if r[0] >= since]
    if not 1 <= len(spell) < COACH_MATCHES or len(rows) - len(spell) < COACH_BEFORE:
        return None
    shift = lambda y, mean: sum((r[y] - r[mean]) / spread for r in spell) / (sum(r[mean] for r in spell) / spread + 1 / COACH_SD ** 2)  # noqa: E731
    return dict(matches=len(spell), own=shift(1, 2), against=shift(3, 4))


def coach_factors(home: dict | None, away: dict | None) -> dict:
    """A team's coach moves its own shots and those of the other team."""
    add = dict(home=(home["own"] if home else 0) + (away["against"] if away else 0), away=(away["own"] if away else 0) + (home["against"] if home else 0))
    return {side: min(LIMITS[1], max(LIMITS[0], 1 + x)) for side, x in add.items()}


# --- The decision --------------------------------------------------------------------------------------------------------

def moved(saved: dict, factor: dict) -> dict:
    """The stored relation between goal odds and counts, with each team's count multiplied."""
    sides = [factor["home"], factor["away"]]
    return dict(none=[x * f for x, f in zip(saved["none"], sides)], **{kind: [[c + log(f), own, other] for (c, own, other), f in zip(saved[kind], sides)] for kind in ("early", "late")})


def _ladder(quotes: list[dict], book: str) -> list[dict]:
    rows = [dict(scope=q["scope"], line=q["line"], **{side: q[side][book] for side in SIDES}) for q in quotes]
    return [r for r in rows if r["over"]]


def decide(stat: str, tip: dict, saved: dict, learned: dict, weather: float, coach: dict) -> dict:
    """Quotes and bet on the odds of a stored decision. tip: from best_price_v1, or for corners from bet365_model. weather: one factor. coach: one per team."""
    goals, hours = (tip["goals"]["home"], tip["goals"]["away"]), (tip["match_start_time"] - tip["observed_at"]).total_seconds() / 3600
    plain = am.expected_counts(saved[stat], goals, hours)
    forecast = {side: dict(plain=plain[side], ours=plain[side] * coach[side] * weather) for side in ("home", "away")}
    own = {**saved, stat: moved(saved[stat], coach)} if any(f != 1 for f in coach.values()) else None
    if stat in am.BET_STATS:
        quotes = bp.decide(stat, {b: _ladder(tip["quotes"], b) for b in BOOKS}, own, learned, goals, hours, tip["stage"])["quotes"] if own else tip["quotes"]
        quotes = [dict(q, blend_mean=q["blend_mean"] * weather, chance=over(q["line"], q["blend_mean"] * weather, bet365_model.spread_of(learned, q["scope"]))) for q in quotes]
        found = bp.options(quotes)
    else:
        quotes, found = [dict(q, blend_mean=q["blend_mean"] * weather, blend=over(q["line"], q["blend_mean"] * weather, bet365_model.spread_of(learned, q["scope"]))) for q in tip["quotes"]], []
    bet = found[0] if found else None
    if bet:
        bet["safe_ev"] = am.safe_ev(bet, bet365_model.spread_of(learned, bet["scope"]))
    return dict(quotes=quotes, bet=bet, forecast=forecast, spread=learned["team_spread"])


def same_bet(a: dict | None, b: dict | None) -> bool:
    return bool(a and b) and all(a[k] == b[k] for k in ("scope", "side", "line", "book"))


# --- The verdict ---------------------------------------------------------------------------------------------------------

def miss(count: int, mean: float, spread: float) -> float:
    """Log loss of one count, with the same distribution as count_math.over."""
    if spread <= 1 + 1e-6:
        return mean - count * log(mean) + lgamma(count + 1)
    size = mean / (spread - 1)
    return -(lgamma(count + size) - lgamma(size) - lgamma(count + 1) - size * log(spread) + count * log(1 - 1 / spread))


def nearer(tip: dict, counts: dict) -> float:
    """Log loss of ours less that of 218, over both teams. Under zero is better."""
    return sum(miss(counts[side], f["ours"], tip["spread"]) - miss(counts[side], f["plain"], tip["spread"]) for side, f in tip["forecast"].items()) / 2


def verdict(gaps: list[float]) -> dict:
    n = len(gaps)
    average = sum(gaps) / n if n else None
    error = sqrt(sum((g - average) ** 2 for g in gaps) / (n - 1) / n) if n > 1 else None
    return dict(matches=n, better=sum(g < 0 for g in gaps), gap=average, z=average / error if error else None)


def is_late(observed: datetime, now: datetime) -> bool:
    return now - observed > FRESH
