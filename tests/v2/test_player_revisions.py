import pytest

from tests.v2.test_player_signal import raw_event
from ullebets_v2.ev_model.player_revisions import changes, listed_players, pairs
from ullebets_v2.ev_model.player_signal import receipt_teams


def listing(raw):
    return listed_players(raw, receipt_teams(raw), "shotsOnGoal")


def test_repriced_same_line_missing_line_and_missing_player_are_distinct():
    raw = raw_event()
    first = listing(raw)
    offers = raw["offers"][0]["outcomes"]
    offers[0]["odds"] = 1500
    offers[1]["line"] = 1500
    current = listing(raw)
    result = changes(first, current, "home")
    assert result["min_matched"] == 4 and result["movement"] > 0
    assert result["missing"] == 0
    offers[2]["participantId"] = 9999
    result = changes(first, listing(raw), "all")
    assert result["missing"] == pytest.approx(.1) and result["min_matched"] == 3
    offers[3]["participantId"] = 9998
    assert changes(first, listing(raw), "all") is None


def test_reject_player_swapping_teams():
    raw = raw_event()
    offers = raw["offers"][0]["outcomes"]
    first = listing(raw)
    offers[0]["eventParticipantId"], offers[5]["eventParticipantId"] = 2, 1
    assert changes(first, listing(raw), "away") is None


def test_later_receipt_never_replaces_first_anchor():
    raw = raw_event()
    start, t = raw["match_start_time"], raw["fetched_at"]
    receipts, roles, rows = {}, {}, []
    for i in range(3):
        at = t + i * 60
        receipts["a", at] = dict(raw, fetched_at=at)
        roles["a", at] = receipt_teams(raw)
        rows.append(dict(match_key="a", key=str(i), offer="offer", scope="home", home="H", away="A",
                         observed=at, created=at + 1, start=start, line=4.5, stat="shotsOnGoal",
                         price=.5, under=None))
    result, _ = pairs(rows[::-1], receipts, roles)
    assert result.initial_key.tolist() == ["0", "0"]
    rows[0]["created"] = t + 60
    receipts["a", t + 120]["event_id"] = "new"
    result, audit = pairs(rows, receipts, roles)
    assert result.empty and audit["shotsOnGoal"]["identity_or_time"] == 2
