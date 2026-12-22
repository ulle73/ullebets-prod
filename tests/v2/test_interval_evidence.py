from datetime import UTC, datetime

from tests.v2.test_ev_score_evaluation import _score
from tests.v2.test_formula_performance_api import _row
from tests.v2.test_read_api import FakeCollection, FakeDatabase, fixture_row
from ullebets_v2.read_api.service import read_match_detail
from ullebets_v2.ev_model.forward_evaluation import build_forward_evaluation_report
from ullebets_v2.ev_model.score_evaluation import select_online_policy
from ullebets_v2.formula_journal.performance import accumulate, build_projection, _matching_rows
from ullebets_v2.odds.interval_evidence import excluded_snapshot_keys, is_interval_snapshot

AFFECTED = "sofascore:16363721|sofascore:16363721|shotsOnGoal|total|ALL|1.5|T_MINUS_30M"


def test_exact_snapshot_quarantine_and_policy():
    keys = excluded_snapshot_keys()
    assert len(keys) == 1949 and AFFECTED in keys
    assert sum("|shotsOnGoal|" in k for k in keys) == 50
    assert len({k.split("|")[0] for k in keys}) == 286
    good = _score(model_id="v3", direction="over", probability=.6, odds=2.)
    good["snapshot_key"] = AFFECTED.replace("T_MINUS_30M", "T_MINUS_2H")
    bad = {**good, "snapshot_key": AFFECTED}
    assert not is_interval_snapshot(good)
    assert select_online_policy([bad, good], minimum_ev=.01, maximum_ev=None) == [good]
    report = build_forward_evaluation_report(
        predictions=[bad], settled_rows=[], clv_rows=[], model_id="v3", bootstrap_iterations=5)
    assert report["valid_predictions"] == 0 and report["timing"]["interval_snapshots"] == 1


def test_scope_mismatch_cannot_count_as_a_match_total():
    from ullebets_v2.odds.market_evidence import excluded_snapshot_keys as all_keys, scope_keys
    assert len(scope_keys()) == 161 and len(all_keys()) == 2110
    key = "sofascore:16541524|sofascore:16541524|shotsOnGoal|total|ALL|3.5|T_MINUS_2D"
    assert key in scope_keys() and key.replace("|total|", "|home|") not in all_keys()
    bad = dict(_score(model_id="v3", direction="over", probability=.6, odds=2.), snapshot_key=key)
    assert not select_online_policy([bad], minimum_ev=.01, maximum_ev=None)
    report = build_forward_evaluation_report(
        predictions=[bad], settled_rows=[], clv_rows=[], model_id="v3", bootstrap_iterations=5)
    assert report["valid_predictions"] == 0 and report["timing"]["scope_mismatches"] == 1
    good = _row(key="a", match_key="sofascore:16541524")
    doc = build_projection(good["match_key"], [good, {**good, "snapshot_key": key}])
    assert doc["source_count"] == 2 and doc["count"] == 1


def test_projection_and_fallback_exclude_identical_unmodified_rows():
    good = _row(key="a", match_key="sofascore:16363721")
    bad = {**good, "snapshot_key": AFFECTED}
    doc = build_projection(good["match_key"], [good, bad])
    assert doc["source_count"] == 2 and doc["count"] == 1
    assert [r.snapshot_key for r in _matching_rows([doc], {})] == [None]
    assert accumulate([good, bad])[0].observations == 1
    assert bad["valid_for_performance"] is True


def test_match_detail_filters_the_interval_receipt_only():
    key = "sofascore:16363721"
    offer = dict(match_key=key, offer_key=AFFECTED.split("|", 1)[1].rsplit("|", 1)[0],
                 raw_payload_hash="interval", scope="total", period="ALL", stat_key="shotsOnGoal",
                 line=1.5, over_odds=2.17)
    bad = dict(offer, snapshot_key=AFFECTED, snapshot_label="T_MINUS_30M")
    db = FakeDatabase(
        fixtures_canonical=FakeCollection([dict(fixture_row(), match_key=key)]),
        market_snapshots=FakeCollection([bad]),
        market_offers=FakeCollection([offer, dict(offer, raw_payload_hash="full", over_odds=1.08)]),
        forward_bets=FakeCollection([bad]), forward_results=FakeCollection([bad]),
    )
    detail = read_match_detail(db, key)
    assert not detail["forwardResults"] and not detail["forwardSelections"] and not detail["checkpoints"]
    assert [r["overOdds"] for r in detail["marketOffers"]] == [1.08]


def test_exclusion_requires_exact_receipt_and_matching_price():
    from scripts.offline_v2.audit_interval_markets import exclude
    when = datetime(2026, 12, 20, tzinfo=UTC)
    source = dict(match_key="sofascore:16363721", event_id="12")
    raw = dict(source, payload_hash="abc", fetched_at=when,
               offers=[dict(eventId=12, criterion=dict(id=2100121908, order=[0, 14]),
                            outcomes=[dict(type="OT_OVER", line=1500, odds=2170)])])
    row = dict(source, raw_payload_hash="abc", snapshot_time=when, snapshot_key=AFFECTED,
               stat_key="shotsOnGoal", scope="total", line=1.5, over_odds=2.17, under_odds=None,
               period="ALL", snapshot_label="T_MINUS_30M")
    assert exclude([raw], [row]) == {"shotsOnGoal|total|ALL|1.5|T_MINUS_30M": [16363721]}
    for change in (dict(over_odds=2.), dict(under_odds=1.8), dict(snapshot_time=None),
                   dict(raw_payload_hash="def"), dict(event_id="13"), dict(scope="home")):
        assert not exclude([raw], [{**row, **change}])
