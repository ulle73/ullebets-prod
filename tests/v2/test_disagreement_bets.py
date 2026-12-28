from datetime import timedelta
from http import HTTPStatus

import pytest

pytest.importorskip("pandas")

from scripts.forward_v2 import collect_other_books as job
from scripts.forward_v2.settle_count_bets import settle_bet365
from tests.v2.test_bet365_bets import Table
from tests.v2.test_other_books import KEY, NOW, START, Database, fixture
from ullebets_v2.ev_model import disagreement_model as dm
from ullebets_v2.read_api.http import dispatch_get
from ullebets_v2.storage.collections import (
    BET365_RESULTS, DISAGREEMENT_RESULTS, DISAGREEMENT_TIPS, FIXTURES_CANONICAL, MARKET_SNAPSHOTS, MATCH_RESULTS_CANONICAL, MATCH_STATS_CANONICAL, OTHER_BOOK_PRICES, OTHER_BOOK_TIPS,
)
from ullebets_v2.storage.indexes import build_core_index_plan

CORNERS = dict(scope="home", line=5.5, over=dict(unibet=2.04, bet365=1.8), under=dict(unibet=1.64, bet365=1.909))
AT = NOW + timedelta(minutes=1)


def test_a_bet_is_worth_what_the_other_bookmaker_says():
    found = dm.options([CORNERS])
    assert [(o["book"], o["side"], o["against"]) for o in found] == [("bet365", "under", "unibet"), ("unibet", "over", "bet365")]
    margin = 1 / 1.8 + 1 / 1.909 - 1
    assert found[1]["probability"] == pytest.approx(1 / 1.8 - margin / 2) and found[1]["ev"] == pytest.approx(2.04 * (1 / 1.8 - margin / 2) - 1)
    assert found[1]["fair_odds"] * found[1]["probability"] == pytest.approx(1) and found[1]["other_odds"] == 1.8


def test_the_other_bookmaker_must_sell_both_sides():
    shots = dict(scope="home", line=6.5, over=dict(unibet=1.8, bet365=2.4), under=dict(unibet=None, bet365=1.55))
    assert dm.options([shots]) == []  # bet365 pays more, but Unibet's own fee is not known
    assert [o["book"] for o in dm.options([dict(shots, over=dict(unibet=2.8, bet365=2.4))])] == ["unibet"]


def test_small_gaps_whole_lines_and_extreme_odds_are_no_bets():
    even = dict(scope="all", line=9.5, over=dict(unibet=1.96, bet365=1.9), under=dict(unibet=1.9, bet365=1.9))
    assert dm.options([even]) == []  # worth less than it costs once the fee is off
    assert dm.options([dict(even, over=dict(unibet=2.03, bet365=1.9))]) == []  # 1.5 percent
    assert len(dm.options([dict(even, over=dict(unibet=2.05, bet365=1.9))])) == 1
    assert dm.options([dict(even, line=9., over=dict(unibet=2.5, bet365=1.9))]) == []
    assert dm.options([dict(even, over=dict(unibet=5., bet365=4.2), under=dict(unibet=1.2, bet365=1.2))]) == []


def test_votes_are_yes_no_or_missing():
    tip = dict(markets=dict(home=dict(unibet=5.4, bet365=5.0)), base=dict(quotes=[dict(scope="home", mean=5.2)]))
    bet = dict(scope="home", side="over", line=5.5, odds=2.04)
    assert dm.vote_218(dict(bet, book="unibet"), tip) is False and dm.vote_218(dict(bet, book="bet365"), tip) is True
    assert dm.vote_218(dict(bet, book="unibet", side="under"), tip) is True and dm.vote_218(dict(bet, book="unibet"), None) is None
    ladder = [dict(scope="home", line=5.5, over=1.8, under=2.0)]
    assert dm.vote_pinnacle(bet, ladder) is True and dm.vote_pinnacle(dict(bet, odds=1.6), ladder) is False
    assert dm.vote_pinnacle(dict(bet, line=6.5), ladder) is None and dm.vote_pinnacle(bet, []) is None


def world(unibet_at=NOW, over=2.04, moment="now", bet365=1.8):
    price = lambda book, ladder, m: dict(match_key=KEY, book=book, source=book, moment=m, fetched_at=NOW, ladders=dict(cornerKicks=[ladder]))
    row = lambda o, u: dict(scope="home", line=5.5, over=o, under=u)
    return Database({
        FIXTURES_CANONICAL: Table([fixture()]), OTHER_BOOK_PRICES: Table([price("bet365", row(bet365, 1.909), moment), price("pinnacle", row(1.9, 1.95), "now")]),
        OTHER_BOOK_TIPS: Table([dict(_id="t", match_key=KEY, stat_key="cornerKicks", observed_at=unibet_at, markets=dict(home=dict(unibet=5.0, bet365=5.4)),
                                     base=dict(quotes=[dict(scope="home", line=5.5, over=over, under=1.9, mean=5.6)]))]),
        DISAGREEMENT_TIPS: Table(), DISAGREEMENT_RESULTS: Table()})


def go(db, write=True, at=AT, **more):
    return job.place_disagreement(db, at, write=write, clock=lambda: at, **more)


def test_the_job_stores_one_decision_per_match_and_statistic():
    db = world()
    assert len(go(db, write=False)) == 1 and not db[DISAGREEMENT_TIPS].rows
    (tip,) = go(db)
    assert (tip["_id"], tip["stage"], tip["bet"]["book"], tip["bet"]["side"]) == (f"{dm.VERSION}:{KEY}:cornerKicks", "1d", "unibet", "over")
    assert tip["bet"]["agrees_218"] is True and tip["bet"]["agrees_pinnacle"] is True and tip["lines"]
    assert go(db) == [] and len(db[DISAGREEMENT_TIPS].rows) == 1
    (none,) = go(world(over=1.8))
    assert none["bet"] is None and none["options"] == []  # remembered, so that the odds are not asked again until they please


def test_odds_that_are_old_apart_late_or_off_are_left_alone():
    assert go(world(unibet_at=NOW - timedelta(minutes=31))) == [] and go(world(moment="late")) == []
    assert go(world(), at=NOW + timedelta(minutes=31)) == [] and go(world(), at=START + timedelta(minutes=1)) == []
    gone = world()
    gone[FIXTURES_CANONICAL].rows[0]["status_type"] = "postponed"
    assert go(gone) == []


def test_a_dry_run_uses_what_it_has_read():
    full, db = world(), world()
    db[OTHER_BOOK_PRICES].rows, db[OTHER_BOOK_TIPS].rows = [], []
    (tip,) = go(db, write=False, extra=full[OTHER_BOOK_PRICES].rows, tips=full[OTHER_BOOK_TIPS].rows)
    assert tip["bet"]["agrees_pinnacle"] is True and tip["bet"]["agrees_218"] is True


def graded_world():
    start = NOW - timedelta(hours=5)
    def tip(key, book, side, **votes):
        return dict(_id=f"{dm.VERSION}:{key}:cornerKicks", version=dm.VERSION, match_key=key, stat_key="cornerKicks", stage="1d", observed_at=start - timedelta(hours=24),
                    created_at=start - timedelta(hours=24), match_start_time=start, home_team_name="Sydney", away_team_name="Perth", lines=[], options=[],
                    bet=book and dict(scope="home", side=side, line=5.5, book=book, against="x", odds=2., other_odds=1.8, probability=.52, fair_odds=1.92, ev=.04,
                                      **{"agrees_218": None, "agrees_pinnacle": None, **votes}))
    return Database({
        DISAGREEMENT_TIPS: Table([tip("a", "unibet", "over", agrees_218=True), tip("b", "bet365", "under", agrees_218=False), tip("c", None, None)]), DISAGREEMENT_RESULTS: Table(),
        MARKET_SNAPSHOTS: Table([dict(match_key="a", stat_key="cornerKicks", period="ALL", scope="home", line=5.5, over_odds=1.9, under_odds=1.9, snapshot_time=start - timedelta(minutes=10))]),
        OTHER_BOOK_PRICES: Table([dict(match_key=k, book="bet365", moment="late", fetched_at=start - timedelta(hours=1), ladders=dict(cornerKicks=[dict(scope="home", line=5.5, over=1.5, under=2.1)])) for k in "ab"]),
        MATCH_RESULTS_CANONICAL: Table([dict(match_key=k, status_type="finished", home_score=1, away_score=0) for k in "abc"]),
        MATCH_STATS_CANONICAL: Table([dict(match_key=k, stat_key="cornerKicks", period="ALL", scope=s, actual_value=v, home_value=7, away_value=3, total_value=10)
                                      for k in "abc" for s, v in (("home", 7), ("away", 3), ("all", 10))]),
        FIXTURES_CANONICAL: Table([dict(match_key="a", home_team_key="l:1", away_team_key="l:2", league_name="A-League")]),
    })


def test_each_bet_is_graded_against_the_last_odds_of_its_own_bookmaker():
    db = graded_world()
    grade = lambda dry: settle_bet365(db, NOW, dry_run=dry, source=DISAGREEMENT_TIPS, target=DISAGREEMENT_RESULTS)
    assert grade(True)["graded"] == 3 and not db[DISAGREEMENT_RESULTS].rows
    assert grade(False) == dict(waiting=3, graded=3, bets=2, dry_run=False) and grade(False)["waiting"] == 0 and not db[BET365_RESULTS].rows
    rows = {r["match_key"]: r for r in db[DISAGREEMENT_RESULTS].rows}
    assert (rows["a"]["profit"], rows["a"]["closing_odds"]) == (1, 1.9) and (rows["b"]["profit"], rows["b"]["closing_odds"]) == (-1, 2.1) and rows["c"]["won"] is None


def test_the_page_gets_the_model_apart_with_its_groups():
    db = graded_world()
    settle_bet365(db, NOW, dry_run=False, source=DISAGREEMENT_TIPS, target=DISAGREEMENT_RESULTS)
    status, body = dispatch_get(db, "/api/v1/bets/disagreement", {})
    assert status == HTTPStatus.OK and body["judged"] == 3 and body["needed"] == 300 and body["counts"] == dict(pending=0, settled=2)
    assert body["summary"]["profit"] == 0 and body["summary"]["beatClose"] == 1 and len(body["curve"]) == 2
    assert {k: v["settled"] for k, v in body["groups"].items()} == dict(unibet=1, bet365=1, with218=1, without218=1, withPinnacle=0, withoutPinnacle=0, oldLeagues=2, cornerLeagues=0)
    first = next(b for b in body["bets"] if b["matchKey"] == "a")
    assert (first["book"], first["fairOdds"], first["agrees218"], first["agreesPinnacle"], first["homeTeamKey"], first["status"]) == ("unibet", 1.92, True, None, "l:1", "won")
    assert "expected" not in first and dispatch_get(db, "/api/v1/bets/disagreement", {"stat": ["totalShots"]})[1]["bets"] == []


def test_the_collections_have_indexes():
    assert {DISAGREEMENT_TIPS, DISAGREEMENT_RESULTS} <= {row["collection"] for row in build_core_index_plan()}
