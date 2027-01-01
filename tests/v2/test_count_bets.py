from copy import deepcopy
from datetime import UTC, datetime, timedelta
from http import HTTPStatus
import json
import math
from types import SimpleNamespace

import pytest

pytest.importorskip("pandas")

from scripts.forward_v2 import settle_count_bets, watch_closing_window
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.ev_model import count_bets as cb
from ullebets_v2.ev_model.count_bet_rules import AVERAGE, VERSION, closing_odds, final_decisions, grade, window
from ullebets_v2.read_api.count_bets import _summary, read_count_bets
from ullebets_v2.read_api.http import dispatch_get
from ullebets_v2.read_api.service import read_schedule
from ullebets_v2.storage.collections import COUNT_TIPS, FIXTURES_CANONICAL
from tests.v2.test_read_api import FakeCollection, FakeDatabase

NOW = datetime(2026, 12, 26, 12, tzinfo=UTC)
STATS = ("cornerKicks", "shotsOnGoal", "totalShots")


def model(**changes):
    stats = {s: dict(base=[1.5, 0.1], leagues={"other": [0, 0]}, teams={"1": [0.2, 0.0, 20], "2": [0.0, 0.0, 20]}, beta=[0, 1, 0, 0], level=1.0,
                     team_spread=20, total_spread=20, matches=500,
                     stages={k: dict(control=[0, 0, 0, 0], blend=[0, 0, 0, 0.5], matches=300) for k in ("first", "last")}) for s in STATS}
    return dict(_id=f"{VERSION}:2026-12-26", version=VERSION, cutoff=NOW.timestamp() - 12 * 3600, support={}, known=[], stats=stats) | changes


def fixture(key="m", start=NOW + timedelta(minutes=28)):
    return dict(match_key=key, start_time=start, home_team_key="l:1", away_team_key="l:2", home_team_name="A", away_team_name="B", league_name="L")


def snapshot(minutes_ago=1, scope="home", line=3.5, over=2.0, under=1.8, stat="cornerKicks", key="m"):
    return dict(match_key=key, event_id="1", snapshot_key=f"{stat}{scope}{line}{minutes_ago}", stat_key=stat, period="ALL", scope=scope, line=line,
                over_odds=over, under_odds=under, snapshot_time=NOW - timedelta(minutes=minutes_ago), invalid_for_model=False)


def run(snapshots, fixtures=None, existing=frozenset(), **changes):
    fixtures = fixtures or [fixture()]
    prices = cb.quotes(snapshots, {f["match_key"]: f["start_time"] for f in fixtures})
    return cb.decisions(prices, fixtures, model(**changes), set(existing), NOW)


def test_first_and_last_are_separate_and_never_repeated():
    rows = run([snapshot()])
    assert [r["stage"] for r in rows] == ["first", "last"]
    assert run([snapshot()], existing={r["_id"] for r in rows}) == []
    # The first price was taken long ago, so only the new one can be played.
    assert [r["stage"] for r in run([snapshot(300), snapshot(1)])] == ["last"]


def test_a_placed_bet_stands_whatever_the_odds_do_afterwards():
    early = next(r for r in run([snapshot(1, over=9.0)]) if r["stage"] == "last")
    later = lambda minutes, bet: {**early, "_id": f"{early['_id']}{minutes}", "observed_at": early["observed_at"] + timedelta(minutes=minutes), "bet": bet}
    assert early["bet"]
    # The value is gone, or another line is better. The bet that was placed still counts.
    assert final_decisions([later(10, None), later(5, {**early["bet"], "line": 9.5}), early]) == [early]
    # Without a bet the later capture can still give one.
    first_bet = later(5, early["bet"])
    assert final_decisions([{**early, "bet": None}, first_bet, later(10, None)]) == [first_bet]
    assert final_decisions([{**early, "bet": None}, later(5, None)]) == [later(5, None)]


def test_the_two_models_never_replace_each_other():
    tips = run([snapshot(1)])
    assert len(final_decisions(tips + [{**t, "version": AVERAGE} for t in tips])) == 2 * len(tips)


def test_every_time_window_is_played_once():
    names = [window(h * 60) for h in (83, 60, 59, 35, 20, 10, 6, 1.05)] + [window(m) for m in (40, 30.5, 10)]
    assert names == ["3d", "2d", "2d", "1d", "1d", "12h", "2h", "2h", "30m", "last", "last"]
    match = [fixture(start=NOW + timedelta(hours=24))]
    # First price 83 hours before kickoff. The next capture is a day before.
    rows = run([snapshot(59 * 60), snapshot(1)], match)
    assert [r["stage"] for r in rows] == ["1d"]
    # Another capture in the same window never changes or repeats the bet.
    assert run([snapshot(59 * 60), snapshot(20), snapshot(1)], match, existing={rows[0]["_id"]}) == []
    assert [r["observed_at"] for r in run([snapshot(59 * 60), snapshot(20), snapshot(1)], match)] == [NOW - timedelta(minutes=20)]
    # The first price stands for its own window, and an old capture is never played afterwards.
    assert [r["stage"] for r in run([snapshot(60), snapshot(1)], match)] == ["first"]
    assert run([snapshot(59 * 60), snapshot(4 * 60)], match) == []
    # Early bets use the correction for early prices, the same as the match page.
    first = run([snapshot(1)], match)[0]
    assert first["stage"] == "first" and first["bet"] == rows[0]["bet"]


def test_no_decision_after_kickoff_or_too_close():
    assert run([snapshot()], [fixture(start=NOW - timedelta(seconds=1))]) == []
    assert run([snapshot(0)], [fixture(start=NOW + timedelta(minutes=4))]) == []


@pytest.mark.parametrize("age", [-3600, 4 * 86400])
def test_an_old_or_future_model_is_refused(age):
    with pytest.raises(RuntimeError):
        run([snapshot()], cutoff=NOW.timestamp() - age)


def test_bet_is_the_best_positive_value_and_no_bet_is_stored():
    rows = run([snapshot(over=9.0, under=1.01), snapshot(scope="away", over=1.5, under=2.4)])
    bet, quotes = rows[0]["bet"], rows[0]["quotes"]
    values = {(q["scope"], side): chance * odds - 1 for q in quotes
              for side, chance, odds in (("over", q["blend"], q["over"]), ("under", 1 - q["blend"], q["under"]))}
    assert len(values) == 4 and bet["ev"] > 0
    assert values[bet["scope"], bet["side"]] == max(values.values()) == pytest.approx(bet["ev"])
    nothing = run([snapshot(over=1.05, under=1.05)])
    assert nothing and all(r["bet"] is None for r in nothing)


def test_teams_with_too_few_matches_get_no_bet():
    young = model()["stats"]
    young["cornerKicks"]["teams"]["2"][2] = 3
    rows = run([snapshot(over=9.0)], stats=young)
    assert rows and all(r["bet"] is None and r["reason"] for r in rows)


def test_shots_have_no_under_side():
    rows = run([snapshot(stat="totalShots", under=None, over=1.05)])
    assert rows and all(r["bet"] is None for r in rows)


def test_league_follows_the_training_archive():
    support = {"1": ["pl"], "2": ["pl"], "3": ["sa"]}
    assert cb.league_name("1", "2", support, {"1"}) == "pl"
    assert cb.league_name("1", "3", support, {"1"}) == "cup"
    assert cb.league_name("8", "9", support, {"1"}) == "other"


def test_grading():
    bet = dict(line=9.5, side="over", odds=1.9)
    assert grade(bet, 10) == dict(actual=10, won=True, profit=0.9)
    assert grade({**bet, "side": "under"}, 10)["profit"] == -1
    with pytest.raises(ValueError):
        grade({**bet, "line": 10}, 10)


def test_closing_price_is_the_last_one_of_the_same_bet():
    tip = next(t for t in run([snapshot(over=9.0)]) if t["stage"] == "first")
    same = {**snapshot(scope=tip["bet"]["scope"]), "line": tip["bet"]["line"]}
    start = tip["match_start_time"]
    rows = [{**same, f"{tip['bet']['side']}_odds": odds, "snapshot_time": start - timedelta(minutes=m)} for m, odds in ((25, 7.0), (10, 6.0), (2, 5.0), (90, 8.0))]
    never = lambda row: False
    assert closing_odds(tip, rows, never) == 6.0
    assert closing_odds(tip, [{**r, "line": 9.5} for r in rows], never) is None
    assert closing_odds(tip, rows, lambda row: True) is None
    assert closing_odds({**tip, "stage": "last"}, rows, never) is None


MOVE = dict(features=["signal", "gap_total", "hours", "tilt"], mean=[0, 0, 0, 0], scale=[1, 1, 1, 1], beta=[0, 0, 0, .2, 0, 0, 0], matches=300)


def closing_tips(start=NOW + timedelta(hours=24), stat="cornerKicks", move=MOVE, **price):
    return run([snapshot(stat=stat, **price)], [fixture(start=start)], closing={stat: move})


def test_closing_tip_is_the_side_expected_to_shorten():
    for over, under, side in ((1.8, 2.0, "under"), (6.0, 1.1, "over")):
        tip = closing_tips(line=2.5, over=over, under=under)[0]
        ours, theirs = (tip["quotes"][0][k] for k in ("mean", "market_mean"))
        # The price is expected to move towards our count, whatever the expected value.
        assert tip["stage"] == "first" and tip["closing_tip"]["side"] == side == ("over" if ours > theirs else "under")
        assert tip["closing_tip"]["odds"] == (over if side == "over" else under)
        assert tip["closing_tip"]["move"] == pytest.approx(.2 * math.log(ours / theirs))
    # Shots have no under, so an expected lower count gives no tip.
    assert closing_tips(stat="totalShots", under=None, line=2.5, move={**MOVE, "beta": [-9, -9, -9, 0, 0, 0, 0]})[0]["closing_tip"] is None


def test_closing_tip_needs_a_first_price_an_hour_before_and_a_trained_model():
    assert all(t["closing_tip"] is None for t in closing_tips(start=NOW + timedelta(minutes=50)))
    assert all(t["closing_tip"] is None for t in run([snapshot()], [fixture(start=NOW + timedelta(hours=24))]))
    later = run([snapshot(59 * 60), snapshot(1)], [fixture(start=NOW + timedelta(hours=24))], closing={"cornerKicks": MOVE})
    assert [(t["stage"], t["closing_tip"]) for t in later] == [("1d", None)]


@pytest.mark.parametrize(("closing", "status"), [(1.6, "beat"), (1.8, "same"), (1.9, "worse"), (None, "missing")])
def test_closing_tips_are_compared_with_the_last_price(closing, status):
    tips = closing_tips(line=2.5, over=1.8, under=2.0, move={**MOVE, "beta": [.1, .1, .1, 0, 0, 0, 0]})
    start = tips[0]["match_start_time"]
    last = [{**snapshot(line=2.5), "over_odds": closing, "snapshot_time": start - timedelta(minutes=10)}] if closing else []
    result, stats = played()
    graded = settle_count_bets.results(tips, result, stats, start + timedelta(hours=4), last)
    read = lambda rows, **k: read_count_bets(dict(count_tips=Collection(tips), count_models=Collection(), count_results=Collection(rows), count_proofs=Collection()), **k)["closing"]
    assert [t["status"] for t in read([], now=NOW)["tips"]] == ["open"]
    assert [t["status"] for t in read([], now=start + timedelta(hours=1))["tips"]] == ["waiting"]
    body = read(graded, now=start + timedelta(hours=5))
    corners = next(s for s in body["stats"] if s["stat"] == "cornerKicks")
    assert body["tips"][0]["status"] == status and corners[status] == 1 and corners["pending"] == 0
    assert corners["gain"] == (pytest.approx(1.8 / closing - 1) if closing else None) and corners["roi"] == pytest.approx(.8)
    assert read(graded, stat="totalShots", now=NOW)["tips"] == []


def test_many_waiting_closing_tips_do_not_push_the_graded_ones_out():
    from ullebets_v2.read_api.count_bets import MAX_CLOSING, _closing
    waiting = MAX_CLOSING + 5
    tip = lambda i, start: dict(_id=f"t{i:04}", match_key=f"m{i}", home_team_name="H", away_team_name="A", match_start_time=start, observed_at=start - timedelta(days=3),  # noqa: E731
                                stat_key="cornerKicks", closing_tip=dict(scope="all", side="over", line=9.5, odds=1.9))
    tips = [tip(i, NOW + timedelta(hours=1)) for i in range(waiting)] + [tip(9000 + i, NOW - timedelta(days=1)) for i in range(3)]
    body = _closing(tips, {f"t{9000 + i}": dict(closing_tip=dict(closing_odds=1.8, profit=.9)) for i in range(3)}, None, NOW)
    assert [t["status"] for t in body["tips"]] == ["open"] * MAX_CLOSING + ["beat"] * 3
    assert next(s for s in body["stats"] if s["stat"] == "cornerKicks")["pending"] == waiting


def test_the_closing_curve_adds_up_every_compared_tip_of_the_chosen_kind():
    from ullebets_v2.read_api.count_bets import MAX_CLOSING, _closing
    tip = lambda i, stat="cornerKicks": dict(_id=f"t{i:04}", match_key=f"m{i}", home_team_name="H", away_team_name="A", match_start_time=NOW - timedelta(days=30, minutes=-i),  # noqa: E731
                                             observed_at=NOW - timedelta(days=33), stat_key=stat, closing_tip=dict(scope="all", side="over", line=9.5, odds=2.))
    result = lambda closing: dict(closing_tip=dict(closing_odds=closing, profit=1.))  # noqa: E731
    tips = [tip(2), tip(0), tip(1, "totalShots"), tip(3)]
    results = {"t0000": result(1.6), "t0001": result(2.5), "t0002": result(None), "t0003": result(2.5)}
    # Oldest first, and a line that was taken away has nothing to be compared with.
    assert [p["total"] for p in _closing(tips, results, None, NOW)["curve"]["points"]] == [.25, .05, -.15]
    assert [p["total"] for p in _closing(tips, results, "cornerKicks", NOW)["curve"]["points"]] == [.25, .05] and _closing(tips, results, "cornerKicks", NOW)["curve"]["stat"] == "cornerKicks"
    assert _closing(tips, results, "shotsOnGoal", NOW)["curve"]["points"] == []
    # The list is cut, the curve is not.
    many = [tip(i) for i in range(MAX_CLOSING + 5)]
    body = _closing(many, {t["_id"]: result(1.6) for t in many}, None, NOW)
    assert len(body["tips"]) == MAX_CLOSING and len(body["curve"]["points"]) == MAX_CLOSING + 5 and body["curve"]["points"][-1]["total"] == pytest.approx(.25 * (MAX_CLOSING + 5))


def played(home=6, away=4, total=10, status="finished"):
    result = [dict(match_key="m", status_type=status, home_score=1, away_score=0)]
    stats = [dict(match_key="m", stat_key="cornerKicks", period="ALL", scope=s, actual_value=v, home_value=home, away_value=away)
             for s, v in (("home", home), ("away", away), ("all", total))]
    return result, stats


def test_settlement_waits_for_a_complete_result():
    tips = run([snapshot(over=9.0)])
    result, stats = played()
    graded = settle_count_bets.results(tips, result, stats, NOW)
    assert {g["actual"] for g in graded} == {6} and all(g["won"] and g["profit"] == 8 for g in graded)
    assert settle_count_bets.results(tips, [], stats, NOW) == []
    assert settle_count_bets.results(tips, result, stats[:1], NOW) == []
    result, stats = played(total=11)
    assert settle_count_bets.results(tips, result, stats, NOW) == []


class Collection(list):
    def find(self, query, projection=None):
        return deepcopy([r for r in self if r["version"] in query["version"]["$in"]])

    def find_one(self, query, projection=None, sort=None):
        return max((r for r in self if r["_id"] >= query["_id"]["$gte"] and r["_id"] < query["_id"]["$lt"]), key=lambda r: r["_id"], default=None)


def database(graded=True):
    tips = run([snapshot(over=9.0)])
    result, stats = played()
    return dict(count_tips=Collection(tips), count_models=Collection([{**model(), "fitted_at": NOW}]),
                count_results=Collection(settle_count_bets.results(tips, result, stats, NOW) if graded else []), count_proofs=Collection())


def test_read_api_shows_the_bet_before_and_after_grading():
    before = {s: read_count_bets(database(False), stage=s, now=NOW) for s in ("first", "last")}
    assert all(b["counts"] == {"pending": 1, "settled": 0} for b in before.values())
    # The other model has its own list.
    other = database(False)
    assert read_count_bets(other, model=AVERAGE, now=NOW)["bets"] == [] and read_count_bets(other, model="nonsense", now=NOW)["bets"]
    after = read_count_bets(database(), stage="last", status="settled", now=NOW + timedelta(hours=5))
    assert [(b["status"], b["actual"], b["profit"]) for b in after["bets"]] == [("won", 6, 8)]
    # First and last are never added together in the model table.
    assert [(c["stage"], c["settled"]) for c in after["cells"] if c["stat"] == "cornerKicks" and c["bets"]] == [("first", 1), ("last", 1)]
    assert after["curve"][-1]["profit"] == 8 and after["summary"]["closed"] == 0 and after["bets"][0]["homeTeamKey"] == "l:1"
    assert after["cells"][0]["weight"] == 0.5 and after["summary"]["low"] is None
    status, body = dispatch_get(database(), "/api/v1/bets", {"status": ["settled"]})
    assert status == HTTPStatus.OK and len(body["bets"]) == 1


def test_models_are_compared_only_on_prices_both_have_judged():
    db = database()
    twins = [{**t, "_id": "218" + t["_id"], "version": AVERAGE} for t in db["count_tips"] if t["stage"] == "last"]
    twins.append({**twins[0], "_id": "alone", "match_key": "other"})
    results = [{**r, "_id": "218" + r["_id"], "version": AVERAGE} for r in db["count_results"]]
    db = dict(db, count_tips=Collection(db["count_tips"] + twins), count_results=Collection(db["count_results"] + results))
    body = read_count_bets(db, now=NOW + timedelta(hours=5))
    assert (body["comparison"]["matches"], body["comparison"]["prices"]) == (1, 1)
    assert [(m["model"], m["bets"], m["settled"]) for m in body["comparison"]["models"]] == [(VERSION, 1, 1), (AVERAGE, 1, 1)]
    assert {b["model"] for b in body["bets"]} == {VERSION} and {b["model"] for b in read_count_bets(db, model="all", now=NOW)["bets"]} == {VERSION, AVERAGE}


def test_the_latest_proof_is_served():
    part = dict(matches=3, amount=1.5, highest=2.)
    row = lambda day, amount: dict(_id=f"{AVERAGE}:2026-12-{day}", measured_at=NOW, begin=NOW, limit=20., results=dict(part, amount=amount), move=dict(part, towards=.6, alarm=7., alarm_limit=6.))
    read = lambda *rows: read_count_bets(dict(database(), count_proofs=Collection(rows)), now=NOW)["proof"]
    assert read() is None
    latest = read(row(27, 1.1), row(28, 1.5))
    assert latest["results"] == part and latest["limit"] == 20
    assert latest["move"] == {**part, "alarm": True}


def test_bets_of_218_are_labelled_and_counted_apart():
    tip = {**run([snapshot(over=9.0)])[-1], "version": AVERAGE, "stat_key": "shotsOnGoal"}
    bet = dict(scope="home", side="over", line=5.5, odds=1.63, probability=over(5.5, 6.65, 1.2), ev=.04, expected=6.65, market_expected=6.04)
    tips = [{**tip, "_id": "old", "bet": bet}, {**tip, "_id": "weak", "match_key": "n", "bet": {**bet, "safe_ev": -.01}}, {**tip, "_id": "safe", "match_key": "o", "bet": {**bet, "safe_ev": .02}}]
    graded = [dict(_id="weak", version=AVERAGE, won=False, actual=3, profit=-1)]
    body = read_count_bets(dict(database(False), count_tips=Collection(tips), count_results=Collection(graded)), model=AVERAGE, now=NOW)
    shown = {b["id"]: b["safeEv"] for b in body["bets"]}
    # A bet stored before the label existed gets the same number from its own chance.
    assert shown == {"old": pytest.approx(over(5.5, 6.04 * (6.65 / 6.04) ** .75, 1.2) * 1.63 - 1, abs=1e-3), "weak": -.01, "safe": .02}
    assert {k: (v["bets"], v["settled"], v["profit"]) for k, v in body["strength"].items()} == {"safe": (1 + (shown["old"] > 0), 0, None), "weak": (1 + (shown["old"] <= 0), 1, -1)}
    assert all(b["safeEv"] is None for b in read_count_bets(database(False), now=NOW)["bets"])


def test_bets_of_one_match_are_all_returned_together():
    db = database()
    assert [b["stage"] for b in read_count_bets(db, match_key="m", now=NOW)["bets"]] == ["last"]
    assert read_count_bets(db, match_key="other", now=NOW)["bets"] == []


def test_bets_are_split_by_time():
    first, last = run([snapshot(over=9.0)])
    start = first["match_start_time"]
    early = {**first, "observed_at": start - timedelta(hours=83)}
    later = {**first, "_id": "2h", "stage": "2h", "observed_at": start - timedelta(hours=2)}
    body = lambda tips, stage=None: read_count_bets(dict(database(False), count_tips=Collection(tips)), stage=stage, now=NOW)
    assert [(b["stage"], b["window"]) for b in body([early, later, last])["bets"]] == [("first", "3d"), ("2h", "2h"), ("last", "last")]
    assert [len(body([early, later, last], s)["bets"]) for s in ("first", "3d", "2d", "2h", "last")] == [1, 1, 0, 1, 1]
    # A first price in the last window is the same capture as the last price.
    assert [b["stage"] for b in body([first, last])["bets"]] == ["last"] and len(body([first, last], "last")["bets"]) == 1


def test_the_same_bet_at_several_times_can_be_counted_once():
    first, last = run([snapshot(over=9.0)])
    start = first["match_start_time"]
    base = {**last, "version": AVERAGE, "stat_key": "shotsOnGoal"}
    bet = {**base["bet"], "side": "over", "line": 5.5, "odds": 2.85, "safe_ev": -.01}
    early = {**base, "_id": "early", "stage": "first", "observed_at": start - timedelta(hours=5), "bet": bet}
    later = {**base, "_id": "later", "stage": "30m", "observed_at": start - timedelta(minutes=35), "bet": {**bet, "line": 6.5, "odds": 2.8, "safe_ev": .02}}
    late = {**base, "_id": "late", "observed_at": start - timedelta(minutes=10), "bet": {**bet, "safe_ev": .01}}
    other = {**late, "_id": "other", "stat_key": "totalShots"}
    tips = [late, other, later, early]
    graded = [dict(_id=t["_id"], version=AVERAGE, won=False, actual=3, profit=-1) for t in tips]
    db = dict(database(False), count_tips=Collection(tips), count_results=Collection(graded))
    read = lambda **k: read_count_bets(db, model=AVERAGE, now=NOW + timedelta(hours=5), **k)
    ids = lambda body: {b["id"] for b in body["bets"]}
    assert ids(read()) == {"early", "later", "late", "other"} and read()["summary"]["profit"] == -4
    once = read(once=True)
    assert ids(once) == {"early", "other"} and once["summary"]["profit"] == -2 and once["counts"] == {"pending": 0, "settled": 2} and once["curve"][-1]["profit"] == -2
    # Whoever follows the safer ones only makes the first bet that was safer.
    assert ids(read(safe=True)) == {"later", "late", "other"} and ids(read(safe=True, once=True)) == {"later", "other"}
    # The numbers beside the times follow the label but still count every time.
    assert sum(c["bets"] for c in read(safe=True)["cells"]) == sum(c["bets"] for c in read(safe=True, once=True)["cells"]) == 3
    assert {k: v["bets"] for k, v in read(safe=True, once=True)["strength"].items()} == {"safe": 3, "weak": 1}
    assert ids(dispatch_get(db, "/api/v1/bets", {"model": [AVERAGE], "safe": ["1"], "once": ["1"]})[1]) == {"later", "other"}
    assert read_count_bets(database(False), safe=True, now=NOW)["bets"] == []


def test_interval_counts_matches_and_not_bets():
    bet = lambda match, profit: dict(matchKey=match, profit=profit, odds=2, ev=.1, closingOdds=None, status="won" if profit > 0 else "lost")
    single = [bet(str(i), 1 if i % 2 else -1) for i in range(40)]
    assert _summary(single)["high"] == pytest.approx(1.96 * (40 / 39) ** .5 / 40 ** .5)
    assert _summary(single * 4)["high"] == pytest.approx(_summary(single)["high"])
    assert _summary([bet("a", 1)] * 40)["high"] is None


def test_schedule_counts_each_bet_once():
    first, last = (next(t for t in run([snapshot(over=9.0)]) if t["stage"] == s) for s in ("first", "last"))
    first = {**first, "observed_at": first["match_start_time"] - timedelta(hours=83)}
    earlier = {**last, "_id": "earlier", "observed_at": last["observed_at"] - timedelta(minutes=10)}
    rows = {FIXTURES_CANONICAL: [fixture(), fixture("empty")], COUNT_TIPS: [first, last, earlier, {**first, "version": VERSION if first["version"] == AVERAGE else AVERAGE}, {**first, "stat_key": "other"}, {**first, "version": "old", "stat_key": "x"}]}
    body = read_schedule(FakeDatabase({k: FakeCollection(v) for k, v in rows.items()}), now=NOW)
    assert [(m["matchKey"], m["bets"]) for m in body["matches"]] == [("m", 2), ("empty", 0)]


def test_empty_database_is_a_valid_page():
    empty = dict(count_tips=Collection(), count_models=Collection(), count_results=Collection(), count_proofs=Collection())
    body = read_count_bets(empty, now=NOW)
    assert body["bets"] == [] and body["model"] is None and len(body["cells"]) == 24


def test_closing_watch_places_bets_only_after_a_capture(monkeypatch, tmp_path):
    calls = []

    def fake(command, **_):
        calls.append(command)
        return SimpleNamespace(returncode=0, stdout=json.dumps({"bets": 1}), stderr="")

    monkeypatch.setattr(watch_closing_window.subprocess, "run", fake)
    monkeypatch.setattr(watch_closing_window, "_captured_match_keys", lambda summary: ["m"])
    assert watch_closing_window.place_count_bets(repo_root=tmp_path, capture_summary={"market_snapshots": 0}) == {"status": "skipped"}
    assert watch_closing_window.place_count_bets(repo_root=tmp_path, capture_summary={"market_snapshots": 3}) == {"bets": 1}
    assert len(calls) == 1 and calls[0][-2:] == ["--match-key", "m"]


def test_the_last_odds_are_split_into_better_about_the_same_equal_and_worse():
    from ullebets_v2.read_api.count_bets import _curve
    rows = [dict(id=str(i), matchKey=str(i), startTime=f"2026-12-{i + 1:02}", status="won", profit=1., ev=.1, odds=2.5, closingOdds=last) for i, last in enumerate((2., 2.55, 2.45, 2.5, 2.75, None))]
    said = _summary(rows)
    assert said["closeSplit"] == {"better": 1, "near": 2, "same": 1, "worse": 1} and said["closed"] == 5 and said["beatClose"] == 2
    running = [p["closing"] for p in _curve(rows)]
    assert running[0] == .25 and running[-1] == running[-2] == pytest.approx(said["closeGain"] * 5, abs=.01)  # one without last odds adds nothing
