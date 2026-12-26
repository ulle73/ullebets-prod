from datetime import UTC, datetime, timedelta

from tests.v2.test_read_api import FakeCollection, FakeDatabase

from ullebets_v2.read_api.other_books import read_other_books

START = datetime(2026, 12, 27, 15, tzinfo=UTC)
CORNERS = {"cornerKicks": [{"scope": "all", "line": 9.5, "over": 1.9, "under": 1.8}]}


def price(book: str, hours: float, **more) -> dict:
    return {"match_key": "m", "book": book, "moment": "now", "fetched_at": START - timedelta(hours=hours), "three": {}, "totals": [], "ladders": {}, **more}


def read(*rows):
    return read_other_books(FakeDatabase(other_book_prices=FakeCollection(rows)), "m", START)


def test_the_newest_reading_before_kickoff_that_has_the_lines():
    late = {"cornerKicks": [{"scope": "home", "line": 4.5, "over": 2.0, "under": None}]}
    found = read(price("bet365", 20, ladders=CORNERS), price("bet365", 2, ladders=late), price("bet365", 1), price("bet365", -1, ladders=CORNERS),
                 price("bet365", 0.5, moment="closing", ladders=CORNERS), price("unibet", 1, ladders=CORNERS), {**price("bet365", 1, ladders=CORNERS), "match_key": "n"})
    assert found["lines"]["rows"] == [{"statKey": "cornerKicks", "scope": "home", "line": 4.5, "over": 2.0, "under": None}]
    assert found["lines"]["at"].startswith("2026-12-27T13:00")
    assert read(price("bet365", 3, ladders=CORNERS))["lines"]["rows"][0]["scope"] == "total"


def test_the_odds_on_the_winner_become_chances_without_the_margin():
    three = {"1": 2.0, "X": 4.0, "2": 4.0}
    found = read(price("pinnacle", 5, three={"1": 1.9, "X": 3.8, "2": 3.8}, totals=[[1.5, 1.2, 4.0], [2.5, 1.9, 1.9]]), price("betfair", 1, three=three, money={"usable": True}))["result"]
    assert (found["home"], found["draw"], found["away"], found["over25"]) == (0.5, 0.25, 0.25, 0.5)
    assert "book" not in found
    assert read(price("betfair", 1, three=three, money={"usable": True}))["result"]["over25"] is None
    # Too little money behind the price, or a price is missing.
    assert read(price("betfair", 1, three=three, money={"usable": False}))["result"] is None
    assert read(price("pinnacle", 1, three={"1": 2.0, "X": None, "2": 4.0}))["result"] is None


def test_nothing_without_readings_or_a_kickoff():
    assert read() == {"lines": None, "result": None}
    assert read_other_books(FakeDatabase(other_book_prices=FakeCollection([price("bet365", 3, ladders=CORNERS)])), "m", None) == {"lines": None, "result": None}
