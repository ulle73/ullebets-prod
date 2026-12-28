from datetime import timedelta
from random import Random

import pytest

from scripts.forward_v2 import collect_other_books as job, report_other_books as report
from scripts.forward_v2.watch_closing_window import Bet365Track
from tests.v2.test_average_model import average
from tests.v2.test_other_books import NOW, Database, Table, bet365_only, fixture, many
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.odds import bet365_track as tr, other_books as ob, price_lag as pl
from ullebets_v2.odds.book_comparison import pairs, unibet_readings
from ullebets_v2.storage.collections import FIXTURES_CANONICAL, LINEUP_PRICES, MARKET_SNAPSHOTS, OTHER_BOOK_LINKS, OTHER_BOOK_PRICES, RAW_OTHER_BOOKS

STATS = average()["stats"]
minutes = lambda n: timedelta(minutes=n)  # noqa: E731


def capture(key, at, **more):
    return dict(match_key=key, snapshot_time=at, period="ALL", stat_key="shotsOnGoal", **more)


def world(n=1, start=NOW + timedelta(hours=1), left=200):
    matches = [{**f, "start_time": start} for f in many(n)]
    db, transport, read = bet365_only(matches, left=left)
    db[OTHER_BOOK_LINKS] = Table([dict(match_key=f["match_key"], bet365_id=str(i)) for i, f in enumerate(matches)])
    go = lambda at, window=tr.NEAR_KICKOFF: tr.track(db, ["k"], at, window, transport=transport, clock=lambda: at + timedelta(seconds=5))  # noqa: E731
    return db, go, read


def test_bet365_is_read_once_after_every_reading_of_unibet():
    db, go, read = world()
    assert go(NOW)["due"] == 0 and read == []  # Unibet has not been read
    db[LINEUP_PRICES].rows.append(capture("sofascore:0", NOW))
    assert go(NOW + minutes(1)) == dict(due=1, calls=1, read=1, problem=None) and go(NOW + minutes(2))["due"] == 0
    db[MARKET_SNAPSHOTS].rows.append(capture("sofascore:0", NOW + minutes(25)))
    assert go(NOW + minutes(26))["read"] == 1 and len(read) == 2
    assert {r["moment"] for r in db[OTHER_BOOK_PRICES].rows} == {"track"} and [r["kind"] for r in db[RAW_OTHER_BOOKS].rows] == ["track"] * 2
    db[MARKET_SNAPSHOTS].rows.append(capture("sofascore:0", NOW + minutes(59)))
    assert go(NOW + minutes(60))["due"] == 0  # started


def test_the_watch_and_the_job_have_a_part_each_and_old_readings_are_left():
    db, go, _ = world(start=NOW + timedelta(hours=5))
    db[MARKET_SNAPSHOTS].rows.append(capture("sofascore:0", NOW))
    assert go(NOW + minutes(5))["due"] == 0 and go(NOW + minutes(46), tr.FURTHER)["due"] == 0 and go(NOW + minutes(5), tr.FURTHER)["read"] == 1


def test_a_match_is_followed_all_the_way_or_not_at_all_and_the_ordinary_readings_keep_their_calls():
    db, go, read = world(30)
    db[MARKET_SNAPSHOTS].rows += [capture(f["match_key"], NOW) for f in db[FIXTURES_CANONICAL].rows]
    assert len(tr.due(db, NOW, tr.NEAR_KICKOFF)) == tr.TRACKED == 25 and go(NOW)["calls"] == 9  # nine an hour from one account
    order = sorted((f["match_key"] for f in db[FIXTURES_CANONICAL].rows), key=lambda k: ob.sha256(k.encode()).hexdigest())
    assert {f"sofascore:{i}" for i in read} <= set(order[:25])
    db, go, read = world(30, left=tr.KEEP + ob.RESERVE[ob.BET365] + 4)
    db[MARKET_SNAPSHOTS].rows += [capture(f["match_key"], NOW) for f in db[FIXTURES_CANONICAL].rows]
    assert go(NOW)["calls"] == 4


def test_no_decision_or_comparison_reads_these_prices():
    db, go, _ = world(start=NOW + timedelta(hours=1))
    db[LINEUP_PRICES].rows.append(capture("sofascore:0", NOW))
    go(NOW)
    rows = db[OTHER_BOOK_PRICES].rows
    assert job.fresh_books(rows, NOW.timestamp() + 60) == {} and report.last_prices(rows) == {} and job.load_pairs(db, ["sofascore:0"]) == []


def test_the_whole_match_is_compared_although_the_captures_name_it_otherwise():
    line = dict(scope="all", line=26.5, over=2., under=1.8)
    unibet = unibet_readings([], [dict(match_key="a", stat_key="totalShots", period="ALL", scope="total", line=26.5, over_odds=1.9, under_odds=None, snapshot_time=NOW)])
    (row,) = pairs([dict(match_key="a", moment="late", fetched_at=NOW, ladders=dict(totalShots=[line]))], unibet)
    assert row["lines"][0]["scope"] == "all" and row["lines"][0]["over"] == dict(unibet=1.9, bet365=2.)


def test_a_fault_rests_the_reading_for_ten_minutes():
    seen, at = [], [NOW]
    said = [RuntimeError("x"), dict(calls=1, read=0, problem="status 500"), dict(calls=1, read=1, problem=None), dict(calls=0, read=0, problem=None)]

    def run(now):
        seen.append(now)
        if isinstance(said[0], Exception):
            raise said.pop(0)
        return said.pop(0)

    tick = Bet365Track(run=run, now=lambda: at[0])
    with pytest.raises(RuntimeError):
        tick(NOW)
    for later, expected in ((5, {}), (10, dict(calls=1, read=0, problems=1)), (15, {}), (20, dict(calls=1, read=1, problems=0)), (21, dict(calls=0, read=0, problems=0))):
        at[0] = NOW + minutes(later)
        assert tick(at[0]) == expected
    assert len(seen) == 4


def follow(behind, noise=(0., 0.), matches=300, seed=1):
    """Matches where Unibet's count moves at random and bet365 makes the share `behind` of every move one moment later. noise: of each one's own odds."""
    draw, readings, snapshots, learned = Random(seed), [], [], STATS["shotsOnGoal"]
    for i in range(matches):
        steps = [draw.gauss(0, .05) for _ in range(4)]
        unibet = [sum(steps[:k + 1]) for k in range(4)]
        theirs = [u - behind * s for u, s in zip(unibet, steps)]
        for k in range(4):
            at = NOW + minutes(60 * k)
            for name, count in (("unibet", unibet[k] + draw.gauss(0, noise[0])), ("bet365", theirs[k] + draw.gauss(0, noise[1]))):
                mean = 9 * 2.718281828 ** count
                p = over(8.5, mean, learned["total_inner"])
                if name == "unibet":
                    snapshots.append(dict(match_key=str(i), stat_key="shotsOnGoal", period="ALL", scope="total", line=8.5, over_odds=1 / (p + .07), under_odds=None, snapshot_time=at))
                else:
                    readings.append(dict(match_key=str(i), fetched_at=at + minutes(2), ladders=dict(shotsOnGoal=[dict(scope="all", line=8.5, over=1 / (p + .04), under=1 / (1 - p + .04))])))
    return pl.summary(pl.moments(readings, unibet_readings([], snapshots), STATS))


def test_the_measure_finds_a_slow_bookmaker_and_only_a_slow_one():
    slow, equal = follow(.6), follow(0.)
    assert slow["bet365_is_slow"] == "SEEN" and abs(slow["unibet_moves"]["after"]["share"] - .6) < .06 and abs(slow["unibet_moves"]["same_time"]["share"] - .4) < .1
    assert equal["bet365_is_slow"] == "UNPROVEN" and abs(equal["unibet_moves"]["after"]["share"]) < .1 and equal["matches_followed"] == 300
    for noise in ((0., .04), (.04, 0.), (.04, .04)):  # rough odds alone make nobody slow
        assert follow(0., noise)["bet365_is_slow"] == "UNPROVEN"


def test_the_report_reads_followed_matches_that_have_started():
    line = [dict(scope="all", line=8.5, over=1.9, under=1.9)]
    start = NOW - timedelta(hours=1)
    db = Database({FIXTURES_CANONICAL: Table([{**fixture(), "match_key": "a", "start_time": start}]),
                   OTHER_BOOK_PRICES: Table([dict(match_key="a", book="bet365", source="bet365", moment="track", fetched_at=start - minutes(m), ladders=dict(shotsOnGoal=line)) for m in (300, 60, 9)]),
                   MARKET_SNAPSHOTS: Table([capture("a", start - minutes(m), scope="total", line=8.5, over_odds=1.8, under_odds=None) for m in (301, 10)]),
                   LINEUP_PRICES: Table([capture("a", start - minutes(61), scope="total", line=8.5, over_odds=2., under_odds=None)])})
    said = report.lag(db, STATS, NOW, 7)
    assert said["matches_followed"] == 1 and said["unibet_moves"]["moves"] == 1 and said["bet365_is_slow"] == "UNPROVEN"
    assert report.lag(Database(), STATS, NOW, 7)["matches_followed"] == 0
