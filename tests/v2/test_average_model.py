from datetime import UTC, datetime, timedelta
import math

import pytest

pytest.importorskip("pandas")

from scripts.forward_v2 import place_count_bets
from tests.v2.test_count_bets import NOW, fixture, model as count_model, snapshot
from tests.v2.test_read_api import FakeCollection, FakeDatabase
from ullebets_v2.ev_model import average_model as am, count_bets as cb
from ullebets_v2.ev_model.count_bet_rules import AVERAGE, VERSION
from ullebets_v2.ev_model.count_math import implied_mean, over
from ullebets_v2.read_api.bet_builder import line_values

STATS = ("cornerKicks", "shotsOnGoal", "totalShots")
EVEN = [[math.log(5), .3, -.1], [math.log(4), .3, -.1]]


def average(**changes):
    stage = dict(level=dict(all=0., home=0., away=0.), weight=0., add=.07, matches=900)
    stats = {s: dict(team_spread=1.2, total_spread=1.1, team_inner=1.1, total_inner=1.05,
                     stages=dict(first={**stage, "add": None if s == "cornerKicks" else .07}, last={**stage, "add": None if s == "cornerKicks" else .07})) for s in STATS}
    match = {s: dict(none=[4., 3.], early=EVEN, late=EVEN) for s in STATS} | dict(goals=[1.5, 1.2])
    return dict(_id=f"{AVERAGE}:2026-12-26", version=AVERAGE, cutoff=NOW.timestamp() - 12 * 3600, matches=dict(m=match), stats=stats) | changes


def offer(label, kind, *outcomes):
    return dict(criterion=dict(englishLabel=label), betOfferType=dict(englishName=kind), outcomes=list(outcomes))


def payload(home, away):
    """Fair odds with a small margin from two Poisson means."""
    edge = lambda sign: sum(math.exp(-home - away) * home ** i * away ** j / math.factorial(i) / math.factorial(j)
                            for i in range(13) for j in range(13) if (i > j) - (i < j) == sign)
    three = [dict(type=t, odds=round(1000 / edge(s) / 1.05)) for t, s in (("OT_ONE", 1), ("OT_CROSS", 0), ("OT_TWO", -1))]
    totals = []
    for line in (1.5, 2.5, 3.5):
        p = over(line, home + away, 1.)
        totals.append(offer("Total Goals", "Over/Under", dict(type="OT_OVER", odds=round(1000 / p / 1.04), line=int(line * 1000)),
                            dict(type="OT_UNDER", odds=round(1000 / (1 - p) / 1.04), line=int(line * 1000))))
    return [offer("Full Time", "Match", *three), *totals, offer("Total Corners", "Over/Under", dict(type="OT_OVER", odds=1900, line=9500))]


def test_expected_goals_are_read_back_from_the_odds():
    assert am.goals_from_payload(payload(1.9, .8)) == pytest.approx((1.9, .8), rel=.02)
    broken = payload(1.9, .8)
    broken[0]["outcomes"][1]["status"] = "SUSPENDED"
    assert am.goals_from_payload(broken) is None
    assert am.goals_from_payload(payload(1.9, .8)[:1]) is None and am.goals_from_payload([]) is None and am.goals_from_payload(None) is None


def test_expected_counts_follow_the_goal_odds():
    saved = dict(none=[4., 3.], early=[[0., 1., 0.], [0., 0., 0.]], late=[[1., 0., 0.], [0., 0., 1.]])
    assert am.expected_counts(saved, None, 30) == dict(home=4., away=3., all=7.)
    assert am.expected_counts(saved, (2., 1.5), 30) == pytest.approx(dict(home=2., away=1., all=3.))
    assert am.expected_counts(saved, (2., 1.5), 12) == pytest.approx(dict(home=math.e, away=1.5, all=math.e + 1.5))


def test_fair_mean_removes_the_margin():
    rows = [dict(line=line, over=1 / (over(line, 9.4, 1.1) + .03), under=1 / (1 - over(line, 9.4, 1.1) + .03)) for line in (7.5, 8.5, 9.5, 10.5)]
    assert am.fair_mean(rows, None, 1.1) == pytest.approx(9.4, abs=.01)
    alone = [dict(line=r["line"], over=r["over"], under=None) for r in rows]
    assert am.fair_mean(alone, .03, 1.1) == pytest.approx(9.4, abs=.01) and am.fair_mean(alone, None, 1.1) is None
    assert implied_mean(9.5, over(9.5, 9.4, 1.1), 1.1) == pytest.approx(9.4)


def quote(scope="home", line=3.5, odds=2., chance=.6):
    return dict(scope=scope, line=line, over=odds, under=None, blend=chance, blend_mean=4., market_mean=3.8)


def test_the_locked_bet_rule():
    assert am.choose("cornerKicks", [quote()]) is None
    assert am.choose("totalShots", [quote(odds=1.49, chance=.9), quote(odds=4.01, chance=.9), quote(chance=.49)]) is None
    best = am.choose("shotsOnGoal", [quote(), quote("away", 4.5, 3., .5), quote("all", 9.5, 1.5, .7)])
    assert (best["scope"], best["line"], best["side"], best["ev"]) == ("away", 4.5, "over", .5)


def place(snapshots, average_model, goals=lambda match, observed: (1.5, 1.2), existing=()):
    fixtures = [fixture(start=NOW + timedelta(hours=24))]
    prices = cb.quotes(snapshots, {f["match_key"]: f["start_time"] for f in fixtures})
    return cb.average_decisions(prices, fixtures, average_model, set(existing), NOW, goals)


def test_a_capture_gives_one_decision_with_its_own_goal_odds():
    asked = []
    rows = place([snapshot(stat="shotsOnGoal", under=None, over=3.0)], average(), lambda m, at: asked.append((m, at)) or (1.5, 1.2))
    assert [(r["_id"], r["stage"]) for r in rows] == [(f"{AVERAGE}:m:shotsOnGoal:first", "first")]
    assert asked == [("m", (NOW - timedelta(minutes=1)).timestamp())] and rows[0]["goals"] == dict(home=1.5, away=1.2)
    bet = rows[0]["bet"]
    assert bet["side"] == "over" and bet["ev"] == pytest.approx(bet["probability"] * 3 - 1) and rows[0]["closing_tip"] is None
    assert place([snapshot(stat="shotsOnGoal", under=None, over=3.0)], average(), existing=[rows[0]["_id"]]) == []


def test_each_bet_is_stored_with_its_worth_if_we_are_a_quarter_wrong():
    """The same sum as cautious() in scripts/research/forward.py. It is a label: the bet itself is the one of the locked rule."""
    bet = dict(line=5.5, odds=1.63, expected=6.65, market_expected=6.04)
    mean = 6.04 * (6.65 / 6.04) ** .75
    assert am.safe_ev(bet, 1.2) == pytest.approx(over(5.5, mean, 1.2) * 1.63 - 1)
    stored = place([snapshot(stat="shotsOnGoal", under=None, over=3.0)], average())[0]["bet"]
    assert stored["safe_ev"] == pytest.approx(am.safe_ev(stored, 1.2)) and stored["safe_ev"] < stored["ev"]
    assert {k: v for k, v in stored.items() if k != "safe_ev"} == am.choose("shotsOnGoal", place([snapshot(stat="shotsOnGoal", under=None, over=3.0)], average())[0]["quotes"])


def test_matches_without_a_forecast_are_left_out_and_old_models_refused():
    assert place([snapshot()], average(matches={})) == []
    for changes in (dict(cutoff=NOW.timestamp() - 4 * 86400), dict(cutoff=NOW.timestamp() + 60), dict(version=VERSION)):
        with pytest.raises(RuntimeError):
            place([snapshot()], average(**changes))


def test_a_broken_second_model_never_stops_the_first(monkeypatch):
    start = datetime.now(UTC) + timedelta(hours=24)
    now = datetime.now(UTC)
    rows = [{**snapshot(), "snapshot_time": now - timedelta(minutes=1)}]
    monkeypatch.setattr(place_count_bets, "load", lambda db, now, keys: ([fixture(start=start)], rows, set()))
    first = count_model(cutoff=now.timestamp() - 3600)
    fine, both = place_count_bets.place(None, now, dry_run=True, model=first, average=average(cutoff=now.timestamp() - 3600), goals=lambda *_: None)
    assert fine["by_model"] == {VERSION: 1, AVERAGE: 1} and fine["average"]["error"] is None and both[1]["goals"] is None
    broken, one = place_count_bets.place(None, now, dry_run=True, model=first, average=average(cutoff=0), goals=lambda *_: None)
    assert broken["by_model"] == {VERSION: 1} and "too old" in broken["average"]["error"] and len(one) == 1


def test_the_match_page_shows_the_same_chance_as_the_bet():
    start = NOW + timedelta(hours=24)
    shot = snapshot(stat="shotsOnGoal", under=None, over=3.0)
    bet = place([shot], average())[0]["bet"]
    database = FakeDatabase({"count_models": FakeCollection([average()]), "count_tips": FakeCollection([]), "formula_observations": FakeCollection([])})
    offers = [{**shot, "offer_key": "o", "scope": "home"}]
    read = lambda db: line_values(db, dict(match_key="m", home_team_key="l:1", away_team_key="l:2"), offers, NOW, start)
    assert read(database)["o"]["average"]["overProbability"] == pytest.approx(bet["probability"])
    assert "overProbability" not in read(database)["o"]
    empty = FakeDatabase({k: FakeCollection([]) for k in ("count_models", "count_tips", "formula_observations")})
    assert read(empty) == {}
