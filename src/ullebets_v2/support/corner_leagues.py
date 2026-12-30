"""Leagues followed for corners only, 28 December 2026, so that the two models that compare bookmakers get graded bets sooner.

Chosen because Unibet and Pinnacle both price corners there and SofaScore counts them. Scotland and Saudi Arabia were left out: Pinnacle had no corners.
218 knows nothing about these teams, so the matches live in collections of their own. Aside shows those to the functions that place and grade bets,
under the names they already use. Models, training, alarms and the match pages read the ordinary collections and never see these leagues.

Eight more were added on 30 December 2026 for ev_model/corner_lines_model.py alone, after its rule was tried in eleven leagues it had never seen (test 391).
All of them or none, never those that did best. They have no page at Unibet here, and that is what keeps the other models from betting on them.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ullebets_v2.storage.collections import (
    CORNER_COUNTS, CORNER_MATCHES, CORNER_PRICES, CORNER_SNAPSHOTS, FIXTURES_CANONICAL, MARKET_SNAPSHOTS, MATCH_RESULTS_CANONICAL, MATCH_STATS_CANONICAL, OTHER_BOOK_PRICES,
)
from ullebets_v2.support.schemas import build_support_documents

UNIBET = "https://eu1.offering-api.kambicdn.com/offering/v2018/ubse/listView/football"


@dataclass(frozen=True)
class CornerLeague:
    name: str
    sofascore: int
    category: int  # the country at SofaScore
    pinnacle: tuple[int, int]  # matches and corners
    bet365: int | str  # or how the league's name begins there, when the number is not known: odds/corner_leagues.py finds it
    unibet: tuple[str, str] | None = None

    @property
    def url(self) -> str:
        return f"{UNIBET}/{'/'.join(self.unibet)}.json"

    @property
    def lines_only(self) -> bool:
        return self.unibet is None


CORNER_LEAGUES = {
    "league-one": CornerLeague("League One", 24, 1, (1957, 6303), 10036537, ("england", "league_one")),
    "league-two": CornerLeague("League Two", 25, 1, (1958, 42016), 10041336, ("england", "league_two")),
    "primeira-liga": CornerLeague("Primeira Liga", 238, 44, (2386, 6600), 10042035, ("portugal", "primeira_liga")),
    "laliga-2": CornerLeague("LaLiga 2", 54, 32, (2432, 5898), 10036538),
    "italian-serie-b": CornerLeague("Serie B, Italien", 53, 31, (2438, 5896), 10041109),
    "2-bundesliga": CornerLeague("2. Bundesliga", 44, 30, (1843, 5886), 10041052),
    "ligue-2": CornerLeague("Ligue 2", 182, 7, (2037, 6495), 10041083),
    "belgian-pro-league": CornerLeague("Pro League, Belgien", 38, 33, (1817, 6486), 10041096),
    "super-lig": CornerLeague("Süper Lig", 52, 46, (2592, 6811), "Turkey Super"),
    "greek-super-league": CornerLeague("Super League, Grekland", 185, 67, (2081, 6756), 10041396),
    "scottish-premiership": CornerLeague("Scottish Premiership", 36, 22, (2421, 6519), 10041335),
}
LINES_ONLY = frozenset(key for key, x in CORNER_LEAGUES.items() if x.lines_only)


def support_documents() -> dict[str, Any]:
    """What the reading of Unibet needs to know about the leagues it is asked for."""
    asked = {key: x for key, x in CORNER_LEAGUES.items() if not x.lines_only}
    return build_support_documents(
        leagues={x.name: dict(leagueId=x.sofascore, categoryId=x.category, country=x.unibet[0], slug=key, teams=[]) for key, x in asked.items()},
        league_urls={x.name: dict(countrySlug=x.unibet[0], leagueSlug=x.unibet[1], baseUrl=x.url) for x in asked.values()}, ranking_rows=[])


class Aside:
    """The database with these leagues in the place of the ordinary ones. Everything else, such as the bets, is the same."""
    NAMES = {FIXTURES_CANONICAL: CORNER_MATCHES, OTHER_BOOK_PRICES: CORNER_PRICES, MARKET_SNAPSHOTS: CORNER_SNAPSHOTS, MATCH_RESULTS_CANONICAL: CORNER_MATCHES,
             MATCH_STATS_CANONICAL: CORNER_COUNTS}

    def __init__(self, database: Any) -> None:
        self.database = database

    def __getitem__(self, name: str) -> Any:
        return self.database[self.NAMES.get(name, name)]
