from datetime import timedelta
import json
from types import SimpleNamespace

import pytest

pytest.importorskip("pandas")

from scripts.forward_v2 import collect_other_books as job
from scripts.forward_v2.report_data_alarm import PARTS as NAMES
from tests.v2.test_other_books import NOW, Table, bet365_only, many
from ullebets_v2.odds import goal_watch as gw, other_books as ob
from ullebets_v2.odds.fetch import default_transport
from ullebets_v2.storage import collections as c
from ullebets_v2.storage.indexes import build_core_index_plan
from ullebets_v2.verification.bet_alarm import PARTS

EVEN, HOME = (2.6, 3.4, 2.7), (1.6, 4., 5.5)
EMPTY = dict(watched=0, failed_lists=0, moved=0, calls=0, read=0, waiting=0, first=0, first_complete=0, problem=None)
hours = lambda n: timedelta(hours=n)  # noqa: E731


def event(number, match, three):
    """One match in Unibet's list of a league."""
    offer = lambda label, kind, outcomes: dict(criterion=dict(englishLabel=label), betOfferType=dict(englishName=kind), outcomes=outcomes)  # noqa: E731
    return dict(event=dict(id=number, homeName=match["home_team_name"], awayName=match["away_team_name"], start=match["start_time"].isoformat().replace("+00:00", "Z")), betOffers=[
        offer("Full Time", "Match", [dict(type=t, odds=int(o * 1000)) for t, o in zip(("OT_ONE", "OT_CROSS", "OT_TWO"), three)]),
        offer("Total Goals", "Over/Under", [dict(type=t, odds=1900, line=2500) for t in ("OT_OVER", "OT_UNDER")])])


def world(n=1, start=48, left=200):
    """n matches that bet365 answered about ten hours ago, when every one was even."""
    matches = [{**f, "league_key": "premier-league", "start_time": NOW + hours(start)} for f in many(n)]
    db, transport, read = bet365_only(matches, left=left)
    quota = {"x-ratelimit-rate-limitation-remaining": str(left), "x-ratelimit-rate-limitation-reset": "80000"}
    db[c.RAW_OTHER_BOOKS] = Table([dict(raw_key=f"r{i}", source="bet365", kind="before", query=dict(FI=str(i)), fetched_at=NOW - hours(10), account=ob.account_id("k"), quota=quota) for i in range(n)])
    db[c.OTHER_BOOK_LINKS] = Table([dict(match_key=f["match_key"], bet365_id=str(i)) for i, f in enumerate(matches)])
    odds = {f["match_key"]: EVEN for f in matches}

    def go(at=NOW, unibet=None):
        listed = lambda url, headers, timeout: SimpleNamespace(status=200, data=dict(events=[event(i, f, odds[f["match_key"]]) for i, f in enumerate(matches)]))  # noqa: E731
        return gw.follow(db, ["k"], at, {"premier-league": "https://unibet/list"}, transport=transport, unibet=unibet or listed, clock=lambda: at)
    return db, go, read, odds


def test_bet365_is_read_when_the_goal_odds_have_moved_since_its_last_answer():
    db, go, read, odds = world(2)
    assert go(NOW - hours(10)) == dict(EMPTY, watched=2)
    assert go(NOW - hours(4))["moved"] == 0
    odds["sofascore:1"] = HOME
    assert (first := go())["moved"] == first["read"] == first["calls"] == 1 and read == ["1"]
    assert go(NOW + hours(2))["moved"] == 0  # bet365 has answered since
    odds["sofascore:1"] = EVEN
    assert go(NOW + hours(4))["read"] == 1 and len(db[c.GOAL_WATCH].rows) == 10


def test_small_moves_add_up_until_bet365_is_asked():
    db, go, read, odds = world()
    go(NOW - hours(10))
    seen = []
    for i, three in enumerate(((2.55, 3.4, 2.75), (2.5, 3.4, 2.8), (2.45, 3.4, 2.85), (2.4, 3.4, 2.9))):
        odds["sofascore:0"] = three
        seen.append(go(NOW - hours(8 - 2 * i))["read"])
    rows = db[c.GOAL_WATCH].rows
    assert max(gw.size(a, b) for a, b in zip(rows, rows[1:])) < gw.MOVED < gw.size(rows[0], rows[-1]) and sum(seen) == len(read) == 1


def test_only_a_raw_answer_is_stored_so_no_other_model_reads_it():
    db, go, _, odds = world()
    go(NOW - hours(10))
    odds["sofascore:0"] = HOME
    go()
    assert db[c.OTHER_BOOK_PRICES].rows == [] and [r["kind"] for r in db[c.RAW_OTHER_BOOKS].rows] == ["before", gw.READ]
    assert job.place_bet365(db, NOW, write=False) == [] and gw.READ not in ("track", "late", "now", "opening")


def test_no_look_without_an_earlier_answer_or_close_to_kickoff():
    for change in (lambda db: db[c.RAW_OTHER_BOOKS].rows.clear(), lambda db: db[c.OTHER_BOOK_LINKS].rows.clear()):
        db, go, read, odds = world(start=30)  # the ordinary reading has it from 36 hours on
        go(NOW - hours(10))
        odds["sofascore:0"] = HOME
        change(db)
        assert go()["moved"] == 0 and not read
    db, go, read, odds = world(start=2)
    go(NOW - hours(10))
    odds["sofascore:0"] = HOME
    assert go()["moved"] == 0 and not read  # odds/bet365_track.py has the last 150 minutes


def test_the_calls_have_limits_and_the_largest_move_goes_first():
    def after(n=12, **more):
        db, go, read, odds = world(n, **more)
        go(NOW - hours(10))
        odds.update(dict.fromkeys(odds, (2.3, 3.4, 3.1)))
        odds["sofascore:7"] = HOME
        return db, go, read
    db, go, read = after()
    assert go()["read"] == gw.A_RUN and read[0] == "7"
    assert after(left=gw.KEEP + ob.RESERVE[ob.BET365])[1]()["read"] == 0
    db, go, read = after()
    db[c.RAW_OTHER_BOOKS].rows += [dict(raw_key=str(i), source="bet365", kind=gw.READ, query=dict(FI="old"), fetched_at=NOW - hours(1), account="other", quota={}) for i in range(gw.CALLS - 2)]
    assert go()["read"] == 2


def unread(n=1, **more):
    """Matches bet365 has never been asked for, not even for their numbers."""
    db, go, read, odds = world(n, **more)
    db[c.RAW_OTHER_BOOKS].rows = [{**db[c.RAW_OTHER_BOOKS].rows[0], "query": dict(FI="old")}]  # an account that has never answered counts as having no calls
    db[c.OTHER_BOOK_LINKS].rows.clear()
    return db, go, read, odds


def lines(monkeypatch, *stats):
    monkeypatch.setattr(gw, "lines_in", lambda payload: dict(ladders=dict.fromkeys(stats)))


def test_every_match_gets_a_first_answer_so_that_a_move_can_be_followed(monkeypatch):
    lines(monkeypatch, *gw.STATS)
    db, go, read, odds = unread(2)
    first = go()
    assert (first["waiting"], first["first"], first["first_complete"], first["calls"], first["moved"]) == (2, 2, 2, 3, 0) and sorted(read) == ["0", "1"]  # one call for the numbers
    assert {r["match_key"]: r["bet365_id"] for r in db[c.OTHER_BOOK_LINKS].rows} == {"sofascore:0": "0", "sofascore:1": "1"}
    assert [r["kind"] for r in db[c.RAW_OTHER_BOOKS].rows[1:]] == [gw.FIRST_LISTED, gw.FIRST_READ, gw.FIRST_READ] and db[c.OTHER_BOOK_PRICES].rows == []
    assert go(NOW + hours(2)) == dict(EMPTY, watched=2)  # once is enough
    odds["sofascore:1"] = HOME
    assert (after := go(NOW + hours(4)))["read"] == after["moved"] == 1 and read[2:] == ["1"]


def test_the_first_answer_waits_for_all_three_statistics(monkeypatch):
    lines(monkeypatch, "totalShots", "shotsOnGoal")
    monkeypatch.setattr(gw, "KEEP", 10)  # one account, renewed in between, counts as 20 calls
    db, go, read, _ = unread(start=70)
    assert (seen := go())["first"] == 1 and seen["first_complete"] == 0
    assert go(NOW + hours(11))["waiting"] == 0
    lines(monkeypatch, *gw.STATS)
    assert go(NOW + hours(12))["first_complete"] == 1 and go(NOW + hours(30))["waiting"] == 0 and len(read) == 2


def test_a_second_look_without_all_lines_is_no_complete_answer():
    for ladders, waiting in ((list(gw.STATS), 0), (["totalShots"], 1)):
        db, go, _, _ = world()
        db[c.RAW_OTHER_BOOKS].rows[0] |= dict(kind=gw.READ, ladders=ladders, fetched_at=NOW - hours(13))
        assert go()["waiting"] == waiting


def test_first_answers_only_between_three_days_and_the_ordinary_reading():
    for start, waiting in ((73, 0), (72, 1), (37, 1), (36, 0)):
        assert unread(start=start)[1]()["waiting"] == waiting


def test_the_search_for_opening_odds_counts_as_a_first_answer():
    for ladders, waiting in ((dict.fromkeys(gw.STATS), 0), ({}, 1)):
        db, go, _, _ = world()
        db[c.RAW_OTHER_BOOKS].rows[0] |= dict(kind=gw.OPENING, ladders=ladders, fetched_at=NOW - hours(13))
        assert go()["waiting"] == waiting


def test_the_soonest_match_is_first_and_those_never_asked_for_before_those_asked_again():
    start = {"a": 60, "b": 40, "c": 50, "d": 38}
    matches = {k: dict(start_time=NOW + hours(n)) for k, n in start.items()}
    assert gw.unanswered(matches, set(matches), {"d": NOW - hours(12)}, set(), NOW) == ["b", "c", "a", "d"]
    assert gw.unanswered(matches, {"a", "b"}, {"b": NOW - hours(12)}, {"b"}, NOW) == ["a"]


def test_first_answers_have_limits_of_their_own_and_come_after_the_moves(monkeypatch):
    lines(monkeypatch, *gw.STATS)
    db, go, read, _ = unread(20)
    assert (seen := go())["calls"] == gw.FIRST_RUN and seen["first"] == len(read) == gw.FIRST_RUN - 1
    assert unread(20, left=gw.KEEP + ob.RESERVE[ob.BET365] - 1)[1]()["first"] == 0
    db[c.RAW_OTHER_BOOKS].rows += [dict(raw_key=str(i), source="bet365", kind=gw.FIRST_READ, query=dict(FI="old"), fetched_at=NOW, account="other", quota={}) for i in range(gw.FIRST_CALLS - gw.FIRST_RUN - 2)]
    assert go(NOW + hours(2))["first"] == 2 and go(NOW + hours(4))["calls"] == 0
    db, go, read, odds = world(3)
    go(NOW - hours(10))
    db[c.RAW_OTHER_BOOKS].rows = [r for r in db[c.RAW_OTHER_BOOKS].rows if r["query"]["FI"] != "0"]
    odds["sofascore:2"] = HOME
    assert (both := go())["read"] == both["first"] == 1 and read == ["2", "0"]


def test_a_list_that_fails_stops_nothing():
    db, go, read, _ = world()
    down = lambda url, headers, timeout: SimpleNamespace(status=503, data=None)  # noqa: E731
    assert go(unibet=down) == dict(EMPTY, failed_lists=1) and not db[c.GOAL_WATCH].rows
    assert callable(default_transport)


def test_the_job_the_alarm_and_the_indexes_know_it():
    source = open(job.__file__, encoding="utf-8").read()
    assert source.index("bet365_track.track(") < source.index("goal_watch.follow(") < source.index("bet365_opening.follow(")
    assert "goal_watch" in PARTS and "goal_watch" in NAMES and c.GOAL_WATCH in c.CANONICAL_COLLECTION_NAMES
    assert any(row["collection"] == c.GOAL_WATCH for row in build_core_index_plan())
    json.dumps(dict(PARTS=PARTS))
