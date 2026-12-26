"""218 with the other bookmakers' odds, beside 218. Standard library only. 218 itself is not touched.

Two things differ from 218, both fixed on 26 December 2026 before any result had been seen:
  goals   the expected goals come from the sharp books when a fresh reading exists, otherwise from Unibet as in 218. Pinnacle and
          Betfair together: their average (log scale). One of them: that one. Neither: bet365. Betfair counts only when its price
          passes the rule on spread and money in other_books_format.py
  market  the count the price stands for is the average (log scale) of Unibet and the other books, not Unibet alone
Swedish Unibet sells shots without an under, so its margin is an estimate and its count sits a little off the others. The usual
difference is therefore learned from the first 40 matches and taken away. Until then the other books only give the goals.
Levels, weights, margins and the bet rule are 218's own. Bets are still made at Unibet's odds. Nothing here is proven.
"""
from __future__ import annotations

from math import exp, log

from ullebets_v2.ev_model import average_model as am
from ullebets_v2.ev_model.count_bet_rules import weights
from ullebets_v2.ev_model.count_math import over

VERSION = "average_218_other_books"
FRESH = 6 * 3600     # seconds a reading of another book may be older than ours
APART = .25          # largest believable gap between two books' counts (log), beyond it one of them is read wrong
LEARN = 40           # matches with both prices before another book may move the market count
SHARP = (("pinnacle", "betfair"), ("bet365",))  # whose goal odds are used: the average of the first group that has any


def two_sided(rows: list[dict]) -> list[dict]:
    return [r for r in rows or [] if r.get("over") and r.get("under") and r["over"] > 1 and r["under"] > 1]


def fair_over(row: dict) -> float:
    """Chance of over without the margin, half of it taken from each side."""
    return min(.99, max(.01, 1 / row["over"] - (1 / row["over"] + 1 / row["under"] - 1) / 2))


def inner(learned: dict, scope: str) -> float:
    return learned["total_inner" if scope == "all" else "team_inner"]


def counts(ladders: dict, stat: str, learned: dict) -> dict:
    """scope -> the count a book's two-sided ladder points at."""
    out = {}
    for scope in ("all", "away", "home"):
        rows = two_sided([r for r in ladders.get(stat, []) if r["scope"] == scope])
        mean = am.fair_mean(rows, None, inner(learned, scope)) if rows else None
        if mean:
            out[scope] = mean
    return out


def goals(books: dict):
    """(expected goals, books) from the sharpest books that have both markets."""
    for group in SHARP:
        found = {name: g for name in group if name in books and (g := am.goals_from_odds(books[name]["three"], books[name]["totals"]))}
        if found:
            return tuple(exp(sum(log(g[i]) for g in found.values()) / len(found)) for i in (0, 1)), "+".join(found)
    return None, None


def usual(tips: list[dict]) -> dict:
    """(stat, scope, book) -> how far that book's count usually lies from Unibet's (log), from earlier decisions. No results are used."""
    seen = {}
    for tip in tips:
        for scope, counted in (tip.get("markets") or {}).items():
            for book, mean in counted.items():
                if book != "unibet" and abs(log(mean / counted["unibet"])) <= APART:
                    seen.setdefault((tip["stat_key"], scope, book), {})[tip["match_key"]] = log(mean / counted["unibet"])
    return {key: sum(v.values()) / len(v) for key, v in seen.items() if len(v) >= LEARN}


def market(unibet: float, others: dict) -> tuple[float, dict]:
    """The average of Unibet and the others, and which were used. others: book -> count, already on Unibet's level."""
    used = {name: m for name, m in others.items() if m and abs(log(m / unibet)) <= APART}
    return exp((log(unibet) + sum(map(log, used.values()))) / (1 + len(used))), used


def decide(stat: str, rows: list[dict], match: dict, learned: dict, own_goals, hours: float, stage: str, books: dict, level: dict) -> dict:
    """The same answer as average_model.decide, plus what the other books said.

    books: fresh readings taken before the decision. level: the answer of usual().
    """
    sharp, source = goals(books)
    used_goals = sharp or own_goals
    ladders = {}
    for r in rows:
        if am.usable(stat, r):
            ladders.setdefault(r["scope"], []).append(r)
    price, forecast = learned["stages"][weights(stage)], am.expected_counts(match[stat], used_goals, hours)
    theirs = {name: counts(b["ladders"], stat, learned) for name, b in books.items() if name != "unibet"}
    quotes, seen, moved = [], {}, False
    for scope in sorted(ladders):
        unibet = am.fair_mean(ladders[scope], price["add"], inner(learned, scope))
        if unibet is None:
            continue
        said = {name: c[scope] for name, c in theirs.items() if scope in c}
        both, used = market(unibet, {name: m / exp(level[stat, scope, name]) for name, m in said.items() if (stat, scope, name) in level})
        gap = log(forecast[scope] / both)
        shift = min(1., max(-.5, price["level"][scope] + price["weight"] * gap))
        mean, spread = both * exp(.5 * gap) * (1 + shift), learned["total_spread" if scope == "all" else "team_spread"]
        seen[scope], moved = dict(unibet=unibet, **said), moved or bool(used)
        quotes += [dict(scope=scope, line=float(r["line"]), over=float(r["over"]), under=float(r["under"]) if r.get("under") else None,
                        market_mean=both, mean=forecast[scope], blend_mean=mean, blend=over(r["line"], mean, spread))
                   for r in sorted(ladders[scope], key=lambda r: r["line"])]
    bet = am.choose(stat, quotes)
    if bet:
        bet["safe_ev"] = am.safe_ev(bet, learned["total_spread" if bet["scope"] == "all" else "team_spread"])
    return dict(quotes=quotes, bet=bet, reason=None if quotes else "too_few_matches_or_prices", markets=seen,
                goals=None if used_goals is None else dict(home=used_goals[0], away=used_goals[1]), goals_from=source or ("unibet" if own_goals else None),
                market_moved=moved)


def chance(row: dict, book: dict, stat: str, learned: dict) -> tuple[float, str] | None:
    """Chance of over at another book: from the same line if it has both sides, otherwise read off its whole ladder."""
    same = [r for r in two_sided(book["ladders"].get(stat)) if (r["scope"], r["line"]) == (row["scope"], row["line"])]
    if same:
        return fair_over(same[0]), "line"
    mean = counts(book["ladders"], stat, learned).get(row["scope"])
    return (over(row["line"], mean, inner(learned, row["scope"])), "ladder") if mean else None


def compare(stat: str, rows: list[dict], books: dict, learned: dict) -> list[dict]:
    """Every Unibet price against every other book. value above 0: Unibet pays more than the other book, without its margin, says it is worth."""
    out = []
    for r in rows:
        for name, book in books.items():
            if name == "unibet" or not am.usable(stat, r):
                continue
            found = chance(r, book, stat, learned)
            if found:
                p, how = found
                out.append(dict(scope=r["scope"], line=float(r["line"]), book=name, chance=p, how=how, over=r["over"], value_over=p * r["over"] - 1,
                                under=r.get("under"), value_under=(1 - p) * r["under"] - 1 if r.get("under") else None))
    return out


def closing_value(bet: dict, stat: str, closing: dict, learned: dict) -> dict:
    """book -> how our odds stand against its last prices.

    value: our odds times the closing chance without margin, less one. Above 0 means a good price at the end, the honest measure.
    beat: our odds over the last odds on the same side and line. It hides the margin, so it is not a sign of profit.
    """
    out = {}
    for name, book in closing.items():
        found = chance(bet, book, stat, learned)
        if found is None:
            continue
        p = found[0] if bet["side"] == "over" else 1 - found[0]
        same = next((r for r in book["ladders"].get(stat, []) if (r["scope"], r["line"]) == (bet["scope"], bet["line"])), None)
        last = same.get(bet["side"]) if same else None
        out[name] = dict(value=p * bet["odds"] - 1, how=found[1], last=last, beat=bet["odds"] / last - 1 if last else None)
    return out
