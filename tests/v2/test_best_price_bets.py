from datetime import timedelta
from http import HTTPStatus

import pytest

pytest.importorskip("pandas")

from scripts.forward_v2 import collect_other_books as job
from scripts.forward_v2.settle_count_bets import settle_bet365
from tests.v2.test_average_model import average
from tests.v2.test_bet365_bets import Table
from tests.v2.test_other_books import KEY, NOW, START, Database, fixture
from ullebets_v2.ev_model import average_model as am, bet365_model, best_price_model as bp
from ullebets_v2.read_api.http import _cache_policy, dispatch_get
from ullebets_v2.storage.collections import (
    BEST_PRICE_RESULTS, BEST_PRICE_TIPS, FIXTURES_CANONICAL, MARKET_SNAPSHOTS, MATCH_RESULTS_CANONICAL, MATCH_STATS_CANONICAL, OTHER_BOOK_PRICES, OTHER_BOOK_TIPS,
)
from ullebets_v2.storage.indexes import build_core_index_plan

AT = NOW + timedelta(minutes=1)
STAT = "shotsOnGoal"
row = lambda line, over, under=None, scope="home": dict(scope=scope, line=line, over=over, under=under)  # noqa: E731
UNIBET = [row(3.5, 1.75), row(4.5, 2.6)]
BET365 = [row(3.5, 1.85, 1.95), row(4.5, 2.5, 1.5), row(5.5, 3.9, 1.25)]
GOALS = (1.5, 1.2)


def model():
    base = average(cutoff=NOW.timestamp() - 3600)
    return {**base, "matches": {KEY: base["matches"]["m"]}}


def said(unibet=UNIBET, bet365=BET365, stat=STAT):
    m = model()
    return bp.decide(stat, dict(unibet=unibet, bet365=bet365), m["matches"][KEY], m["stats"][stat], GOALS, 24, "1d")


def test_the_highest_odds_are_taken_and_bet365_when_equal():
    assert bp.highest(dict(unibet=2.1, bet365=2.0)) == "unibet" and bp.highest(dict(unibet=2.0, bet365=2.0)) == "bet365"
    assert bp.highest(dict(unibet=None, bet365=1.5)) == "bet365" and bp.highest(dict(unibet=None, bet365=None)) is None


def test_one_chance_for_both_bookmakers():
    m, found = model(), said()
    ours = [am.decide(STAT, UNIBET, m["matches"][KEY], m["stats"][STAT], GOALS, 24, "1d")["quotes"][0]["blend_mean"],
            bet365_model.decide(STAT, BET365, m["matches"][KEY], m["stats"][STAT], GOALS, 24, "1d")["quotes"][0]["blend_mean"]]
    assert ours[0] != ours[1] and all(q["blend_mean"] == pytest.approx((ours[0] * ours[1]) ** .5) for q in found["quotes"])
    assert [q["line"] for q in found["quotes"]] == [3.5, 4.5, 5.5] and found["quotes"][2]["over"] == dict(unibet=None, bet365=3.9)
    # Better odds never change the chance of the bet, only where it is made.
    assert found["quotes"][0]["under"] == dict(unibet=None, bet365=1.95)


def test_options_take_the_best_price_on_each_side_within_the_odds():
    q = dict(scope="home", line=4.5, chance=.5, over=dict(unibet=2.2, bet365=2.1), under=dict(unibet=None, bet365=2.05), blend_mean=4.6, market_mean=4.4)
    first, second = bp.options([q])
    assert (first["book"], first["side"], first["odds"], first["other_odds"], first["ev"]) == ("unibet", "over", 2.2, 2.1, pytest.approx(.1))
    assert (second["book"], second["side"], second["other_odds"]) == ("bet365", "under", None)
    assert bp.options([dict(q, over=dict(unibet=1.9, bet365=1.8), under=dict(unibet=None, bet365=1.9))]) == []
    assert bp.options([dict(q, chance=.9, over=dict(unibet=1.45, bet365=1.4), under=dict(unibet=None, bet365=8.))]) == []


def test_bookmakers_that_count_different_things_give_no_decision():
    assert said(bet365=[row(11.5, 1.85, 1.95)]) == dict(quotes=[], bet=None)
    assert said(bet365=[row(3.5, 1.85, 1.95, scope="away")])["quotes"] == []


def world(unibet_at=NOW, moment="now", sharp=True, unibet=UNIBET, own=None):
    price = lambda book, **more: dict(match_key=KEY, book=book, source=book, moment="now", fetched_at=NOW, ladders={}, three={}, totals=[], **more)  # noqa: E731
    pinnacle = {**price("pinnacle"), "three": {"1": 2.1, "X": 3.4, "2": 3.6}, "totals": [(2.5, 1.95, 1.9)]}
    snapshots = [dict(match_key=KEY, stat_key=STAT, period="ALL", scope=r["scope"], line=r["line"], over_odds=r["over"], under_odds=r["under"], snapshot_time=unibet_at) for r in unibet]
    tips = [dict(_id="t", match_key=KEY, stat_key="cornerKicks", observed_at=NOW, base=dict(quotes=[], goals=own))] if own else []
    return Database({FIXTURES_CANONICAL: Table([fixture()]), MARKET_SNAPSHOTS: Table(snapshots), OTHER_BOOK_TIPS: Table(tips), BEST_PRICE_TIPS: Table(), BEST_PRICE_RESULTS: Table(),
                     OTHER_BOOK_PRICES: Table([{**price("bet365"), "moment": moment, "ladders": {STAT: BET365, "cornerKicks": BET365}}, *([pinnacle] if sharp else [])])})


def go(db, write=True, at=AT, **more):
    return job.place_best_price(db, at, write=write, model=model(), clock=lambda: at, **more)


def test_the_job_stores_one_decision_per_match_and_statistic():
    db = world()
    assert len(go(db, write=False)) == 1 and not db[BEST_PRICE_TIPS].rows
    (tip,) = go(db)
    assert (tip["_id"], tip["stage"], tip["goals_from"], tip["read_at"]) == (f"{bp.VERSION}:{KEY}:{STAT}", "1d", "pinnacle", dict(bet365=NOW, unibet=NOW))
    assert tip["bet"] is None or tip["bet"]["odds"] >= (tip["bet"]["other_odds"] or 0)
    assert go(db) == [] and len(db[BEST_PRICE_TIPS].rows) == 1


def test_a_price_nobody_should_pay_is_taken_where_it_is_highest():
    (tip,) = go(world(unibet=[row(3.5, 1.75), row(4.5, 3.8)]))
    assert (tip["bet"]["book"], tip["bet"]["line"], tip["bet"]["odds"], tip["bet"]["other_odds"]) == ("unibet", 4.5, 3.8, 2.5) and "safe_ev" in tip["bet"]


def test_odds_that_are_old_apart_late_or_without_goals_are_left_alone():
    assert go(world(unibet_at=NOW - timedelta(minutes=31))) == [] and go(world(moment="late")) == [] and go(world(moment="track")) == []
    assert go(world(), at=NOW + timedelta(minutes=31)) == [] and go(world(), at=START + timedelta(minutes=1)) == []
    assert go(world(sharp=False)) == []
    (tip,) = go(world(sharp=False, own=dict(home=1.5, away=1.2)))
    assert tip["goals_from"] == "unibet" and tip["goals"] == dict(home=1.5, away=1.2)


def test_an_old_model_stops_the_decision():
    old = {**model(), "cutoff": NOW.timestamp() - 4 * 86400}
    with pytest.raises(RuntimeError):
        job.place_best_price(world(), AT, write=False, model=old, clock=lambda: AT)


def graded():
    start = NOW - timedelta(hours=5)
    def tip(key, book, side="over", other=1.8, scope="all"):
        return dict(_id=f"{bp.VERSION}:{key}:{STAT}", version=bp.VERSION, match_key=key, stat_key=STAT, stage="1d", observed_at=start - timedelta(hours=24), created_at=start - timedelta(hours=24),
                    match_start_time=start, home_team_name="A", away_team_name="B", quotes=[],
                    bet=book and dict(scope=scope, side=side, line=8.5, book=book, odds=2., other_odds=other, probability=.52, ev=.04, safe_ev=.01, expected=9., market_expected=8.8))
    db = Database({
        BEST_PRICE_TIPS: Table([tip("a", "unibet"), tip("b", "bet365", side="under", other=None), tip("c", None)]), BEST_PRICE_RESULTS: Table(),
        # The captures say total where the bets say all.
        MARKET_SNAPSHOTS: Table([dict(match_key="a", stat_key=STAT, period="ALL", scope="total", line=8.5, over_odds=1.9, under_odds=None, snapshot_time=start - timedelta(minutes=10))]),
        OTHER_BOOK_PRICES: Table([dict(match_key="b", book="bet365", moment="late", fetched_at=start - timedelta(hours=1), ladders={STAT: [row(8.5, 1.7, 2.1, scope="all")]})]),
        MATCH_RESULTS_CANONICAL: Table([dict(match_key=k, status_type="finished", home_score=1, away_score=0) for k in "abc"]),
        MATCH_STATS_CANONICAL: Table([dict(match_key=k, stat_key=STAT, period="ALL", scope=s, actual_value=v, home_value=7, away_value=3, total_value=10) for k in "abc" for s, v in (("home", 7), ("away", 3), ("all", 10))]),
    })
    settle_bet365(db, NOW, dry_run=False, source=BEST_PRICE_TIPS, target=BEST_PRICE_RESULTS)
    return db


def test_bets_are_graded_against_the_last_odds_of_their_own_bookmaker_also_for_the_whole_match():
    rows = {r["match_key"]: r for r in graded()[BEST_PRICE_RESULTS].rows}
    assert (rows["a"]["profit"], rows["a"]["closing_odds"]) == (1, 1.9) and (rows["b"]["profit"], rows["b"]["closing_odds"]) == (-1, 2.1) and rows["c"]["won"] is None


def test_the_page_gets_the_same_bets_at_both_odds():
    status, body = dispatch_get(graded(), "/api/v1/bets/best-price", {"status": ["settled"]})
    assert status == HTTPStatus.OK and body["matches"] == 3 and body["needed"] == 300 and body["counts"] == dict(pending=0, settled=2)
    assert {k: v["profit"] for k, v in body["books"].items()} == dict(unibet=1, bet365=-1)
    same = body["sameBets"]
    assert (same["best"]["profit"], same["other"]["profit"], same["best"]["won"], same["other"]["won"]) == (1, .8, 1, 1) and same["gain"] == pytest.approx(2 / 1.8 - 1)
    assert {b["matchKey"]: (b["book"], b["otherOdds"], b["safeEv"]) for b in body["bets"]} == dict(a=("unibet", 1.8, .01), b=("bet365", None, .01))
    assert dispatch_get(graded(), "/api/v1/bets/best-price", {"stat": ["totalShots"]})[1]["bets"] == [] and _cache_policy("/api/v1/bets/best-price") is not None


def test_a_bet_added_afterwards_says_so_and_shows_the_time_of_its_odds():
    db = graded()
    assert dispatch_get(db, "/api/v1/bets/best-price", {})[1]["late"] == dict(bets=0, settled=0)
    db[BEST_PRICE_TIPS].rows[0].update(placed_late=True, created_at=NOW)
    body = dispatch_get(db, "/api/v1/bets/best-price", {})[1]
    late = {b["matchKey"]: b for b in body["bets"]}
    assert body["late"] == dict(bets=1, settled=1) and late["a"]["placedLate"] is True and late["b"]["placedLate"] is False
    assert late["a"]["placedAt"].startswith((NOW - timedelta(hours=29)).strftime("%Y-%m-%dT%H:%M"))


def test_the_collections_have_indexes():
    assert {BEST_PRICE_TIPS, BEST_PRICE_RESULTS} <= {r["collection"] for r in build_core_index_plan()}
