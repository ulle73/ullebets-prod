from tests.v2.test_player_signal import raw_event
from ullebets_v2.ev_model.shot_offers import shot_prices, valid_offer, audit


def shot_offer():
    raw = raw_event()
    selection = dict(type="OT_OVER", status="OPEN", line=4500, odds=2050,
                     changedDate="2026-08-31T23:00:00Z")
    raw["offers"] = [dict(criterion=1002035672, kind=6, lifetime="FULL_TIME",
                          label="Total Shots on Target by AC Milan (Settled using Opta data)", order=[],
                          tags=["OFFERED_PREMATCH"], outcomes=[selection], event_id="11")]
    return raw


def test_reject_inverted_team_and_other_time_windows():
    raw = shot_offer()
    offer = raw["offers"][0]
    assert shot_prices(raw)[0]["shotsOnGoal", "home", 4.5, "OT_OVER"] == {2.05}
    for bad in [dict(order=[0, 14]), dict(tags=[]), dict(event_id="other"), dict(lifetime="1ST")]:
        assert not valid_offer(raw, {**offer, **bad})
    offer["label"] = "Total Shots on Target by Roma"
    assert shot_prices(raw)[1] == {"label": 1}


def test_opposing_side_in_separate_offer_and_conflicting_prices():
    raw = shot_offer()
    q = dict(match_key="a", observed=raw["fetched_at"], created=raw["fetched_at"] + 1,
             start=raw["match_start_time"], key="k", offer="o", odds=2.05,
             stat="shotsOnGoal", line=4.5, scope="home")
    snapshot = dict(match_key="a", key="k", stat_key="shotsOnGoal", offer_key="o",
                    period="ALL", scope="home", line=4.5, over_odds=2.05, under_odds=None,
                    match_start_time=q["start"], snapshot_time=q["observed"],
                    invalid_for_model=False, source_provider="kambi", event_id="11",
                    home_team_name="AC Milan", away_team_name="Roma", raw_payload_hash="abc")

    def status():
        _, results = audit([q], {("a", raw["fetched_at"]): raw}, {"k": snapshot})
        return results["anchors"]["shotsOnGoal"]

    assert status() == {"verified_over_only": 1}
    offer = raw["offers"][0]
    alternative = dict(offer["outcomes"][0], odds=1800, type="OT_UNDER")
    raw["offers"].append(dict(offer, outcomes=[alternative]))
    assert status() == {"two_sided": 1}
    alternative["status"] = "SUSPENDED"
    assert status() == {"verified_over_only": 1}
    alternative.update(type="OT_OVER", status="OPEN")
    assert status() == {"conflict": 1}
    alternative["changedDate"] = "2026-08-31T23:59:59Z"
    assert status() == {"verified_over_only": 1}
