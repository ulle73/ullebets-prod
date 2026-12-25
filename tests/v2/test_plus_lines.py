from datetime import timedelta
from http import HTTPStatus

import pytest

pytest.importorskip("pandas")

from ullebets_v2.ev_model import average_model as am
from ullebets_v2.ev_model.count_bet_rules import AVERAGE, VERSION
from ullebets_v2.read_api.http import dispatch_get
from ullebets_v2.read_api.plus_lines import read_plus_lines, span
from tests.v2.test_count_bets import NOW, run, snapshot
from tests.v2.test_read_api import FakeCollection, FakeDatabase

LADDER = [("home", 3.5, 1.6, .7), ("home", 4.5, 2.0, .55), ("home", 5.5, 3.0, .4), ("home", 6.5, 4.2, .4), ("home", 2.5, 1.4, .9), ("all", 9.5, 2.5, .39), ("away", 3.5, 3.5, .3)]


def tip(key="m", stage="1d", stat="shotsOnGoal", hours=24, version=AVERAGE, **changes):
    quotes = [dict(scope=s, line=l, over=o, under=None, blend=p, blend_mean=5., mean=5., market_mean=4.5) for s, l, o, p in LADDER]
    base = run([snapshot(over=9.0)])[-1]
    return {**base, "_id": f"{version}:{key}:{stat}:{stage}", "version": version, "match_key": key, "stat_key": stat, "stage": stage, "quotes": quotes,
            "match_start_time": NOW + timedelta(hours=hours), "observed_at": NOW, "created_at": NOW, "bet": am.choose(stat, quotes)} | changes


def base(tips, results=()):
    return FakeDatabase({"count_tips": FakeCollection(tips), "count_results": FakeCollection(list(results))})


def result(t, **counts):
    return dict(_id=t["_id"], version=t["version"], counts=counts, actual=None, won=None, profit=None, closing_odds=2.8)


def test_every_line_worth_playing_is_listed_and_the_bet_is_marked():
    seen = read_plus_lines(base([tip()]), now=NOW)
    assert [(r["scope"], r["line"], r["span"], r["main"]) for r in seen["lines"]] == [
        ("home", 5.5, "high", True), ("home", 3.5, "low", False), ("home", 4.5, "middle", False), ("away", 3.5, "high", False)]
    assert seen["counts"] == {"pending": 4, "settled": 0} and seen["all"]["bets"] == 4 and seen["main"]["bets"] == 1 and seen["all"]["chance"] is None
    # The locked rule still picks the same single bet.
    assert am.choose("shotsOnGoal", tip()["quotes"])["line"] == 5.5


def test_lines_are_graded_from_the_count_of_their_own_team():
    t = tip()
    done = read_plus_lines(base([t], [result(t, home=5, away=4, all=9)]), status="settled", now=NOW + timedelta(days=2))
    assert {(r["scope"], r["line"]): (r["status"], r["actual"], r["profit"], r["closingOdds"]) for r in done["lines"]} == {
        ("home", 5.5): ("lost", 5, -1, 2.8), ("home", 3.5): ("won", 5, .6, None), ("home", 4.5): ("won", 5, 1, None), ("away", 3.5): ("won", 4, 2.5, None)}
    assert (done["all"]["settled"], done["all"]["matches"], done["all"]["won"]) == (4, 1, 3)
    assert done["all"]["chance"] == pytest.approx((.4 + .7 + .55 + .3) / 4) and done["main"]["roi"] == -1
    assert {k: v["settled"] for k, v in done["spans"].items()} == {"low": 1, "middle": 1, "high": 2}


def test_filters_change_the_list_but_not_the_table_of_odds():
    rows = [tip(), tip("n", stat="totalShots"), tip("o", stage="2h", hours=1.5), tip("p", version=VERSION), tip("q", bet=None)]
    count = lambda **f: len(read_plus_lines(base(rows), now=NOW, **f)["lines"])
    assert (count(), count(odds="low"), count(stat="totalShots"), count(stage="2h"), count(odds="low", stage="2h"), count(stat="cornerKicks"), count(limit=2)) == (12, 3, 4, 4, 1, 0, 2)
    assert read_plus_lines(base(rows), odds="low", now=NOW)["all"]["bets"] == 12
    assert read_plus_lines(base(rows), limit=2, now=NOW)["hasMore"] is True


def test_odds_belong_to_one_span_each():
    assert [span(o) for o in (1.5, 1.99, 2, 2.99, 3, 4)] == ["low", "low", "middle", "middle", "high", "high"]


def test_the_page_is_served():
    status, body = dispatch_get(base([tip(hours=24 * 3650)]), "/api/v1/plus", {"odds": ["high"], "limit": ["10"]})
    assert status == HTTPStatus.OK and [r["line"] for r in body["lines"]] == [5.5, 3.5]
