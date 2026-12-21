from datetime import datetime, UTC

import numpy as np
import pandas as pd
import pytest

from ullebets_v2.ev_model.player_signal import (
    DAY, TARGETS, aligned, features, player_summary, receipt_teams, replay,
)


def raw_event():
    offered = datetime(2026, 9, 1, tzinfo=UTC)
    participants = [dict(participantId=i, participantType="TEAM", name=name, home=i == 1)
                    for i, name in [(1, "AC Milan"), (2, "Roma")]]
    event = dict(id=11, sport="FOOTBALL", state="NOT_STARTED", participants=participants,
                 start=offered.isoformat(), homeName="AC Milan", awayName="Roma")
    outcomes = [dict(eventParticipantId=i, participantId=i * 100 + j, type="OT_OVER",
                     status="OPEN", line=500, odds=2000, changedDate="2026-08-31T23:00:00Z")
                for i in [1, 2] for j in range(5)]
    offer = dict(criterion=TARGETS["shotsOnGoal"], kind=127, lifetime="FULL_TIME",
                 tags=["OFFERED_PREMATCH"], outcomes=outcomes, event_id="11")
    return dict(events=[event], event_id="11", offers=[offer], match_start_time=offered.timestamp(),
                fetched_at=offered.timestamp() - 300, match_key="a", payload_hash="abc")


def test_only_same_payload_in_correct_order():
    raw = raw_event()
    quote = dict(match_key="a", observed=raw["fetched_at"], created=raw["fetched_at"] + 1,
                 start=raw["match_start_time"], key="k", offer="o", odds=2.,
                 stat="shotsOnGoal", line=4.5, scope="all")
    snap = dict(match_key="a", key="k", stat_key="shotsOnGoal", offer_key="o",
                period="ALL", scope="total", line=4.5, over_odds=2., under_odds=None,
                match_start_time=quote["start"], snapshot_time=quote["observed"],
                invalid_for_model=False, source_provider="kambi", event_id="11",
                home_team_name="Milan", away_team_name="Roma", raw_payload_hash="abc")
    assert aligned(quote, snap, raw)
    for bad in (dict(home_team_name="Roma", away_team_name="Milan"),
                dict(snapshot_time=quote["observed"] + .001), dict(raw_payload_hash="wrong"),
                dict(event_id="99"), dict(over_odds=2.1)):
        assert not aligned(quote, {**snap, **bad}, raw)


def test_late_changes_or_invalid_participants_quarantine_the_receipt():
    raw = raw_event()
    assert receipt_teams(raw) == {1: "home", 2: "away"}
    raw["offers"][0]["outcomes"][1]["changedDate"] = "2026-08-31T23:55:01Z"
    assert not receipt_teams(raw)
    raw = raw_event()
    raw["events"][0]["participants"][0]["home"] = False
    assert not receipt_teams(raw)


def test_no_player_counted_twice_or_when_suspended():
    raw = raw_event()
    roles = receipt_teams(raw)
    offers = raw["offers"]
    outcomes = offers[0]["outcomes"]
    outcomes.append({**outcomes[0], "odds": 3000, "line": 1500})
    summary = player_summary(offers, roles, "shotsOnGoal")
    np.testing.assert_allclose(summary["home"], [np.log(2)] * 5)
    assert features(dict(scope="all", line=8.5, price=.5, start=9000, observed=0),
                    summary)["concentration"] == pytest.approx(.2)
    outcomes[1]["status"] = "SUSPENDED"
    assert player_summary(offers, roles, "shotsOnGoal") is None
    outcomes[1]["status"] = "OPEN"
    outcomes[-1]["eventParticipantId"] = 2
    assert player_summary(offers, roles, "shotsOnGoal") is None


def test_later_labels_cannot_change_existing_predictions():
    rows = [dict(stat="shotsOnGoal", match_key=str(i), key=str(i), scope="home",
                 day=i * DAY, latest_input=i * DAY - 1, start=i * DAY + 100,
                 observed=i * DAY + 1, created=i * DAY + 2, price=.5, signal=i % 2,
                 y=i % 2, relative_volume=i % 3, concentration=.2, late_volume=0.,
                 available=(i + 1) * DAY - 1) for i in range(54)]
    base = replay(pd.DataFrame(rows))
    assert base.key.tolist() == ["50", "51", "52", "53"]
    rows[50]["y"] = 1
    changed = replay(pd.DataFrame(rows))
    assert base.candidate.iloc[0] == pytest.approx(changed.candidate.iloc[0])
    assert base.candidate.iloc[1] != pytest.approx(changed.candidate.iloc[1])
    rows[51]["latest_input"] = rows[51]["day"]
    with pytest.raises(ValueError):
        replay(pd.DataFrame(rows))
