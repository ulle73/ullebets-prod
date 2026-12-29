"""The bets our forecast and the comparison of bookmakers agree on."""
from datetime import UTC, datetime, timedelta
from http import HTTPStatus

import pytest

from ullebets_v2.ev_model.agreement_model import BOOKS, OURS, agreed
from ullebets_v2.read_api.agreement_bets import read_agreement_bets
from ullebets_v2.read_api.http import _cache_policy, dispatch_get
from ullebets_v2.read_api.leaderboard import read_leaderboard
from ullebets_v2.storage.collections import BET365_TIPS, COUNT_TIPS, DISAGREEMENT_RESULTS, DISAGREEMENT_TIPS, FIXTURES_CANONICAL
from tests.v2.test_other_books import Database, Table

START = datetime(2026, 12, 30, 20, tzinfo=UTC)


def tip(name, hours, side="over", scope="home", line=4.5, odds=2., key="m1", version="v", **more):
    return dict(_id=name, version=version, match_key=key, stat_key="shotsOnGoal", stage="1d", match_start_time=START, observed_at=START - timedelta(hours=hours), created_at=START - timedelta(hours=hours),
                home_team_name="Arsenal", away_team_name="Chelsea", bet=dict(side=side, scope=scope, line=line, odds=odds, probability=.55, ev=.1, expected=5., market_expected=4.6), **more)


def names(*tips):
    return [(a["_id"], b["_id"]) for a, b in agreed(list(tips))]


def test_the_bet_that_came_last_is_taken_at_its_own_odds():
    assert names((OURS, tip("a", 30)), (BOOKS, tip("b", 20, line=5.5))) == [("b", "a")]
    assert names((BOOKS, tip("b", 30)), (OURS, tip("a", 20))) == [("a", "b")]
    # Read at the same time: the one of the bookmakers.
    assert names((BOOKS, tip("a", 20)), (OURS, tip("z", 20))) == [("a", "z")]


def test_two_of_the_same_kind_do_not_agree():
    assert names((OURS, tip("a", 30)), (OURS, tip("b", 20))) == names((BOOKS, tip("a", 30)), (BOOKS, tip("b", 20))) == []
    assert names((OURS, tip("a", 30)), (BOOKS, tip("b", 20, scope="away")), (BOOKS, tip("c", 19, key="m2"))) == []


def test_only_the_first_on_each_match_and_statistic():
    assert names((OURS, tip("a", 30)), (BOOKS, tip("b", 20)), (OURS, tip("c", 10)), (OURS, tip("d", 9, scope="all")), (BOOKS, tip("e", 8, scope="all"))) == [("b", "a")]


def test_a_bet_on_the_other_side_stops_it():
    assert names((OURS, tip("a", 30)), (OURS, tip("b", 25, side="under")), (BOOKS, tip("c", 20))) == []
    # One that comes afterwards was not known when the bet was made.
    assert names((OURS, tip("a", 30)), (BOOKS, tip("b", 20)), (OURS, tip("c", 10, side="under"))) == [("b", "a")]


def test_bets_added_afterwards_never_count():
    assert names((OURS, tip("a", 30, placed_late=True)), (BOOKS, tip("b", 20))) == []


def database():
    books = tip("b", 20, line=5.5, odds=2.3)
    books["bet"]["book"] = "bet365"
    return Database({
        COUNT_TIPS: Table([tip("old", 40, version="count_model_v1"), tip("a", 30, version="average_218")]), DISAGREEMENT_TIPS: Table([books]), BET365_TIPS: Table([{**tip("no", 25), "bet": None}]),
        DISAGREEMENT_RESULTS: Table([dict(_id="b", won=True, actual=7, profit=1.3, closing_odds=2.)]), FIXTURES_CANONICAL: Table([dict(match_key="m1", home_team_key="ars", league_name="Premier League")]),
    })


def test_the_page_shows_the_bet_and_what_it_agrees_with():
    data = read_agreement_bets(database(), now=START + timedelta(hours=5))
    [bet] = data["bets"]
    assert (bet["book"], bet["from"], bet["line"], bet["odds"], bet["status"], bet["homeTeamKey"]) == ("bet365", "disagreement", 5.5, 2.3, "won", "ars")
    assert bet["agrees"] == {"from": "average_218", "book": "unibet", "line": 4.5, "odds": 2.}
    assert data["summary"]["profit"] == 1.3 and data["books"]["bet365"]["settled"] == 1 and data["books"]["unibet"]["bets"] == 0 and data["counts"] == {"pending": 0, "settled": 1}
    assert read_agreement_bets(database(), stat="cornerKicks")["bets"] == [] == read_agreement_bets(Database())["bets"]
    status, body = dispatch_get(database(), "/api/v1/bets/agreement", {"status": ["settled"]})
    assert status == HTTPStatus.OK and len(body["bets"]) == 1 and _cache_policy("/api/v1/bets/agreement") is not None


def test_the_leaderboard_measures_it_as_the_others():
    row = next(m for m in read_leaderboard(database())["models"] if m["model"] == "agreement")
    assert (row["bets"], row["settled"], row["profit"], row["since"]["settled"]) == (1, 1, 1.3, 1) and row["worth"]["average"] == pytest.approx(2.3 * (1 / 2 - .04) - 1)
    assert all(m["model"] != "agreement" for m in read_leaderboard(database(), safe=True)["models"])
