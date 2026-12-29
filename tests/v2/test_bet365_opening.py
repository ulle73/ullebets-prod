from datetime import timedelta
import json

from scripts.forward_v2 import collect_other_books as job, report_other_books as report
from tests.v2.test_average_model import average
from tests.v2.test_other_books import NOW, Database, Table, bet365_only, many
from ullebets_v2.odds import bet365_opening as op, other_books as ob
from ullebets_v2.storage.collections import FIXTURES_CANONICAL, OTHER_BOOK_LINKS, OTHER_BOOK_PRICES, RAW_OTHER_BOOKS

STATS = average()["stats"]
hours = lambda n: timedelta(hours=n)  # noqa: E731


def world(n=1, start=100, left=200, per_day=None, leagues=("premier-league",)):
    """n matches in one league, per_day of them each day. Every account that has answered lately has told what is left."""
    matches = [{**f, "league_key": leagues[i % len(leagues)], "start_time": NOW + hours(start + (24 * (i // per_day) if per_day else 0))} for i, f in enumerate(many(n))]
    db, transport, read = bet365_only(matches, left=left)
    db[RAW_OTHER_BOOKS] = Table([dict(raw_key="x", source="bet365", kind="late", query=dict(FI="none"), fetched_at=NOW - hours(3), account=ob.account_id("k"),
                                      quota={"x-ratelimit-rate-limitation-remaining": str(left), "x-ratelimit-rate-limitation-reset": "80000"})])
    go = lambda at=NOW: op.follow(db, ["k"], at, transport=transport, clock=lambda: at)  # noqa: E731
    return db, go, read


def test_one_match_a_day_is_read_and_only_raw_answers_and_numbers_are_stored():
    db, go, read = world(6, per_day=3)
    assert go() == dict(followed=2, calls=3, read=2, open=2, problem=None) and len(read) == 2  # the league's list, and two matches
    assert db[OTHER_BOOK_PRICES].rows == [] and len(db[OTHER_BOOK_LINKS].rows) == 6
    kept = [r for r in db[RAW_OTHER_BOOKS].rows if r["kind"] == op.READ]
    assert {r["match_key"] for r in kept} == set(op.coming(db, NOW)[1]) and all(r["ladders"]["shotsOnGoal"] and r["payload"] for r in kept)
    assert job.place_bet365(db, NOW, write=False) == [] and job.load_pairs(db, [f"sofascore:{i}" for i in range(6)]) == []


def test_it_comes_back_sooner_while_something_is_missing_and_stops_when_the_ordinary_reading_begins(monkeypatch):
    monkeypatch.setattr(op, "RENEWED", 200)  # one account here, nine in reality
    db, go, read = world()  # the answer has corners and shots on target, never shots
    go()
    assert go(NOW + hours(7))["calls"] == 0 and go(NOW + hours(8))["read"] == 1
    assert op.wait(hours(100), {s: [1] for s in op.STATS}) == op.wait(hours(150), {}) == op.AGAIN and op.wait(hours(100), {}) == op.SOON_AGAIN
    assert go(NOW + hours(63))["read"] == 1 and go(NOW + hours(64))["followed"] == 0  # also after two days without a call
    assert world(start=193)[1]()["followed"] == 0


def test_the_choice_does_not_change_while_a_day_comes_into_reach():
    db, *_ = world(12, start=180)
    for i, f in enumerate(db[FIXTURES_CANONICAL].rows):
        f["start_time"] += hours(i % 6)
    seen = {k for h in range(0, 150, 2) for k in op.coming(db, NOW + hours(h))[1]}
    assert len(seen) == len({f["start_time"].date() for f in db[FIXTURES_CANONICAL].rows})


def test_the_ordinary_readings_keep_their_calls():
    assert world(left=op.KEEP + ob.RESERVE[ob.BET365])[1]()["calls"] == 0
    assert world(9, per_day=1, start=40, left=op.KEEP + ob.RESERVE[ob.BET365] + 4)[1]()["calls"] == 4
    db, go, _ = world(12, per_day=2, start=40, leagues=("premier-league", "serie-a"))
    assert go()["calls"] == op.A_RUN
    db[RAW_OTHER_BOOKS].rows += [dict(raw_key=str(i), source="bet365", kind=op.READ, query=dict(FI=f"old{i}"), fetched_at=NOW, account="other", quota={}) for i in range(op.CALLS - 9)]
    assert go(NOW + hours(2))["calls"] == 1 and go(NOW + hours(4))["calls"] == 0


def test_an_account_that_has_not_told_counts_only_if_it_has_a_subscription():
    at = lambda **more: ob.Source("bet365", ["k"], **more)  # noqa: E731
    accounts = ob.Accounts("bet365", [at(budget=12), at(account="a"), at(account="b"), at(budget=9, problem="status 429")], clock=lambda: NOW)
    assert op.left(accounts, {"a"}) == 12 + op.RENEWED


def row(line, over, under, scope="home"):
    return dict(scope=scope, line=line, over=over, under=under, changed=0)


def test_the_report_says_when_it_came_out_and_how_much_it_moved():
    db, start = Database(), NOW + hours(120)
    db[FIXTURES_CANONICAL] = Table([dict(match_key=k, start_time=start, league_key="serie-a") for k in "ab"])
    seen = [("a", 0, {}), ("a", 10, dict(shotsOnGoal=[row(4.5, 1.9, 1.9)])), ("a", 20, dict(shotsOnGoal=[row(9.5, 1.9, 1.9)])),
            ("b", 10, dict(shotsOnGoal=[row(4.5, 1.9, 1.9)], cornerKicks=[row(4.5, 1.9, 1.9)]))]
    db[RAW_OTHER_BOOKS] = Table([dict(raw_key=f"{k}{h}", source="bet365", kind=op.READ, query=dict(FI=k), fetched_at=NOW + hours(h), match_key=k, ladders=l) for k, h, l in seen])
    db[OTHER_BOOK_PRICES] = Table([dict(match_key=k, book="bet365", source="bet365", moment="now", fetched_at=start - hours(35), ladders=dict(shotsOnGoal=[row(line, 1.9, 1.9)]))
                                   for k, line in (("a", 5.5), ("b", 4.5))])
    said = op.summary(db, STATS, NOW + hours(130))["serie-a"]
    goal = said["shotsOnGoal"]
    assert (goal["matches"], goal["opened"], goal["already"], goal["missing"]) == (2, [[120, 110]], [110], [])
    assert (goal["followed_to_the_end"], goal["new_line"]) == (2, .5) and .05 < goal["count_moved"] < .15
    assert said["cornerKicks"]["missing"] == [100] and "count_moved" not in said["cornerKicks"] and said["totalShots"]["missing"] == [100, 110]


def test_the_first_answers_are_read_from_what_was_stored():
    db, go, _ = world()
    go()
    for r in db[RAW_OTHER_BOOKS].rows:
        r.pop("ladders", None), r.pop("match_key", None)
    assert op.summary(db, STATS, NOW + hours(1))["premier-league"]["shotsOnGoal"]["already"] == [100]
    json.dumps(op.summary(db, STATS, NOW + hours(1)))


def test_a_fault_here_stops_nothing_else():
    assert "bet365_opening.follow" in (source := open(job.__file__, encoding="utf-8").read()) and source.index("corners_aside(db, datetime") < source.index("bet365_opening.follow")
    assert report.bet365_opening is op
