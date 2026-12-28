from datetime import timedelta
from http import HTTPStatus

import pytest

pytest.importorskip("pandas")

from scripts.forward_v2 import collect_other_books as job
from scripts.forward_v2.settle_count_bets import settle_bet365
from tests.v2.test_bet365_bets import Table
from tests.v2.test_disagreement_bets import graded_world
from tests.v2.test_other_books import KEY, NOW, START, Database, fixture
from ullebets_v2.ev_model import pinnacle_model as pm
from ullebets_v2.read_api.http import dispatch_get
from ullebets_v2.storage.collections import (
    DISAGREEMENT_RESULTS, DISAGREEMENT_TIPS, FIXTURES_CANONICAL, MARKET_SNAPSHOTS, OTHER_BOOK_PRICES, OTHER_BOOK_TIPS, PINNACLE_RESULTS, PINNACLE_TIPS,
)
from ullebets_v2.storage.indexes import build_core_index_plan

AT = NOW + timedelta(minutes=1)


def price(book, over, under, at=NOW, moment="now", line=5.5):
    return dict(match_key=KEY, book=book, source=book, moment=moment, fetched_at=at, ladders=dict(cornerKicks=[dict(scope="home", line=line, over=over, under=under)]))


def snapshot(over, at=NOW, **more):
    return dict(match_key=KEY, stat_key="cornerKicks", period="ALL", scope="home", line=5.5, over_odds=over, under_odds=1.6, snapshot_time=at, **more)


def world(prices, snapshots=()):
    return Database({FIXTURES_CANONICAL: Table([fixture()]), OTHER_BOOK_PRICES: Table(prices), MARKET_SNAPSHOTS: Table(snapshots), OTHER_BOOK_TIPS: Table(), PINNACLE_TIPS: Table()})


def go(db, write=True, at=AT, **more):
    return job.place_pinnacle(db, at, write=write, clock=lambda: at, **more)


SHARP = price("pinnacle", 1.9, 1.95)


def test_each_bookmaker_is_judged_once_by_pinnacle():
    db = world([SHARP, price("bet365", 1.8, 2.2)], [snapshot(2.2)])
    assert len(go(db, write=False)) == 2 and not db[PINNACLE_TIPS].rows
    bets = {t["book"]: t for t in go(db)}
    assert (bets["unibet"]["bet"]["side"], bets["bet365"]["bet"]["side"], bets["unibet"]["bet"]["against"]) == ("over", "under", "pinnacle")
    chance = 1 / 1.9 - (1 / 1.9 + 1 / 1.95 - 1) / 2
    assert bets["unibet"]["bet"]["ev"] == pytest.approx(2.2 * chance - 1) and bets["unibet"]["bet"]["agrees_218"] is None and bets["unibet"]["stage"] == "1d"
    assert go(db) == [] and len(db[PINNACLE_TIPS].rows) == 2


def test_it_looks_again_until_there_is_a_bet_and_that_one_stands():
    db = world([SHARP], [snapshot(1.9)])
    (none,) = go(db)
    assert none["book"] == "unibet" and none["bet"] is None and go(db) == []
    later = NOW + timedelta(hours=2)
    db[OTHER_BOOK_PRICES].rows += [price("pinnacle", 1.9, 1.95, later), price("bet365", 1.8, 2.2, later)]
    db[MARKET_SNAPSHOTS].rows.append(snapshot(2.5, later))
    assert sorted(t["bet"]["odds"] for t in go(db, at=later + timedelta(minutes=1))) == [2.2, 2.5]
    last = NOW + timedelta(hours=4)
    db[OTHER_BOOK_PRICES].rows.append(price("pinnacle", 1.9, 1.95, last))
    db[MARKET_SNAPSHOTS].rows.append(snapshot(3., last))
    assert go(db, at=last + timedelta(minutes=1)) == [] and len({(r["version"], r["match_key"]) for r in db[PINNACLE_TIPS].rows}) == 3


def test_old_odds_other_lines_wrong_times_and_matches_off_are_left_alone():
    assert go(world([SHARP], [snapshot(2.2, NOW - timedelta(minutes=61))])) == [] and go(world([price("pinnacle", 1.9, 1.95, line=6.5)], [snapshot(2.2)])) == []
    assert go(world([price("bet365", 1.8, 2.2)], [snapshot(2.2)])) == [] and go(world([SHARP], [snapshot(2.2, invalid_for_model=True)])) == []
    for before in (.5, 37):
        at = START - timedelta(hours=before)
        assert go(world([price("pinnacle", 1.9, 1.95, at)], [snapshot(2.2, at)]), at=at + timedelta(minutes=1)) == []
    gone = world([SHARP], [snapshot(2.2)])
    gone[FIXTURES_CANONICAL].rows[0]["status_type"] = "postponed"
    assert go(gone) == []


def test_unibet_is_read_beside_pinnacle_once_the_day_before(monkeypatch):
    monkeypatch.setattr(job, "load_fixture_targets_from_database", lambda **_: [fixture()])
    asked = []
    def read(targets, support, now):
        asked.append([t["match_key"] for t in targets])
        return [snapshot(2.2, now), dict(snapshot(9., now), stat_key="totalShots")], {}, []
    db = world([SHARP])
    (tip,) = go(db, read=read)
    assert tip["bet"]["odds"] == 2.2 and asked == [[KEY]] and go(db, read=read) == [] and len(asked) == 1
    assert go(world([SHARP], [snapshot(1.9)]), read=read)[0]["bet"] is None and len(asked) == 1  # already captured
    at = START - timedelta(hours=17)
    assert go(world([price("pinnacle", 1.9, 1.95, at)]), at=at + timedelta(minutes=1), read=read) == [] and len(asked) == 1


def test_a_dry_run_and_the_decision_of_218_are_used():
    tip = dict(_id="t", match_key=KEY, stat_key="cornerKicks", observed_at=NOW, markets=dict(home=dict(unibet=5.0)), base=dict(quotes=[dict(scope="home", line=5.5, over=2.2, under=1.6, mean=5.6)]))
    (row,) = go(world([]), write=False, extra=[SHARP], tips=[tip])
    assert row["bet"]["agrees_218"] is True and row["bet"]["odds"] == 2.2


def test_two_bets_on_a_match_are_both_graded_and_shown_apart():
    db = graded_world()
    first, second, _ = db[DISAGREEMENT_TIPS].rows
    db[PINNACLE_TIPS] = Table([{**t, "_id": f"{pm.VERSION}:a:{t['bet']['book']}", "version": f"{pm.VERSION}_{t['bet']['book']}", "match_key": "a", "book": t["bet"]["book"],
                               "bet": {k: v for k, v in dict(t["bet"], against="pinnacle").items() if k != "agrees_pinnacle"}} for t in (first, second)])
    db[PINNACLE_RESULTS] = Table()
    assert settle_bet365(db, NOW, dry_run=False, source=PINNACLE_TIPS, target=PINNACLE_RESULTS) == dict(waiting=2, graded=2, bets=2, dry_run=False)
    assert {r["_id"].split(":")[-1]: (r["profit"], r["closing_odds"]) for r in db[PINNACLE_RESULTS].rows} == dict(unibet=(1, 1.9), bet365=(-1, 2.1)) and not db[DISAGREEMENT_RESULTS].rows
    status, body = dispatch_get(db, "/api/v1/bets/pinnacle", {})
    assert status == HTTPStatus.OK and body["judged"] == 1 and body["counts"] == dict(pending=0, settled=2) and {b["against"] for b in body["bets"]} == {"pinnacle"}
    assert dispatch_get(db, "/api/v1/bets/disagreement", {})[1]["counts"] == dict(pending=2, settled=0)


def test_the_collections_have_indexes():
    assert {PINNACLE_TIPS, PINNACLE_RESULTS} <= {row["collection"] for row in build_core_index_plan()}
