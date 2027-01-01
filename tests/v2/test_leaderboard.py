from datetime import timedelta
from http import HTTPStatus

import pytest

from ullebets_v2.ev_model import leaderboard_rules as rules
from ullebets_v2.read_api.http import _cache_policy, dispatch_get
from ullebets_v2.read_api.leaderboard import AGREEMENT, LABELLED, SOURCES, read_leaderboard
from ullebets_v2.storage.collections import BEST_PRICE_RESULTS, BEST_PRICE_TIPS, COUNT_RESULTS, COUNT_TIPS, GOAL_RESULTS, GOAL_TIPS, LOCK_RESULTS, LOCK_TIPS
from tests.v2.test_other_books import Database, Table

START = rules.BEGIN + timedelta(hours=8)


def rows(n, worth, profit, swing=.05):
    """One bet per match. worth swings around its mean, and profit alternates between a win and a loss with the given mean."""
    return [dict(id=f"{i:03}", match=f"m{i:03}", start=START + timedelta(hours=i), profit=profit + (1 if i % 2 else -1), worth=None if worth is None else worth + (swing if i % 2 else -swing)) for i in range(n)]


def test_worth_takes_the_fee_out_of_the_last_odds():
    assert rules.worth("bet365", "shotsOnGoal", 2., 2.) == pytest.approx(-.08) and rules.worth("unibet", "totalShots", 2., None) is None
    # Beating the last odds a little is not enough.
    assert rules.worth("unibet", "shotsOnGoal", 2., 1.9) < 0 < rules.worth("unibet", "shotsOnGoal", 2., 1.6)


def test_the_limit_allows_for_every_model_read_twice():
    assert len(SOURCES) + 1 == rules.MODELS and rules.LIMIT == pytest.approx(3.101, abs=.001)


def test_the_verdict_is_read_at_100_and_300_and_not_in_between():
    assert rules.verdict(rows(99, .1, .1)) == dict(status="early", bets=None)
    assert rules.verdict(rows(100, .1, .1)) == dict(status="promising", bets=100)
    # Bets after the reading change nothing until the next one.
    later = [{**r, "worth": -.5, "profit": -1.} for r in rows(299, .1, .1)[100:]]
    assert rules.verdict(later + rows(100, .1, .1)) == dict(status="promising", bets=100)
    assert rules.verdict(rows(300, -.1, -.1)) == dict(status="drop", bets=300)


def test_both_the_worth_and_the_profit_must_agree():
    assert rules.verdict(rows(100, .1, -.1))["status"] == "even" and rules.verdict(rows(100, -.1, .1))["status"] == "even"
    assert rules.verdict(rows(100, .005, .1))["status"] == "even"
    assert rules.verdict(rows(100, None, -.6))["status"] == "drop" and rules.verdict(rows(100, None, .6))["status"] == "even"
    few = [{**r, "worth": r["worth"] if i < 49 else None} for i, r in enumerate(rows(100, .1, .1))]
    assert rules.verdict(few)["status"] == "even"


def test_bets_on_the_same_match_are_not_more_certain():
    alone, doubled = rows(50, .1, .1), [r for r in rows(50, .1, .1) for _ in range(2)]
    assert rules.measured(doubled, "worth")[2] == pytest.approx(rules.measured(alone, "worth")[2])


def test_the_careful_value_decides_the_place():
    model = lambda name, n, average, spread, settled: dict(model=name, settled=settled, since=dict(bets=n, average=average, spread=spread))  # noqa: E731
    found = rules.order([model("few", 5, .9, .1, 5), model("wild", 40, .1, .2, 40), model("steady", 200, .03, .02, 200), model("none", 0, None, None, 60)])
    assert [(m["model"], m["place"]) for m in found] == [("steady", 1), ("wild", 2), ("none", None), ("few", None)]


def tip(key, name, start=START, book="bet365", hours=24, bet=True, **more):
    return dict(_id=f"{name}:{key}:{hours}", version=name, match_key=key, stat_key="shotsOnGoal", match_start_time=start, observed_at=start - timedelta(hours=hours),
                bet=dict(book=book, odds=2., side="over", scope="all", line=8.5) if bet else None, **more)


def test_every_graded_bet_shows_but_only_those_from_the_common_start_are_judged():
    best = [tip("a", "best_price_v1"), tip("b", "best_price_v1", book="unibet"), tip("late", "best_price_v1", placed_late=True), tip("no", "best_price_v1", bet=False),
            tip("old", "best_price_v1", start=rules.BEGIN - timedelta(minutes=1))]
    count = [tip("a", "average_218", hours=h) for h in (30, 60, 2)] + [tip("a", "count_model_v1")]
    db = Database({
        BEST_PRICE_TIPS: Table(best), BEST_PRICE_RESULTS: Table([dict(_id=best[0]["_id"], profit=1., closing_odds=1.6), dict(_id=best[4]["_id"], profit=.9, closing_odds=1.25)]),
        COUNT_TIPS: Table(count), COUNT_RESULTS: Table([dict(_id=t["_id"], profit=p, closing_odds=None) for t, p in zip(count, (1., -1., 1.))]),
        LOCK_TIPS: Table([tip("a", "lock_v1"), tip("b", "lock_v1")]),
        LOCK_RESULTS: Table([dict(_id="lock_v1:a:24", profit=.06, lock=dict(profit=.05), worth=-.3), dict(_id="lock_v1:b:24", profit=-1., lock=None, worth=-.04)]),
    })
    found = {m["model"]: m for m in read_leaderboard(db)["models"]}
    price = found["bestPrice"]
    assert (price["bets"], price["settled"], price["won"], price["profit"]) == (3, 2, 2, 1.9) and price["worth"]["bets"] == 2
    assert (price["since"]["settled"], price["since"]["bets"]) == (1, 1) and price["since"]["average"] == pytest.approx(2 * (1 / 1.6 - .04) - 1)
    assert price["books"]["unibet"]["bets"] == 1 and price["books"]["unibet"]["profit"] is None and price["books"]["bet365"]["profit"] == 1.9
    # The bet made 60 hours before is the first one.
    assert (found["average_218"]["bets"], found["average_218"]["profit"], found["average_218"]["worth"]["bets"]) == (1, -1., 0) and found["count_model_v1"]["settled"] == 0
    assert price["stakes"]["profit"]["bets"] == 0  # a bet without a value has no stake
    assert found["locks"]["worth"]["average"] == pytest.approx(.005) and found["locks"]["won"] == 1
    assert found["bet365"]["bets"] == 0 and set(found) == {*SOURCES, AGREEMENT}


def test_how_far_our_odds_beat_the_last_ones_with_the_fee_still_in_them():
    tips = [tip(k, "best_price_v1") for k in "abcde"]
    last = dict(a=dict(closing_odds=1.6), b=dict(closing_odds=2.5), c=dict(closing_odds=2.), d=dict(closing_odds=None, closing_moved=dict(line=9.5, chance=.6, odds=1.56)))
    db = Database({BEST_PRICE_TIPS: Table(tips), BEST_PRICE_RESULTS: Table([dict(_id=t["_id"], profit=1., **last[t["match_key"]]) for t in tips[:4]])})
    found = {m["model"]: m for m in read_leaderboard(db)["models"]}
    close = found["bestPrice"]["close"]
    # The same odds are not beaten, a moved line has no odds to compare with, and the bet not graded yet is left out.
    assert (close["bets"], close["beat"]) == (3, 1) and close["total"] == pytest.approx(.25 - .2) and close["average"] == pytest.approx(.05 / 3)
    assert found["locks"]["close"] == dict(bets=0, beat=0, total=None, average=None)


def test_a_moved_line_counts_by_the_chance_it_leaves_ours():
    tips = [tip(k, "best_price_v1") for k in "ab"]
    db = Database({BEST_PRICE_TIPS: Table(tips), BEST_PRICE_RESULTS: Table([dict(_id=tips[0]["_id"], profit=1., closing_odds=None, closing_moved=dict(line=9.5, chance=.6, odds=1.56)),
                                                                          dict(_id=tips[1]["_id"], profit=1., closing_odds=None)])})
    worth = next(m for m in read_leaderboard(db)["models"] if m["model"] == "bestPrice")["worth"]
    assert worth["bets"] == 1 and worth["average"] == pytest.approx(.2)


def test_only_the_safer_bets_of_the_models_that_label_them():
    # The first bet on the match is a weak one, so the first safer one counts, as on the page of 218.
    count = [tip("a", "average_218", hours=60), tip("a", "average_218", hours=30), tip("a", "average_218", hours=2), tip("b", "average_218"), tip("a", "count_model_v1")]
    for t, value in zip(count, (-.01, .02, .03, -.1)):
        t["bet"]["safe_ev"] = value
    db = Database({COUNT_TIPS: Table(count), COUNT_RESULTS: Table([dict(_id=t["_id"], profit=p, closing_odds=1.8) for t, p in zip(count, (-1., 1., .5, -1., 1.))])})
    found = {m["model"]: m for m in read_leaderboard(db, safe=True)["models"]}
    assert set(found) == set(LABELLED) and all(m["verdict"] is None and m["place"] is None for m in found.values())
    assert (found["average_218"]["bets"], found["average_218"]["profit"], found["average_218"]["worth"]["bets"]) == (1, 1., 1)
    assert {m["model"]: m for m in read_leaderboard(db)["models"]}["average_218"]["profit"] == -2.
    status, body = dispatch_get(db, "/api/v1/bets/leaderboard", {"safe": ["1"]})
    assert status == HTTPStatus.OK and len(body["models"]) == len(LABELLED)


def test_one_kind_of_bet_or_one_bookmaker_at_a_time():
    best = [tip("a", "best_price_v1"), tip("b", "best_price_v1", book="unibet"), dict(tip("c", "best_price_v1"), stat_key="totalShots")]
    goals = [dict(tip("a", "goals_v1"), stat_key="goals")]
    db = Database({BEST_PRICE_TIPS: Table(best), BEST_PRICE_RESULTS: Table([dict(_id=t["_id"], profit=p, closing_odds=1.8) for t, p in zip(best, (1., -1., .5))]),
                   GOAL_TIPS: Table(goals), GOAL_RESULTS: Table([dict(_id=goals[0]["_id"], profit=-1., closing_chance=.5)])})

    def read(**choice):
        body = read_leaderboard(db, **choice)
        # Verdict and place are about all bets, and a part of them must never be read as one.
        assert all(m["verdict"] is None and m["place"] is None for m in body["models"]) and body["stakes"]["verdict"] is None
        return {m["model"]: (m["settled"], m["profit"]) for m in body["models"]}

    # Models without such bets are left out.
    assert read(stat="shotsOnGoal") == {"bestPrice": (2, 0.)} and read(stat="goals") == {"goals": (1, -1.)} and read(stat="cornerKicks") == {}
    assert read(book="unibet") == {"bestPrice": (1, -1.)} and read(book="bet365") == {"bestPrice": (2, 1.5), "goals": (1, -1.)}
    assert read(stat="shotsOnGoal", book="bet365") == {"bestPrice": (1, 1.)} and read(stat="shotsOnGoal", safe=True) == {}
    # The parts add up to the whole, which still has its verdicts.
    whole = {m["model"]: m for m in read_leaderboard(db)["models"]}
    assert (whole["bestPrice"]["settled"], whole["bestPrice"]["profit"]) == (3, .5) and whole["bestPrice"]["verdict"]["status"] == "early" and len(whole) == 26
    status, body = dispatch_get(db, "/api/v1/bets/leaderboard", {"stat": ["shotsOnGoal"], "book": ["bet365"]})
    assert status == HTTPStatus.OK and [(m["model"], m["profit"]) for m in body["models"]] == [("bestPrice", 1.)]


def test_the_page_can_ask_for_it():
    status, body = dispatch_get(Database(), "/api/v1/bets/leaderboard", {})
    assert status == HTTPStatus.OK and body["looks"] == [100, 300] and len(body["models"]) == 26 and _cache_policy("/api/v1/bets/leaderboard") is not None


def test_another_stake_counts_the_same_bets_per_unit_staked():
    tips = [tip(k, "best_price_v1", book=b) for k, b in (("a", "bet365"), ("b", "unibet"), ("c", "bet365"))]
    for t, ev in zip(tips, (.2, .1, .1)):
        t["bet"]["ev"] = ev
    db = Database({BEST_PRICE_TIPS: Table(tips), BEST_PRICE_RESULTS: Table([dict(_id=t["_id"], profit=p, closing_odds=1.6) for t, p in zip(tips, (1., -1.))])})
    status, body = dispatch_get(db, "/api/v1/bets/leaderboard", {"stakes": ["value"]})
    found = {m["model"]: m for m in body["models"]}
    price = found["bestPrice"]
    assert status == HTTPStatus.OK and set(found) == {*SOURCES, AGREEMENT}
    assert (price["bets"], price["settled"], price["won"], price["profit"]) == (3, 2, 1, 1.) and price["roi"] == pytest.approx(1 / 3) and price["staking"]["flat"] == dict(profit=0., roi=0.)
    assert (price["books"]["bet365"]["profit"], price["books"]["unibet"]["profit"]) == (2., -1.) and price["staking"]["rule"] == "value" and price["staking"]["staked"] == 3
    assert all(m["verdict"] is None and m["place"] is None for m in body["models"]) and body["stakes"]["verdict"] is None
    usual = dispatch_get(db, "/api/v1/bets/leaderboard", {})[1]["models"]
    plain = next(m for m in usual if m["model"] == "bestPrice")
    assert plain["profit"] == 0 and "staking" not in plain and plain["close"] == price["close"]
    at = [rules.worth(b, "shotsOnGoal", 2., 1.6) for b in ("bet365", "unibet")]
    assert plain["worth"]["average"] == pytest.approx(sum(at) / 2) and price["worth"]["average"] == pytest.approx((2 * at[0] + at[1]) / 3)
