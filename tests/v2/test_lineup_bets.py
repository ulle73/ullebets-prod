from datetime import timedelta
from http import HTTPStatus

import pytest

pytest.importorskip("pandas")

from scripts.forward_v2 import place_lineup_bets as job
from scripts.forward_v2.settle_count_bets import settle_bet365
from scripts.forward_v2.watch_closing_window import LineupBets
from tests.v2.test_average_model import average
from tests.v2.test_bet365_bets import Table as Rows
from tests.v2.test_disagreement_bets import graded_world
from tests.v2.test_other_books import NOW, Database
from ullebets_v2.ev_model import average_model as am, lineup_model as lm, lineup_training as lt
from ullebets_v2.ev_model.count_bet_rules import MODELS
from ullebets_v2.read_api.http import dispatch_get
from ullebets_v2.storage.collections import (
    COUNT_TIPS, FIXTURES_CANONICAL, LINEUP_PRICES, LINEUP_RESULTS, LINEUP_TIPS, MARKET_SNAPSHOTS, MATCH_RESULTS_CANONICAL, MATCH_STATS_CANONICAL, RAW_LINEUPS,
)
from ullebets_v2.storage.indexes import build_core_index_plan

START = NOW + timedelta(minutes=60)
HOME, AWAY = [f"h{i}" for i in range(11)], [f"a{i}" for i in range(11)]
goals = lambda match, observed: (1.5, 1.2)  # noqa: E731


class Table(Rows):
    def insert_many(self, rows, ordered):
        self.rows += rows


def payload(home=HOME, away=AWAY):
    side = lambda eleven: dict(players=[*(dict(player=dict(id=p)) for p in eleven), dict(player=dict(id="bench"), substitute=True)])  # noqa: E731
    return dict(confirmed=True, home=side(home), away=side(away))


def learned(effects=None, matches=10, **more):
    team = lambda names: dict(matches=matches, usual={p: 1. for p in names})  # noqa: E731
    return dict(_id="lineup_v1:x", version=lm.VERSION, cutoff=NOW.timestamp() - 9 * 3600, teams={"1": team(HOME), "2": team(AWAY)},
                stats={s: dict(players=effects or {}, matches=600) for s in lm.BET_STATS}, names={"h0": "Anna Mål"}, **more)


def price(stat="shotsOnGoal", at=NOW, label="LINEUP_AFTER", line=5.5, odds=2.):
    return dict(match_key="m", stat_key=stat, period="ALL", scope="home", line=line, over_odds=odds, under_odds=None, snapshot_time=at, snapshot_label=label, event_id="1")


def world(prices, eleven=HOME, seen=NOW - timedelta(seconds=2)):
    return Database({
        LINEUP_PRICES: Table(prices), LINEUP_TIPS: Table(), COUNT_TIPS: Table(),
        FIXTURES_CANONICAL: Table([dict(match_key="m", start_time=START, home_team_key="l:1", away_team_key="l:2", home_team_name="Sydney", away_team_name="Perth", league_key="l", league_name="L")]),
        RAW_LINEUPS: Table([dict(match_key="m", state="confirmed", payload=payload(eleven), first_seen_at=seen)]),
    })


def go(db, model=None, at=NOW + timedelta(seconds=30), dry_run=False):
    base = average(cutoff=NOW.timestamp() - 12 * 3600)
    return job.place(db, at, dry_run=dry_run, model=model or learned(), average=base, goals=goals, clock=lambda: at)


def test_the_usual_eleven_changes_nothing_and_a_missing_player_does():
    team = learned()["teams"]["1"]
    assert set(lm.deviations(team, HOME).values()) == {0.}
    other = [*HOME[1:], "new"]
    gap = lm.deviations(team, other)
    assert gap["h0"] == -1 and gap["new"] == 1 and lm.deviations(None, HOME) is None and lm.deviations({**team, "matches": 3}, HOME) is None
    by = lm.shift({"h0": [.04, .02]}, gap, {})
    assert by == pytest.approx(dict(home=.96, away=.98))  # own shots without the player, and what the rivals get
    assert lm.shift({"h0": [5., -5.]}, gap, {}) == dict(home=.7, away=1.4)
    assert lm.absent(team, other, {"h0": "Anna Mål"}) == ["Anna Mål"]


def test_the_stored_relations_are_multiplied_whatever_the_goal_odds_are():
    saved = average()["matches"]["m"]["totalShots"]
    by = dict(home=1.1, away=.9)
    for odds, hours in ((None, 1), ((1.5, 1.2), 1), ((1.5, 1.2), 30)):
        before, after = am.expected_counts(saved, odds, hours), am.expected_counts(lm.moved(saved, by), odds, hours)
        assert after["home"] / before["home"] == pytest.approx(1.1) and after["away"] / before["away"] == pytest.approx(.9)


def test_a_decision_is_stored_once_in_a_collection_of_its_own():
    db = world([price(), price("cornerKicks"), price(label="LINEUP_BEFORE")])
    assert go(db, dry_run=True)[0]["decisions"] == 1 and not db[LINEUP_TIPS].rows
    go(db)
    (row,) = db[LINEUP_TIPS].rows
    assert row["_id"] == "lineup_v1:m:shotsOnGoal" and row["shift"] == dict(home=1., away=1.) and row["stage"] == "30m"
    # With the usual elevens it says exactly what 218 says.
    assert row["quotes"] == row["base"]["quotes"] and row["match_start_time"] == START
    assert go(db)[0]["matches"] == 0 and len(db[LINEUP_TIPS].rows) == 1 and not db[COUNT_TIPS].rows


def test_a_line_up_moves_the_forecast_and_can_make_the_bet():
    stronger = {"new": [.3, 0.]}
    (row,) = go(world([price(line=6.5, odds=3.)], [*HOME[1:], "new"]), learned(stronger))[1]
    assert row["shift"]["home"] == pytest.approx(1.3) and row["absent"] == dict(home=["Anna Mål"], away=[])
    assert row["quotes"][0]["blend"] > row["base"]["quotes"][0]["blend"]
    if row["bet"]:
        assert row["bet"]["book"] == "unibet" and row["bet"]["side"] == "over"


def test_an_unknown_team_old_odds_or_a_started_match_give_no_bet():
    (row,) = go(world([price()]), learned(matches=3))[1]
    assert row["bet"] is None and row["reason"] == "too_few_lineups" and row["shift"] is None and row["absent"] is None
    assert go(world([price(at=NOW - timedelta(minutes=20))]))[1] == []
    assert go(world([price()], seen=NOW + timedelta(seconds=20)))[1] == []  # odds from before the line-up was seen
    late = world([price(at=START - timedelta(minutes=2))])
    assert go(late, at=START + timedelta(seconds=1))[1] == []
    with pytest.raises(RuntimeError):
        go(world([price()]), {**learned(), "cutoff": NOW.timestamp() - 9 * 86400})


def test_nothing_is_bet_until_everything_is_known():
    db = world([price(odds=3.)])
    db[RAW_LINEUPS].rows[0]["state"] = "predicted"
    assert go(db)[1] == [] and not db[LINEUP_TIPS].rows
    db[RAW_LINEUPS].rows[0]["state"] = "confirmed"
    at = NOW + timedelta(seconds=30)
    (row,) = job.place(db, at, dry_run=False, model=learned(), average=average(cutoff=NOW.timestamp() - 12 * 3600), goals=lambda match, observed: None, clock=lambda: at)[1]
    assert row["bet"] is None and row["shift"] is None and row["reason"] == "no_goal_odds"


def test_training_finds_a_player_who_matters_and_leaves_the_others_near_nothing():
    numpy = pytest.importorskip("numpy")
    rng, lineups, rows = numpy.random.default_rng(1), [], []
    squads = {t: [f"{t}{i}" for i in range(14)] for t in "ABCD"}
    for k in range(240):
        pair = rng.permutation(list("ABCD"))[:2]
        elevens = {t: list(rng.permutation(squads[t])[:11]) for t in pair}
        for home, (team, rival) in ((1, pair), (0, pair[::-1])):
            lineups.append(dict(match_key=str(k), start=k * 3600., team=team, eleven=elevens[team]))
            rows.append(dict(match_key=str(k), team=team, rival=rival, home=home, mean=12., y=rng.poisson(12 * (1.5 if "A0" in elevens[rival] else 1.))))
    teams = lt.by_team(lineups)
    effects, matches = lt.learn(rows, lt.trained_deviations(teams), 1.)
    assert matches == 240 and max(effects, key=lambda p: effects[p][1]) == "A0" and effects["A0"][1] > .05
    assert abs(numpy.mean([e[0] for e in effects.values()])) < .01
    now = lt.usual_now(teams, 240 * 3600.)
    assert sum(now["A"]["usual"].values()) == pytest.approx(11, abs=.01) and lt.usual_now(teams, 240 * 3600. + 200 * 86400) == {}
    assert lt.learn(rows, {}, 1.) == ({}, 0)


def test_a_match_without_a_result_is_never_learned_as_zero_shots(monkeypatch):
    pandas = pytest.importorskip("pandas")
    monkeypatch.setenv("RESEARCH_DATA", "data/v2/average_model")
    from scripts.forward_v2.train_lineup_model import team_rows
    f = pandas.DataFrame([dict(match_key=k, stat="totalShots", h=12., a=10.) for k in ("played", "late")])
    matches = pandas.DataFrame([dict(match_key="played", home="1", away="2", source="v2", h_totalShots_ALL=15., a_totalShots_ALL=8.),
                                dict(match_key="late", home="1", away="2", source="coming", h_totalShots_ALL=0., a_totalShots_ALL=0.)])
    assert [(r["match_key"], r["team"], r["y"], r["mean"]) for r in team_rows(f, matches, "totalShots")] == [("played", "1", 15., 12.), ("played", "2", 8., 10.)]


def test_the_bets_are_tried_again_until_stored_and_never_fail_the_watch():
    answers, calls = [RuntimeError("down"), dict(decisions=2)], []

    def run():
        calls.append(1)
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    bets = LineupBets(run=run)
    assert bets(0, NOW) == {} and not calls
    assert bets(3, NOW) == {"lineup_bet_errors": 1}
    assert bets(0, NOW + timedelta(minutes=1)) == {"lineup_decisions": 2}
    assert bets(0, NOW + timedelta(minutes=2)) == {} and len(calls) == 2
    answers.append(RuntimeError("down"))
    assert bets(1, NOW) == {"lineup_bet_errors": 1} and bets(0, NOW + timedelta(minutes=16)) == {} and len(calls) == 3


def test_the_page_compares_with_218_on_the_same_matches():
    old = graded_world()
    start = NOW - timedelta(hours=5)
    bet = dict(scope="home", side="over", line=5.5, odds=2., probability=.55, ev=.1, safe_ev=.02, expected=6.3, market_expected=5.8)
    small = dict(bet, line=7.5, odds=3.)

    def tip(key, mine, other, shift=True):
        return dict(_id=f"{lm.VERSION}:{key}:shotsOnGoal", version=lm.VERSION, match_key=key, stat_key="shotsOnGoal", stage="30m", observed_at=start - timedelta(minutes=55),
                    created_at=start - timedelta(minutes=55), match_start_time=start, home_team_name="Sydney", away_team_name="Perth", quotes=[], bet=mine and dict(mine, book="unibet"),
                    shift=dict(home=1.02, away=.99) if shift else None, absent=dict(home=["Anna Mål"], away=[]) if shift else None, base=dict(bet=other, quotes=[]))
    stats = [{**r, "stat_key": "shotsOnGoal"} for r in old[MATCH_STATS_CANONICAL].rows]
    db = Database({LINEUP_TIPS: Table([tip("a", bet, bet), tip("b", None, small), tip("c", None, small, shift=False)]), LINEUP_RESULTS: Table(), COUNT_TIPS: Table(),
                   MARKET_SNAPSHOTS: Table([dict(match_key="a", stat_key="shotsOnGoal", period="ALL", scope="home", line=5.5, over_odds=1.9, under_odds=1.9, snapshot_time=start - timedelta(minutes=10))]),
                   MATCH_RESULTS_CANONICAL: old[MATCH_RESULTS_CANONICAL], MATCH_STATS_CANONICAL: Table(stats)})
    status, before = dispatch_get(db, "/api/v1/bets/lineups", {})
    assert status == HTTPStatus.OK and before["counts"] == dict(pending=1, settled=0) and before["matches"] == 2 and before["unknown"] == 1
    assert settle_bet365(db, NOW, dry_run=False, source=LINEUP_TIPS, target=LINEUP_RESULTS) == dict(waiting=3, graded=3, bets=1, dry_run=False)
    page = dispatch_get(db, "/api/v1/bets/lineups", dict(status=["settled"]))[1]
    (row,) = page["bets"]
    assert row["profit"] == 1 and row["closingOdds"] == 1.9 and row["same218"] and row["model"] == "lineup_v1" and row["absent"]["home"] == ["Anna Mål"]
    assert row["change"] == pytest.approx(dict(home=.02, away=-.01))
    # Home had 7 shots on goal: 218 won the first bet and lost the second. The match with an unknown team counts for neither.
    assert (page["summary"]["settled"], page["with218"]["settled"], page["with218"]["won"], page["with218"]["profit"]) == (1, 2, 1, 0)
    assert dispatch_get(db, "/api/v1/bets/lineups", dict(stat=["totalShots"]))[1]["bets"] == []


def test_it_is_apart_from_the_two_models_on_the_site():
    assert lm.VERSION not in MODELS and {LINEUP_TIPS, LINEUP_RESULTS} <= {row["collection"] for row in build_core_index_plan()}
