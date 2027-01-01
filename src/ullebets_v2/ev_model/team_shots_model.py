"""Paper bets on shots at bet365, where our own number for the two teams is weighed together with bet365's own. Standard library only.

Written on 31 December 2026 before the first decision. The rule is the one locked the same day by research test 410 and is not changed for what the bets give.
  why      410: one hour before kickoff our model of the teams had the weight 1.09 +- .21 beside bet365's own number in 231 matches in November and December, and from 24
           hours to one hour before kickoff bet365 moved 33 percent +- 4 of the way to us. A model borrowed from another match had .02 and -3. 440 bets gave +22.5 percent
           +- 7.9 where +6.2 was promised, so most of that looks like luck: unders gave nothing. All of it on old matches. No profit is shown on new ones
  bet365   Pinnacle sells no shots, so bet365's own lines say what the market expects: the mean of every line that ends in .5, those near even chances counted most.
           The whole match is left out when it is more than APART from what the two teams make together. Then something in the ladder is wrong
  ours     team_form.py for shots, with Pinnacle's goal odds at that moment. The match gets the sum of its teams. If one of them plays another match before this one
           our number would be of another day, and there is no bet
  both     halfway between the two, in logs
  market   the match, the home team and the away team, whole match, six leagues, from the answers odds/fresh_goals.py reads anyway and without a call more
  bets     odds 1.5 to 4 and worth at least 2 percent more than they cost, one unit. One bet on each part: the first time there is one, the one worth most there
  last     near kickoff bet365 is read with all its lines when odds/bet365_builder.py has calls for the match, since 31 December before the first decision. Else with one line for
           each part, often another than ours. Then its chance on our line is worked out from the one it has, see closing
  judged   by 410's own demands on new matches, not by the bets here: after 100 matches our model has at least half of the weight at 2.5 standard errors (no under .25), and
           bet365 moves at least 5 percent of the way to us at 2.5 standard errors. The stored answers hold every line that takes. Money decides nothing under 1,000 bets.
           Here: Topplistan at 100 and 300, and the profit is shown
"""
from __future__ import annotations

from ullebets_v2.ev_model import goals_model as gm
from ullebets_v2.ev_model.count_math import implied_mean, over
from ullebets_v2.ev_model.team_corners_model import EARLIEST, FIRST, LAST, LATEST, NEEDED, busy  # noqa: F401  the same matches and window

VERSION, STAT = "shots_blend_v1", "totalShots"
PARTS = ("all", "home", "away")
SHARP = ()  # what is read at Pinnacle besides the goals
LEAGUES = ("premier-league", "championship", "la-liga", "serie-a", "bundesliga", "ligue-1")

# From docs/research/resultat/410-last.json
OWN = .5
SPREAD = {"all": 1.2389644334199228, "home": 1.5058888238933466, "away": 1.5058888238933466}
SAID = (.03, .97)  # lines with chances outside say nothing
APART = .12


def _bet365(name: str, price: dict, names: tuple[str, str]) -> tuple[str, float, str] | None:
    header = price.get("header")
    if name == names[0] and header in gm.TEAM:
        side, line = str(price["handicap"]).split(" ", 1)
        found = gm.TEAM[header], gm.number(line), side.lower()
    elif name == names[1] and header in ("Over", "Under"):
        found = "all", gm.number(price["name"]), header.lower()
    else:
        return None
    return found if found[1] % 1 == .5 else None


def bet365_prices(payload: dict, names: tuple[str, str] = ("team_shots", "match_shots")) -> list[dict]:
    """bet365's shots in the answers that are read near kickoff. names: of the teams' market and the match's."""
    return gm.prices_in(payload, lambda name, price: _bet365(name, price, names))


def pinnacle_prices(event: dict) -> dict:
    return {}


def _fair(two: dict) -> float:
    """The chance of over without the margin."""
    return .5 + (1 / two["over"] - 1 / two["under"]) / 2


def means(lines: dict, spread: dict = SPREAD) -> dict:
    """scope -> how many shots bet365's lines say. lines: (scope, line) -> over and under. spread: of the count, team_target_model.py has its own."""
    size, total = {}, {}
    for (scope, line), two in lines.items():
        if scope not in PARTS or line % 1 != .5 or not two.get("over") or not two.get("under"):
            continue
        chance = _fair(two)
        if SAID[0] <= chance <= SAID[1]:
            weight = chance * (1 - chance)
            size[scope], total[scope] = size.get(scope, 0.) + weight, total.get(scope, 0.) + weight * implied_mean(line, chance, spread[scope])
    return {scope: total[scope] / size[scope] for scope in size}


def expected(lines: dict, ours: tuple[float, float] | None, spread: dict = SPREAD) -> dict | None:
    """scope -> the mean number of shots by bet365's own lines, by our own model and by both. ours: from team_form, or nothing when it may not be used."""
    if ours is None:
        return None
    m, mine = means(lines, spread), dict(home=ours[0], away=ours[1], all=sum(ours))
    if "all" in m and not ("home" in m and "away" in m and abs(m["all"] / (m["home"] + m["away"]) - 1) <= APART):
        del m["all"]
    return {scope: dict(bet365=mean, ours=mine[scope], both=mean ** (1 - OWN) * mine[scope] ** OWN) for scope, mean in m.items()} or None


def compared(ours: dict, sharp: dict, said: dict, ours_at, sharp_at, spread: dict = SPREAD) -> list[dict]:
    """Every side of every line at bet365, as a bet. ours: (scope, line) -> side -> dict(odds, changed). said: from expected. sharp is empty, since Pinnacle sells no shots."""
    out = []
    for (scope, line), two in sorted(ours.items()):
        if scope not in said or line % 1 != .5 or len(two) != 2:
            continue
        above, theirs = over(line, said[scope]["both"], spread[scope]), _fair({side: p["odds"] for side, p in two.items()})
        for side, c, market in (("over", above, theirs), ("under", 1 - above, 1 - theirs)):
            if c > 0:
                out.append(dict(scope=scope, side=side, line=line, book=gm.BOOK, against=gm.JUDGE, odds=two[side]["odds"], other_odds=None, probability=c, their_chance=market, fair_odds=1 / c, ev=c * two[side]["odds"] - 1,
                                shots=said[scope], read_at={gm.BOOK: ours_at, gm.JUDGE: sharp_at}, changed_at={gm.BOOK: two[side]["changed"], gm.JUDGE: None}))
    return out


def closing(bet: dict, prices: dict, spread: dict = SPREAD) -> dict:
    """bet365's last odds on the bet and its chance there without the margin. When the line is gone, both come from the line it has instead (closing_moved).
    prices: (scope, line) -> side -> odds."""
    odds, chance = gm.last(bet, prices)
    if chance:
        return dict(closing_odds=odds, closing_chance=chance)
    sold = {key: two for key, two in prices.items() if key[0] == bet["scope"] and len(two) == 2}
    mean = means(sold, spread).get(bet["scope"])
    if mean is None:
        return dict(closing_odds=None, closing_chance=None)
    near = min((line for _, line in sold), key=lambda line: (abs(line - bet["line"]), line))
    above, two = over(bet["line"], mean, spread[bet["scope"]]), sold[bet["scope"], near]
    chance = above if bet["side"] == "over" else 1 - above
    fee = (1 / two["over"] + 1 / two["under"] - 1) / 2
    return dict(closing_odds=None, closing_chance=chance, closing_moved=dict(line=near, chance=round(chance, 4), odds=round(1 / (chance + fee), 3)))
