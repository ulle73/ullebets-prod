from datetime import UTC, datetime

import pytest

from ullebets_v2.enrichment.backfill import build_canonical_match_enrichment_from_raw
from ullebets_v2.matchup_evaluation.results import build_matchup_result_docs
from ullebets_v2.settlement.cards import CARD_RULE_FROM, add_zero_stats, attach_booked_cards, bookmaker_stats, count_cards
from ullebets_v2.settlement.service import run_forward_bet_settlement, run_model_snapshot_settlement

NOW = datetime(2026, 12, 27, tzinfo=UTC)
BEFORE = "2026-12-25"


def card(kind, player=1, minute=30, home=True, **extra):
    return {"incidentType": "card", "incidentClass": kind, "player": {"id": player}, "time": minute,
            "isHome": home, "rescinded": False, **extra}


def sub(player_in, player_out, minute):
    return {"incidentType": "substitution", "playerIn": {"id": player_in}, "playerOut": {"id": player_out},
            "time": minute, "addedTime": 999, "isHome": True}


@pytest.mark.parametrize(("incidents", "booked"), [
    ([card("yellow")], 1),
    ([card("red")], 2),
    ([card("yellow"), card("red", minute=60)], 3),
    ([card("yellow"), card("yellowRed", minute=60)], 3),
    ([card("yellow"), card("yellow", 2), card("red", 3)], 4),
    ([card("yellow", rescinded=True)], 0),
    ([{**card("yellow"), "player": None, "manager": {"id": 9}}], 0),
    ([sub(5, 1, 50), card("yellow", 1, 60)], 0),
    ([sub(5, 1, 50), card("yellow", 5, 40)], 0),
    ([sub(5, 1, 50), card("yellow", 5, 60), card("yellow", 1, 40)], 2),
])
def test_unibet_count_per_player(incidents, booked):
    assert count_cards(incidents)["booked"] == {"home": booked, "away": 0}
    assert count_cards({"incidents": incidents}) == count_cards(incidents)


def rows(source_date=CARD_RULE_FROM, home=1, away=1):
    return [{"match_key": "m", "stat_key": "yellowCards", "period": "ALL", "scope": scope,
             "actual_value": value, "source_date": source_date}
            for scope, value in (("home", home), ("away", away), ("all", home + away))]


RED = [card("yellow"), card("red", 2), card("yellow", 3, home=False)]


def graded(stats, line=2.5, run=run_forward_bet_settlement, docs="forward_bet_docs", scope="total"):
    bet = {"prediction_key": "p", "selection_key": "p", "match_key": "m", "stat_key": "yellowCards",
           "period": "ALL", "scope": scope, "direction": "over", "line_value": line, "selected_odds": 2.0,
           "odds_snapshot_time": datetime(2026, 12, 20, 10, tzinfo=UTC),
           "prediction_created_at": datetime(2026, 12, 20, 11, tzinfo=UTC),
           "match_start_time": datetime(2026, 12, 26, 12, tzinfo=UTC)}
    return run(source_workflow="t", match_stats_canonical=stats, dry_run=True, settled_at=NOW, **{docs: [bet]},
               match_results_canonical=[{"match_key": "m", "home_score": 1, "away_score": 0}])["settled_docs"][0]


@pytest.mark.parametrize(("run", "docs"), [(run_forward_bet_settlement, "forward_bet_docs"),
                                           (run_model_snapshot_settlement, "model_snapshot_docs")])
def test_new_match_is_graded_on_the_bookmaker_count(run, docs):
    stats = rows()
    attach_booked_cards(stats, [{"match_key": "m", "payload": RED}])
    assert [row["actual_value"] for row in stats] == [1, 1, 2]  # The statistic is untouched.
    result = graded(stats, run=run, docs=docs)
    assert (result["actual_value"], result["home_value"], result["settlement_result"]) == (4, 3, "win")
    assert graded(stats, run=run, docs=docs, scope="away")["actual_value"] == 1


def test_old_match_keeps_its_grade():
    stats = rows(BEFORE)
    attach_booked_cards(stats, [{"match_key": "m", "payload": RED}])
    assert not any("booked_cards" in row for row in stats)
    assert (graded(stats)["actual_value"], graded(stats)["settlement_result"]) == (2, "loss")


@pytest.mark.parametrize("raw", [[], [{"match_key": "m", "payload": None}],
                                 [{"match_key": "m", "payload": [card("yellow")]}]])
def test_missing_incidents_leave_the_total_unsettled(raw):
    stats = rows()
    attach_booked_cards(stats, raw)
    assert graded(stats)["settlement_status"] == "missing_actual"


def test_card_with_unknown_time_leaves_only_that_side_and_the_total_unsettled():
    stats = rows()
    attach_booked_cards(stats, [{"match_key": "m", "payload": [
        card("yellow", minute=-5), card("yellow", 2, home=False),
        {**card("yellow", minute=-5, home=False), "player": None, "manager": {"id": 9}}]}])
    assert [row.get("booked_cards") for row in stats] == [None, 1, None]


def test_latest_incidents_win_and_other_statistics_pass_through():
    stats = rows()
    attach_booked_cards(stats, [{"match_key": "m", "payload": RED, "fetched_at": "2"},
                                {"match_key": "m", "payload": [], "fetched_at": "1"}])
    assert stats[2]["booked_cards"] == 4
    corner = {"match_key": "m", "stat_key": "cornerKicks", "source_date": CARD_RULE_FROM, "actual_value": 9}
    assert bookmaker_stats([corner]) == [corner]


def other_stats(source_date=CARD_RULE_FROM, stats=("cornerKicks", "fouls")):
    return [{**row, "stat_key": stat, "actual_value": 5} for stat in stats for row in rows(source_date)]


def zeros(stats, payload):
    raw = [{"match_key": "m", "payload": payload}]
    add_zero_stats(stats, raw)
    attach_booked_cards(stats, raw)
    return {(row["stat_key"], row["scope"]): row.get("booked_cards", row["actual_value"]) for row in stats if row.get("zero_from_absence")}


def test_a_match_without_a_yellow_card_is_settled():
    stats = other_stats()
    found = zeros(stats, [{"incidentType": "period", "text": "FT"}])
    assert found == {(stat, scope): 0 for stat in ("yellowCards", "offsides") for scope in ("home", "away", "all")}
    assert (graded(stats)["actual_value"], graded(stats)["settlement_result"]) == (0, "loss")


def test_a_straight_red_still_counts_when_nobody_got_a_yellow():
    assert zeros(other_stats(), [card("red")])["yellowCards", "all"] == 2


@pytest.mark.parametrize(("stats", "payload", "expected"), [
    (other_stats(), [card("yellow")], {"offsides"}),  # the card statistic is missing, not zero
    (other_stats(), None, {"offsides"}),
    (other_stats(), [], {"offsides"}),
    (other_stats(stats=("cornerKicks",)), [card("red")], set()),  # half the statistics are missing
    (other_stats(BEFORE), [card("red")], set()),
    ([*other_stats(), *rows()], [card("red")], {"offsides"}),
])
def test_zero_is_only_added_when_it_is_known(stats, payload, expected):
    assert {stat for stat, _ in zeros(stats, payload)} == expected


def test_rebuild_from_raw_stores_the_count_beside_the_statistic():
    statistics = {"statistics": [{"period": "ALL", "groups": [{"statisticsItems": [
        {"key": "yellowCards", "homeValue": 1, "awayValue": 1}]}]}]}
    raw = {"match_key": "m", "source_match_id": "1", "source_date": CARD_RULE_FROM, "fetched_at": NOW}
    docs = build_canonical_match_enrichment_from_raw(
        fixtures=[], raw_match_statistics=[{**raw, "payload": statistics}],
        raw_incidents=[{**raw, "payload": RED}], raw_shotmaps=[], raw_results=[])
    assert {row["scope"]: (row["actual_value"], row["booked_cards"]) for row in docs["match_stats_canonical"]} == {
        "home": (1, 3), "away": (1, 1), "all": (2, 4)}


def test_matchup_forecast_uses_the_statistic_and_the_price_uses_the_count():
    stats = rows()
    attach_booked_cards(stats, [{"match_key": "m", "payload": RED}])
    observation = {"observation_key": "o", "match_key": "m", "stat_key": "yellowCards", "period": "ALL",
                   "scope": "total", "selected_direction": "over", "league_baseline": 3.5, "line_value": 2.5,
                   "market_eligibility": "eligible", "selected_odds": 2.0, "valid_for_predictor": True}

    def build(stat_rows):
        return build_matchup_result_docs(
            observations=[observation], match_stats_canonical=stat_rows, closing_line_docs=[], refreshed_at=NOW,
            match_results_canonical=[{"match_key": "m", "home_score": 1, "away_score": 0}])[0]

    result = build(stats)
    assert (result["actual_value"], result["predictor_verdict"]) == (2, "miss")
    assert (result["market_actual_value"], result["market_verdict"]) == (4, "win")
    assert build(rows())["lifecycle_status"] == "missing_actual"
    old = build(rows(BEFORE))
    assert old["market_verdict"] == "loss" and "market_actual_value" not in old
