from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("pandas")

from tests.v2.test_count_bets import NOW, STATS, fixture, model, snapshot
from tests.v2.test_read_api import FakeCollection, FakeDatabase
from ullebets_v2.ev_model import count_bets as cb
from ullebets_v2.ev_model import count_model as cm
from ullebets_v2.read_api import bet_builder as bb
from ullebets_v2.read_api.service import _current_offers
from ullebets_v2.storage.collections import COUNT_MODELS, FORMULA_OBSERVATIONS

FIXTURE = fixture(start=NOW + timedelta(days=1))


def offer(stat="cornerKicks", scope="total", line=9.5, over=1.9, under=1.9, period="ALL"):
    return dict(offer_key=f"{stat}|{scope}|{period}|{line}", stat_key=stat, scope=scope, period=period, line=line, over_odds=over, under_odds=under)


def values(offers, *, models=None, observations=(), now=NOW, match=FIXTURE):
    database = FakeDatabase({COUNT_MODELS: FakeCollection([model()] if models is None else models), FORMULA_OBSERVATIONS: FakeCollection(observations)})
    return bb.line_values(database, match, offers, now, match["start_time"])


@pytest.mark.parametrize("spread", [1.0, 1.0115, 1.18, 1.76, 20])
def test_same_chance_and_mean_as_the_trained_model(spread):
    for mean in (.7, 4.2, 11, 27.5):
        for line in (.5, 3.5, 12.5, 30.5):
            assert bb.over(line, mean, spread) == pytest.approx(cm.over(line, mean, spread), abs=1e-9)
        chance = bb.over(9.5, mean, spread)
        if 1e-6 < chance < 1 - 1e-6:
            assert bb.implied_mean(9.5, chance, spread) == pytest.approx(mean, rel=1e-6)


def test_same_value_as_the_stored_paper_bets():
    lines = [(s, scope, line, 1.9, 1.95) for s in STATS for scope, line in (("home", 4.5), ("away", 3.5), ("total", 8.5))]
    saved = model()
    for s in STATS:
        saved["stats"][s].update(teams={"1": [.2, -.1, 20], "2": [.05, .15, 20]}, beta=[.01, .6, .3, .2], level=1.04, team_spread=1.5, total_spread=1.2)
        for stage in saved["stats"][s]["stages"].values():
            stage["blend"] = [.02, -.03, .01, .25]
    snapshots = [snapshot(1, scope, line, o, u, s) for s, scope, line, o, u in lines]
    prices = cb.quotes(snapshots, {"m": FIXTURE["start_time"]})
    expected = cb.forecasts(prices, cb.team_means(saved, cb.fixture_frame([FIXTURE], saved)), saved, "first")
    result = values([offer(s, scope, line, o, u) for s, scope, line, o, u in lines], models=[saved])
    assert len(expected) == 9
    for row in expected.itertuples():
        got = result[f"{row.stat}|{'total' if row.scope == 'all' else row.scope}|ALL|{row.line}"]
        assert got["valueModel"] == "count"
        assert got["expected"] == pytest.approx(row.blend_mean, rel=1e-6)
        assert (got["overEv"], got["underEv"]) == pytest.approx((row.ev_over, row.ev_under), abs=1e-6)


def test_every_line_and_both_halves_get_a_value():
    ladder = [offer(line=line, over=o, under=u) for line, o, u in ((7.5, 1.3, 3.3), (9.5, 1.9, 1.9), (11.5, 3.1, 1.35))]
    halves = [offer(line=4.5, period=p) for p in ("1ST", "2ND")]
    result = values([*ladder, *halves])
    chances = [result[r["offer_key"]]["overProbability"] for r in ladder]
    assert len(result) == 5 and chances == sorted(chances, reverse=True)
    assert result[halves[0]["offer_key"]]["expected"] < result[halves[1]["offer_key"]]["expected"]


def test_missing_under_gives_no_under_value():
    got = values([offer("totalShots", "home", 11.5, 1.9, None)])["totalShots|home|ALL|11.5"]
    assert got["overEv"] is not None and got["underEv"] is None and got["underProbability"] is None


def observation(formula, chance, *, minutes=-60, stat="yellowCards", side="over"):
    return dict(match_key="m", formula_id=formula, stat_key=stat, offer_key=f"{stat}|total|ALL|3.5", direction=side,
                predicted_win_probability=chance, odds_snapshot_time=NOW + timedelta(minutes=minutes), valid_for_comparison=True)


def test_cards_use_the_latest_old_formula_before_kickoff():
    rows = [observation("js:evPctOptaPlusBase", .4), observation("js:evPctOptaPlusBase", .5, minutes=-10),
            observation("js:evPctOptaPlusBase", .9, minutes=60 * 48), observation("js:evPct", .8)]
    got = values([offer("yellowCards", line=3.5, over=1.8, under=2.0)], observations=rows)["yellowCards|total|ALL|3.5"]
    assert got["valueModel"] == "formula" and got["overEv"] == pytest.approx(-.1) and got["underEv"] is None


@pytest.mark.parametrize("models", [[], [model(cutoff=NOW.timestamp() + 60)], [model(cutoff=NOW.timestamp() - 4 * 86400)]])
def test_no_value_without_a_current_model(models):
    assert values([offer()], models=models) == {}


def test_a_finished_match_never_uses_a_later_model():
    played = fixture(start=NOW - timedelta(days=1))
    assert values([offer()], match=played) == {}


def test_unknown_team_or_broken_ladder_gives_no_value():
    assert values([offer()], match={**FIXTURE, "home_team_key": "l:99"}) == {}
    assert values([offer(line=9.5, over=1.9), offer(line=10.5, over=1.5)]) == {}


def test_withdrawn_lines_are_left_out():
    current = [{**offer(line=line), "updated_at": NOW - timedelta(minutes=age)} for line, age in ((9.5, 0), (10.5, 4))]
    withdrawn = {**offer(line=8.5), "updated_at": NOW - timedelta(days=1)}
    assert _current_offers([withdrawn, *current]) == current
    assert _current_offers([offer()]) == [offer()]
    assert _current_offers([]) == []
