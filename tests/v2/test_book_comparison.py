from datetime import timedelta
from http import HTTPStatus

import pytest

from scripts.forward_v2.settle_count_bets import settle_comparison
from tests.v2.test_bet365_bets import Table
from tests.v2.test_other_books import NOW, Database
from ullebets_v2.odds.book_comparison import best, miss, once, pairs, table, unibet_readings
from ullebets_v2.read_api.http import dispatch_get
from ullebets_v2.storage.collections import (
    BOOK_COMPARISONS, FIXTURES_CANONICAL, MARKET_SNAPSHOTS, MATCH_RESULTS_CANONICAL, MATCH_STATS_CANONICAL, OTHER_BOOK_LINKS, OTHER_BOOK_PRICES, OTHER_BOOK_TIPS,
)

COUNTS = {s: dict(unibet=u, bet365=b, pinnacle=9.) for s, u, b in (("home", 12., 14.), ("away", 13., 10.))}


def reading(key, at, moment="now", line=13.5, over=2., under=1.8, stat="totalShots"):
    return dict(match_key=key, book="bet365", moment=moment, fetched_at=at, ladders={stat: [dict(scope="home", line=line, over=over, under=under)]})


def tip(key, at, over=1.8, under=None, stat="totalShots"):
    return dict(_id=key + stat, match_key=key, stat_key=stat, observed_at=at, markets=COUNTS, base=dict(quotes=[dict(scope="home", line=13.5, over=over, under=under)]))


def snapshot(key, at, over=1.9, line=13.5, **more):
    return dict(match_key=key, stat_key="totalShots", period="ALL", scope="home", line=line, over_odds=over, under_odds=None, snapshot_time=at, **more)


def world(start):
    at = start - timedelta(hours=24)
    return Database({
        BOOK_COMPARISONS: Table(), OTHER_BOOK_LINKS: Table([dict(match_key=k, start_time=start) for k in "ab"]),
        OTHER_BOOK_PRICES: Table([reading("a", at), reading("a", start - timedelta(hours=1), "late", over=1.7), reading("b", at)]),
        OTHER_BOOK_TIPS: Table([tip("a", at), tip("b", at)]), MARKET_SNAPSHOTS: Table([snapshot("a", start - timedelta(minutes=70))]),
        MATCH_RESULTS_CANONICAL: Table([dict(match_key=k, status_type="finished", home_score=1, away_score=0) for k in "ab"]),
        MATCH_STATS_CANONICAL: Table([dict(match_key="a", stat_key="totalShots", period="ALL", scope=s, actual_value=v, home_value=12, away_value=13, total_value=25)
                                      for s, v in (("home", 12), ("away", 13), ("all", 25))]),
        FIXTURES_CANONICAL: Table([dict(match_key=k, start_time=start, home_team_name="Sydney", away_team_name="Perth", league_name="A-League") for k in "ab"]),
    })


def test_only_the_same_line_at_the_same_time_is_compared():
    near, far = snapshot("a", NOW + timedelta(minutes=90)), snapshot("a", NOW + timedelta(minutes=91), over=9.)
    (row,) = pairs([reading("a", NOW)], unibet_readings([], [near, far]))
    assert row["lines"] == [dict(scope="home", line=13.5, over=dict(unibet=1.9, bet365=2.), under=dict(unibet=None, bet365=1.8))]
    assert pairs([reading("a", NOW)], unibet_readings([], [far])) == []
    assert pairs([reading("a", NOW, line=12.5)], unibet_readings([], [near])) == []
    assert pairs([reading("a", NOW)], unibet_readings([], [{**near, "invalid_for_model": True}])) == []
    assert pairs([reading("a", NOW)], unibet_readings([], [near], lambda _: True)) == []


def test_the_nearest_reading_of_unibet_is_used():
    (row,) = pairs([reading("a", NOW)], unibet_readings([tip("a", NOW)], [snapshot("a", NOW - timedelta(minutes=30))]))
    assert row["lines"][0]["over"]["unibet"] == 1.8 and row["counts"]["home"] == dict(unibet=12., bet365=14.)


def test_the_best_is_nobody_when_one_is_missing_or_both_are_equal():
    assert best(dict(unibet=1.9, bet365=2.)) == "bet365" and best(dict(unibet=2.1, bet365=2.)) == "unibet"
    assert best(dict(unibet=None, bet365=2.)) is None and best(dict(unibet=2., bet365=2.)) is None


def test_a_match_counts_once_in_the_table_and_the_day_before_goes_first():
    unibet = unibet_readings([tip("a", NOW)], [snapshot("a", NOW + timedelta(hours=20))])
    rows = pairs([reading("a", NOW + timedelta(hours=20), "late", over=1.5), reading("a", NOW)], unibet)
    assert len(rows) == 2 and [r["moment"] for r in once(rows)] == ["now"]
    rows = [{**r, "actual": dict(home=12, away=13, all=25)} for r in rows]
    assert miss(once(rows)[0]) == dict(unibet=0, bet365=2.5)
    shots = table(rows)[0]
    assert shots["sides"]["over"] == dict(lines=1, matches=1, unibet=0, bet365=1, ratio=pytest.approx(2 / 1.8 - 1))
    assert shots["sides"]["under"]["lines"] == 0 and shots["sides"]["under"]["ratio"] is None
    assert shots["nearest"] == dict(matches=1, unibet=1, bet365=0, miss=dict(unibet=0, bet365=2.5))


def test_a_match_is_stored_once_when_its_counts_are_known():
    db = world(NOW - timedelta(hours=5))
    assert settle_comparison(db, NOW, dry_run=True)["matches"] == 1 and not db[BOOK_COMPARISONS].rows
    assert settle_comparison(db, NOW, dry_run=False) == dict(matches=1, rows=2, dry_run=False)  # b has no statistics yet
    assert settle_comparison(db, NOW, dry_run=False)["matches"] == 0 and [r["_id"] for r in db[BOOK_COMPARISONS].rows] == ["a"]
    status, body = dispatch_get(db, "/api/v1/bets/compare", {})
    assert status == HTTPStatus.OK and body["graded"] == 1 and body["matches"] == [] and body["table"][0]["sides"]["over"]["bet365"] == 1


def test_the_page_shows_the_newest_pair_of_matches_to_come():
    from datetime import UTC, datetime
    db = world(datetime.now(UTC) + timedelta(minutes=30))
    body = dispatch_get(db, "/api/v1/bets/compare", {})[1]
    assert [m["matchKey"] for m in body["matches"]] == ["a", "b"] and body["graded"] == 0
    first = body["matches"][0]
    assert first["homeTeamName"] == "Sydney" and first["lines"] == [dict(stat="totalShots", scope="home", line=13.5, over=dict(unibet=1.9, bet365=1.7, best="unibet"),
                                                                       under=dict(unibet=None, bet365=1.8, best=None))]
