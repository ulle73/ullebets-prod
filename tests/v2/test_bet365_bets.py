from datetime import timedelta
from http import HTTPStatus

import pytest

from scripts.forward_v2.settle_count_bets import settle_bet365
from tests.v2.test_average_model import average
from tests.v2.test_other_books import NOW, Database, Table as Rows
from ullebets_v2.ev_model import average_model as am
from ullebets_v2.ev_model import bet365_model as bm
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.read_api.http import dispatch_get
from ullebets_v2.storage.collections import (
    BET365_RESULTS, BET365_TIPS, COUNT_MODELS, COUNT_RESULTS, FIXTURES_CANONICAL, MATCH_RESULTS_CANONICAL, MATCH_STATS_CANONICAL, OTHER_BOOK_PRICES,
)

START = NOW - timedelta(hours=5)


class Table(Rows):
    def update_one(self, where, change, upsert):
        assert upsert and list(change) == ["$setOnInsert"]
        if not self.find(where):
            self.rows.append({**where, **change["$setOnInsert"]})


def tip(key, side="under", bet=True, start=START, stat="totalShots"):
    return dict(_id=f"{bm.VERSION}:{key}:{stat}", version=bm.VERSION, match_key=key, stat_key=stat, stage="1d", observed_at=start - timedelta(hours=24), created_at=start - timedelta(hours=24),
                match_start_time=start, home_team_name="Sydney", away_team_name="Perth", quotes=[],
                bet=dict(scope="home", side=side, line=13.5, odds=1.9, probability=.56, ev=.064, expected=12.4, market_expected=13.4) if bet else None)


def world(late_line=13.5):
    stats = [dict(match_key=k, stat_key="totalShots", period="ALL", scope=s, actual_value=v, home_value=12, away_value=13, total_value=25)
             for k in ("a", "b", "c") for s, v in (("home", 12), ("away", 13), ("all", 25))]
    return Database({
        BET365_RESULTS: Table(),
        BET365_TIPS: Table([tip("a"), tip("b", side="over"), tip("c", bet=False), tip("d", start=NOW + timedelta(hours=20))]),
        OTHER_BOOK_PRICES: Table([dict(match_key="a", book="bet365", moment=m, fetched_at=START - timedelta(hours=h), ladders=dict(totalShots=[dict(scope="home", line=line, over=2., under=under)]))
                                  for m, h, line, under in (("late", 1, late_line, 1.8), ("now", 24, 13.5, 1.9))]),
        MATCH_STATS_CANONICAL: Table(stats), MATCH_RESULTS_CANONICAL: Table([dict(match_key=k, status_type="finished", home_score=1, away_score=0) for k in "abc"]),
        FIXTURES_CANONICAL: Table([dict(match_key="a", home_team_key="l:1", away_team_key="l:2", league_name="A-League")]),
    })


def test_bets_at_bet365_are_graded_once_in_their_own_collection():
    db = world()
    assert settle_bet365(db, NOW, dry_run=True)["graded"] == 3 and not db[BET365_RESULTS].rows
    assert settle_bet365(db, NOW, dry_run=False) == dict(waiting=3, graded=3, bets=2, dry_run=False)
    assert settle_bet365(db, NOW, dry_run=False)["waiting"] == 0 and len(db[BET365_RESULTS].rows) == 3 and not db[COUNT_RESULTS].rows
    rows = {r["match_key"]: r for r in db[BET365_RESULTS].rows}
    assert rows["a"]["won"] and rows["a"]["profit"] == pytest.approx(.9) and rows["a"]["closing_odds"] == 1.8
    assert rows["b"]["profit"] == -1 and rows["b"]["closing_odds"] is None and rows["c"]["won"] is None


def test_a_moved_line_has_no_last_price():
    db = world(late_line=12.5)
    settle_bet365(db, NOW, dry_run=False)
    assert all(r["closing_odds"] is None for r in db[BET365_RESULTS].rows)


def last_odds(*readings, placed=1440):
    """readings: minutes before kickoff, moment, line and the odds for under. None for the line: the statistic was not sold."""
    db = world()
    db[BET365_TIPS].rows = [{**tip("a"), "observed_at": START - timedelta(minutes=placed)}]
    db[OTHER_BOOK_PRICES].rows = [dict(match_key="a", book="bet365", moment=moment, fetched_at=START - timedelta(minutes=minutes),
                                       ladders=dict(totalShots=[dict(scope="home", line=line, over=2., under=under)]) if line else dict(cornerKicks=[]))
                                  for minutes, moment, line, under in readings]
    settle_bet365(db, NOW, dry_run=False)
    return db[BET365_RESULTS].rows[0]["closing_odds"]


def test_the_last_reading_before_kickoff_gives_the_last_odds_whatever_it_was_taken_for():
    late, near = (104, "late", 13.5, 1.8), (9, "track", 13.5, 1.7)
    assert last_odds(late, near) == last_odds(near, late) == 1.7 and last_odds(late) == 1.8 and last_odds(near) == 1.7
    assert last_odds((40, "track", 13.5, 1.6), (12, "late", 13.5, 1.75)) == 1.75
    assert last_odds(late, (9, "track", 14.5, 1.7)) is None  # the line moved, so the older price is not the last word
    assert last_odds(late, (9, "track", None, None)) == 1.8  # not sold at the end
    assert last_odds((300, "track", 13.5, 1.6)) is None and last_odds((9, "now", 13.5, 1.6)) is None
    assert last_odds(late, (0, "track", 13.5, 1.1), (-10, "track", 13.5, 1.1)) == 1.8  # never once the match has begun
    assert last_odds(late, placed=104) is None and last_odds(late, near, placed=60) == 1.7  # nor from before the bet


def test_a_moved_line_says_what_ours_would_have_paid():
    learned = dict(team_spread=1.3, total_spread=1.4)
    row = lambda line, mean, scope="home": dict(scope=scope, line=line, over=1 / (over(line, mean, 1.3) + .04), under=1 / (1 - over(line, mean, 1.3) + .04))
    bet = lambda side: dict(scope="home", side=side, line=13.5, odds=1.9)
    ours = over(13.5, 15., 1.3)
    found = bm.on_our_line(bet("over"), [row(14.5, 15.), row(8.5, 9., "away")], learned)
    assert found["line"] == 14.5 and found["chance"] == pytest.approx(ours, abs=.002) and found["odds"] == pytest.approx(1 / (ours + .04), abs=.01)
    assert bm.on_our_line(bet("under"), [row(14.5, 15.)], learned)["chance"] == pytest.approx(1 - ours, abs=.002)
    assert bm.on_our_line(bet("over"), [row(8.5, 9., "away")], learned) is None and bm.on_our_line(bet("over"), [dict(row(14.5, 15.), under=None)], learned) is None


def test_a_bet_on_a_moved_line_is_stored_apart_from_the_real_last_odds_and_shown():
    db = world(late_line=14.5)
    db[COUNT_MODELS] = Table([average()])
    settle_bet365(db, NOW, dry_run=False)
    a, b = (next(r for r in db[BET365_RESULTS].rows if r["match_key"] == k) for k in "ab")
    assert a["closing_odds"] is None and a["closing_moved"]["line"] == 14.5 and "closing_moved" not in b
    shown = {r["matchKey"]: r for r in dispatch_get(db, "/api/v1/bets/bet365", {})[1]["bets"]}
    assert shown["a"]["closingMoved"] == dict(line=14.5, odds=a["closing_moved"]["odds"]) and shown["a"]["closingOdds"] is None and shown["b"]["closingMoved"] is None
    assert dispatch_get(db, "/api/v1/bets/bet365", {})[1]["summary"]["closed"] == 0  # worked out, so it is no last price that we beat
    # On an unmoved line nothing is worked out.
    still = world()
    still[COUNT_MODELS] = Table([average()])
    settle_bet365(still, NOW, dry_run=False)
    assert not any("closing_moved" in r for r in still[BET365_RESULTS].rows)


def test_bets_at_bet365_are_labelled_on_both_sides():
    base = dict(scope="home", line=13.5, odds=1.9, market_expected=13.4)
    for side, expected in (("over", 14.6), ("under", 12.3)):
        chance = over(13.5, expected, 1.3)
        bet = dict(base, side=side, expected=expected, probability=chance if side == "over" else 1 - chance)
        bet["ev"] = bet["probability"] * 1.9 - 1
        exact = am.safe_ev(bet, 1.3)
        # Between what we think it is worth and what it is worth if bet365 is right.
        assert am.safe_ev({**bet, "expected": 13.4}, 1.3) < exact < bet["ev"]
        row = dict(tip("a"), bet=bet)
        read = lambda **k: dispatch_get(dict(world(), **{BET365_TIPS: Table([row])}), "/api/v1/bets/bet365", k)[1]["bets"]
        # The first bets were stored without it, and get it from their own chance.
        assert read()[0]["safeEv"] == pytest.approx(exact, abs=1e-3)
        bet["safe_ev"] = -.01
        assert read()[0]["safeEv"] == -.01 and read(safe=["1"]) == []
        bet["safe_ev"] = .01
        assert len(read(safe=["1"])) == 1


def test_the_page_gets_bet365_apart_with_both_sides():
    db = world()
    settle_bet365(db, NOW, dry_run=False)
    status, body = dispatch_get(db, "/api/v1/bets/bet365", {})
    assert status == HTTPStatus.OK and body["counts"] == {"pending": 1, "settled": 2} and len(body["bets"]) == 3
    assert body["sides"]["under"]["won"] == 1 and body["sides"]["over"]["won"] == 0 and body["summary"]["profit"] == pytest.approx(-.1)
    (won,) = [b for b in body["bets"] if b["status"] == "won"]
    assert (won["book"], won["model"], won["homeTeamKey"], won["leagueName"], won["closingOdds"], won["minutesBefore"]) == ("bet365", "average_218", "l:1", "A-League", 1.8, 1440)
    few = dispatch_get(db, "/api/v1/bets/bet365", {"status": ["settled"], "limit": ["1"], "stat": ["totalShots"]})[1]
    assert len(few["bets"]) == 1 and few["hasMore"]
    assert dispatch_get(db, "/api/v1/bets/bet365", {"match": ["d"]})[1]["counts"] == {"pending": 1, "settled": 0}
    assert dispatch_get(db, "/api/v1/bets/bet365", {"stat": ["cornerKicks"]})[1]["bets"] == []
