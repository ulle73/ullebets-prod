from datetime import timedelta

import pytest

from ullebets_v2.ev_model import value_stakes as vs
from ullebets_v2.read_api.leaderboard import read_leaderboard
from ullebets_v2.storage import collections as c
from tests.v2.test_leaderboard import tip
from tests.v2.test_other_books import Database, Table


def rows(n, good, bad, start=vs.FROM):
    """Every other bet has the stake 2 and the first figure, the others the stake 1 and the second. A little noise."""
    return [dict(id=f"{i:03}", match=f"m{i:03}", start=start + timedelta(hours=i), stake=2. if i % 2 else 1., profit=(good if i % 2 else bad) + (.3 if i % 4 < 2 else -.3),
                 worth=(good if i % 2 else bad) + (.02 if i % 4 < 2 else -.02)) for i in range(n)]


def test_one_unit_for_every_ten_percent_and_never_more_than_three():
    assert [vs.stake(v) for v in (.05, .1, .2, .3, .9, 0., -.1, None)] == pytest.approx([.5, 1., 2., 3., 3., 0., 0., None])


def test_both_are_per_unit_staked_on_the_same_bets():
    found = vs.per_unit([dict(match="a", stake=2., profit=1.), dict(match="b", stake=1., profit=-1.), dict(match="c", stake=None, profit=1.), dict(match="d", stake=1., profit=None)], "profit")
    assert (found["bets"], found["staked"], found["flat"]) == (2, 3., 0.) and found["value"] == pytest.approx(1 / 3)
    assert vs.per_unit([], "profit")["flat"] is None and vs.per_unit([dict(match="a", stake=0., profit=1.)], "profit")["value"] is None
    # The same stake everywhere is flat stakes.
    same = vs.per_unit([dict(match=m, stake=3., profit=p) for m, p in (("a", 1.), ("b", -1.), ("c", .4))], "profit")
    assert same["value"] == pytest.approx(same["flat"]) and same["z"] is None


def test_bets_on_the_same_match_are_not_more_certain():
    alone = rows(40, .1, -.1)
    assert vs.per_unit([r for r in alone for _ in range(2)], "worth")["z"] == pytest.approx(vs.per_unit(alone, "worth")["z"])


def test_it_is_judged_once_on_the_first_300_from_the_start():
    assert vs.judged(rows(299, .1, -.1)) == dict(status="early", bets=299)
    good = rows(300, .1, -.1)
    assert vs.judged(good) == dict(status="better", bets=300)
    later = [{**r, "id": f"x{r['id']}", "start": r["start"] + timedelta(days=60), "worth": -r["worth"]} for r in good]
    assert vs.judged(later + good) == dict(status="better", bets=300)
    assert vs.judged(rows(300, -.1, .1))["status"] == "worse" and vs.judged(rows(300, 0., 0.))["status"] == "even"
    # Better by the last odds is not enough when the results say the opposite.
    assert vs.judged([{**r, "profit": -r["profit"]} for r in good])["status"] == "even"
    old = rows(300, .1, -.1, start=vs.FROM - timedelta(days=30))
    assert vs.judged(old)["bets"] == 0 and vs.judged([{**r, "worth": None} for r in good])["bets"] == 0


def test_the_leaderboard_shows_both_and_borrowed_bets_count_once():
    start = vs.FROM + timedelta(hours=2)
    price = [tip(k, "best_price_v1", start=start) for k in "ab"]
    locks = [tip("a", "lock_v1", start=start)]
    for t, ev in zip(price + locks, (.2, .05, .2)):
        t["bet"]["ev"] = ev
    db = Database({c.BEST_PRICE_TIPS: Table(price), c.BEST_PRICE_RESULTS: Table([dict(_id=price[0]["_id"], profit=1., closing_odds=1.6), dict(_id=price[1]["_id"], profit=-1., closing_odds=2.)]),
                   c.LOCK_TIPS: Table(locks), c.LOCK_RESULTS: Table([dict(_id=locks[0]["_id"], profit=.06, lock=dict(profit=.05), worth=-.3)])})
    body = read_leaderboard(db)
    models = {m["model"]: m["stakes"] for m in body["models"]}
    assert (models["bestPrice"]["profit"]["flat"], models["bestPrice"]["profit"]["staked"]) == (0., 2.5) and models["bestPrice"]["profit"]["value"] == pytest.approx(.6)
    assert models["bestPrice"]["worth"]["value"] == pytest.approx((2 * (2 * (1 / 1.6 - .04) - 1) + .5 * -.08) / 2.5)
    assert models["locks"]["profit"]["bets"] == 1 and body["stakes"]["all"]["profit"]["bets"] == 2
    assert body["stakes"]["verdict"] == dict(status="early", bets=2) and (body["stakes"]["per"], body["stakes"]["most"], body["stakes"]["needed"]) == (.1, 3., 300)
    assert read_leaderboard(db, safe=True)["stakes"]["verdict"] is None
