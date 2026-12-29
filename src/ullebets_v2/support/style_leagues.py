"""Scottish Premiership and Primeira Liga, followed for shots on target at Unibet by the model in ev_model/style_model.py. Added on 29 December 2026.

218 knows nothing about these teams, so the matches live in collections of their own, as the leagues followed for corners do. Primeira Liga is among those too:
the two never read each other's matches, so that neither model changes the other. Aside shows ours to the functions that grade bets.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any
import re
import unicodedata

from ullebets_v2.storage.collections import (
    FIXTURES_CANONICAL, MARKET_SNAPSHOTS, MATCH_RESULTS_CANONICAL, MATCH_STATS_CANONICAL, STYLE_COUNTS, STYLE_MATCHES, STYLE_SNAPSHOTS,
)
from ullebets_v2.support import corner_leagues
from ullebets_v2.support.schemas import build_support_documents


@dataclass(frozen=True)
class StyleLeague:
    name: str
    sofascore: int
    category: int  # the country at SofaScore
    file: str  # at football-data.co.uk
    unibet: tuple[str, str]
    teams: dict[str, tuple[str, ...]]  # the name in the file -> what SofaScore and Unibet say

    @property
    def url(self) -> str:
        return f"{corner_leagues.UNIBET}/{'/'.join(self.unibet)}.json"

    def team(self, name: str) -> str | None:
        """The team's name in the file, or nothing if the name is not known. Never a guess."""
        return next((team for team, names in self.teams.items() if plain(name) in {plain(n) for n in (team, *names)}), None)


def plain(name: str) -> str:
    """Without accents, dots and the club's initials."""
    text = "".join(c for c in unicodedata.normalize("NFKD", name.lower()) if not unicodedata.combining(c))
    words = re.sub(r"[^a-z0-9 ]", "", text.replace("-", " ")).split()
    return " ".join([w for w in words if w not in ("fc", "cf", "cd", "cs")] or words)


STYLE_LEAGUES = {
    "scottish-premiership": StyleLeague("Scottish Premiership", 36, 22, "SC0", ("scotland", "scottish_premiership"), {
        "Aberdeen": (), "Celtic": (), "Dundee": ("Dundee FC",), "Dundee United": (), "Falkirk": (), "Hearts": ("Heart of Midlothian",), "Hibernian": (), "Kilmarnock": (),
        "Motherwell": (), "Rangers": ("Rangers FC",), "St Johnstone": ("St. Johnstone",), "St Mirren": ("St. Mirren",)}),
    "primeira-liga": StyleLeague("Primeira Liga", 238, 44, "P1", ("portugal", "primeira_liga"), {
        "Academico Viseu": ("Académico Viseu", "Académico de Viseu"), "Alverca": ("FC Alverca",), "Arouca": ("FC Arouca",), "Benfica": ("SL Benfica",), "Casa Pia": ("Casa Pia AC",),
        "Estoril": ("Estoril Praia",), "Estrela": ("CF Estrela Amadora", "Estrela da Amadora"), "Famalicao": ("Famalicão",), "Gil Vicente": (),
        "Guimaraes": ("Vitória SC", "Vitoria Guimarães", "Vitória de Guimarães"), "Maritimo": ("CS Marítimo", "Marítimo Funchal"), "Moreirense": (), "Nacional": ("CD Nacional", "Nacional Madeira"),
        "Porto": ("FC Porto",), "Rio Ave": (), "Santa Clara": (), "Sp Braga": ("Sporting Braga", "S.C. Braga", "SC Braga", "Braga"), "Sp Lisbon": ("Sporting CP", "Sporting Lissabon")}),
}


def support_documents() -> dict[str, Any]:
    """What the reading of Unibet needs to know about the leagues."""
    return build_support_documents(
        leagues={x.name: dict(leagueId=x.sofascore, categoryId=x.category, country=x.unibet[0], slug=key, teams=[]) for key, x in STYLE_LEAGUES.items()},
        league_urls={x.name: dict(countrySlug=x.unibet[0], leagueSlug=x.unibet[1], baseUrl=x.url) for x in STYLE_LEAGUES.values()}, ranking_rows=[])


class Aside(corner_leagues.Aside):
    """The database with these leagues in the place of the ordinary ones. Everything else, such as the bets, is the same."""
    NAMES = {FIXTURES_CANONICAL: STYLE_MATCHES, MARKET_SNAPSHOTS: STYLE_SNAPSHOTS, MATCH_RESULTS_CANONICAL: STYLE_MATCHES, MATCH_STATS_CANONICAL: STYLE_COUNTS}
