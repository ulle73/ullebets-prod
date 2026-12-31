from datetime import timedelta
from http import HTTPStatus
import json
import zlib

import pytest

pytest.importorskip("pandas")

from tests.v2.test_bet365_bets import Table
from tests.v2.test_goal_model_bets import event, raw
from tests.v2.test_other_books import NOW, Database
from ullebets_v2.ev_model import fresh_goals_model as fm
from ullebets_v2.odds import fresh_goals as fg, goal_bets
from ullebets_v2.odds.other_books import Answer
from ullebets_v2.read_api.http import _cache_policy, dispatch_get
from ullebets_v2.read_api.leaderboard import _row
from ullebets_v2.storage import collections as c

KICKOFF = NOW + timedelta(hours=5)
SECRET = "a-key-nobody-may-see"


def fixture(n, league="premier-league", start=KICKOFF):
    return dict(match_key=f"sofascore:{n}", start_time=start, league_key=league, league_name="L", home_team_key=f"h{n}", away_team_key=f"a{n}", home_team_name=f"Home {n}", away_team_name=f"Away {n}")


def market(over, under, number=1010, changed=NOW - timedelta(hours=1), **more):
    player = lambda price: dict(players={"0": dict(active=True, price=price, changedAt=changed.isoformat())})  # noqa: E731
    return {str(number): dict(marketActive=True, outcomes={str(number): player(over), str(number + 1): player(under)}, **more)}


def answer(book, markets, start=KICKOFF, **more):
    """The matches in markets (number -> its markets) as OddsPapi answers for one bookmaker."""
    return [dict(fixtureId=f"id{n}", startTime=start.isoformat(), bookmakerOdds={book: dict(bookmakerIsActive=True, suspended=False, bookmakerFixtureId=str(1000 + n), markets=m, **more)}) for n, m in markets.items()]


def account(limit=250, count=41, **more):
    return dict(email="someone", api_key=SECRET, current_subscription_id=7,
                subscriptions=[dict(subscription_id=7, is_active=True, request_limit=limit, request_count=count, valid_from=(NOW - timedelta(days=10)).isoformat(), **more)])


class Source:
    """Answers like OddsPapi and remembers what was asked."""
    def __init__(self, ours=None, sharp=None, status=200, **used):
        self.answers = dict(bet365=ours if ours is not None else {n: market(2.2, 1.7) for n in range(8)}, pinnacle=sharp if sharp is not None else {n: market(1.95, 1.95) for n in range(8)})
        self.status, self.used, self.asked = status, used, []

    def __call__(self, url, headers, timeout):
        assert url.startswith(fg.HOST) and SECRET in url
        self.asked.append(url)
        if "/account" in url:
            return Answer(200, {}, json.dumps(account(**self.used)).encode())
        book = next(b for b in self.answers if f"bookmaker={b}&" in url)
        return Answer(self.status, {}, json.dumps(answer(book, self.answers[book])).encode())


def world(matches=8, league="premier-league", linked=True, start=KICKOFF):
    rows = [fixture(n, league, start) for n in range(matches)]
    return Database({c.FIXTURES_CANONICAL: Table(rows), c.FRESH_GOAL_TIPS: Table(), c.FRESH_GOAL_RESULTS: Table(), c.FRESH_CORNER_TIPS: Table(), c.FRESH_CORNER_RESULTS: Table(), c.RAW_OTHER_BOOKS: Raw(),
                     c.OTHER_BOOK_LINKS: Table([dict(match_key=r["match_key"], fixture_id=f"id{n}", bet365_id=str(1000 + n), pinnacle_id=1000 + n) for n, r in enumerate(rows)] if linked else [])})


class Raw(Table):
    def insert_many(self, rows, ordered=True):
        super().insert_many(rows, ordered)


def go(db, source=None, at=NOW, key=SECRET, write=True, slept=None):
    return fg.run(db, key, at, write=write, transport=source or Source(), clock=lambda: at, sleep=(slept if slept is not None else []).append)


def test_one_reading_is_two_calls_and_gives_one_bet_a_match():
    db, source = world(), Source()
    report, rows = go(db, source)
    assert report == dict(matches=8, leagues=["premier-league"], calls=2, left_today=30, compared=8, bets=8, corner_matches=0, corner_bets=0, team_matches=0, team_bets=0, half_matches=0, half_bets=0, shot_matches=0, shot_bets=0, problem=None)
    assert [("/account" in u, "bookmaker=pinnacle" in u, "tournamentIds=17&" in u) for u in source.asked] == [(True, False, False), (False, True, True), (False, False, True)]
    tip = db[c.FRESH_GOAL_TIPS].find_one({"match_key": "sofascore:3"})
    assert (tip["_id"], tip["bet365_id"], tip["pinnacle_id"], tip["fixture_id"], tip["home_team_name"]) == ("fresh_goals_v1:sofascore:3", "1003", 1003, "id3", "Home 3")
    bet = tip["bet"]
    assert (bet["side"], bet["line"], bet["odds"], bet["other_odds"], bet["scope"]) == ("over", 2.5, 2.2, 1.95, "all") and bet["probability"] == pytest.approx(.5) and bet["ev"] == pytest.approx(.1)
    assert bet["changed_at"]["bet365"] == NOW - timedelta(hours=1) and tip["compared"] == 2 and tip["match_start_time"] == KICKOFF


def test_the_key_is_neither_stored_nor_shown():
    db = world()
    report, rows = go(db)
    kept = [zlib.decompress(r["payload"]).decode() for r in db[c.RAW_OTHER_BOOKS].rows]
    assert len(kept) == 2 and SECRET not in repr((report, rows, db[c.RAW_OTHER_BOOKS].rows, kept)) and "someone" not in repr(db)


def test_a_dry_run_stores_nothing():
    db = world()
    assert go(db, write=False)[0]["bets"] == 8 and not db[c.RAW_OTHER_BOOKS].rows and not db[c.FRESH_GOAL_TIPS].rows


def test_a_match_is_read_again_after_three_hours_and_keeps_its_first_bet():
    db, source = world(), Source()
    go(db, source)
    assert go(db, source, NOW + timedelta(hours=1))[0]["calls"] == 0 and len(source.asked) == 3
    better = Source(ours={n: market(2.6, 1.5) for n in range(8)})
    report, _ = go(db, better, NOW + timedelta(hours=3, minutes=1))
    assert report["calls"] == 2 and report["bets"] == 0 and {t["bet"]["odds"] for t in db[c.FRESH_GOAL_TIPS].rows} == {2.2}


def test_a_match_compared_without_a_bet_can_get_one_later():
    db = world()
    assert go(db, Source(ours={n: market(1.9, 1.9) for n in range(8)}))[0]["bets"] == 0
    assert {t["_id"].rpartition(":")[2] for t in db[c.FRESH_GOAL_TIPS].rows} == {"seen"} and not any(t["bet"] for t in db[c.FRESH_GOAL_TIPS].rows)
    assert go(db, at=NOW + timedelta(hours=3, minutes=1))[0]["bets"] == 8


@pytest.mark.parametrize("matches, start", [(7, KICKOFF), (8, NOW + timedelta(minutes=50)), (8, NOW + timedelta(hours=11))])
def test_nothing_is_asked_when_too_few_matches_wait(matches, start):
    source = Source()
    assert go(world(matches, start=start), source)[0]["leagues"] == [] and not source.asked


def test_the_five_leagues_with_most_matches_are_read():
    leagues = {"premier-league": 1, "championship": 4, "league-one": 5, "bundesliga": 2, "serie-a": 3, "ligue-2": 2}
    matches = {f"{league}{n}": dict(start_time=KICKOFF, league_key=league) for league, many in leagues.items() for n in range(many)}
    assert fg.due(matches, {}, NOW) == ["league-one", "championship", "serie-a", "bundesliga", "ligue-2"]
    read = {key: NOW - timedelta(hours=2) for key in matches if key.startswith("league-one")}
    assert "league-one" not in fg.due(matches, read, NOW) and len(set(fg.TOURNAMENTS.values())) == len(fg.TOURNAMENTS) == 20


def test_the_calls_last_until_the_plan_is_renewed():
    # 20 days left: 199 calls are 10 a day, and three times that on one day.
    assert fg.share(account(), 0, NOW) == 30 and fg.share(account(count=51), 10, NOW) == 20 and fg.share(account(count=71), 30, NOW) == 0
    assert fg.share(account(count=239), 0, NOW) == 1 and fg.share(account(count=245), 0, NOW) == 0 and fg.share({}, 0, NOW) == 0 and fg.share(account(limit=None), 0, NOW) == 0
    source = Source(count=239)
    assert go(world(), source)[0]["calls"] == 0 and len(source.asked) == 1


def test_a_failed_answer_is_told_and_does_not_count_as_read():
    db = world()
    report, rows = go(db, Source(status=429))
    assert report["problem"] == "pinnacle: status 429" and report["calls"] == 1 and not rows and db[c.RAW_OTHER_BOOKS].rows[0]["matches"] == []
    assert go(db, at=NOW + timedelta(hours=1))[0]["bets"] == 8
    assert go(world(), key=None)[0]["problem"] == "no key"


def test_it_waits_between_the_bookmakers_and_after_a_refusal():
    class Busy(Source):
        def __call__(self, url, headers, timeout):
            found = super().__call__(url, headers, timeout)
            return Answer(429, {}, b"") if "bet365" in url and sum("bet365" in u for u in self.asked) < 3 else found
    slept = []
    assert go(world(), Busy(), slept=slept)[0]["bets"] == 8 and slept == [5, 15, 30]
    slept.clear()
    assert go(world(), slept=slept)[0]["bets"] == 8 and slept == [5]


def test_closed_prices_are_left_out():
    shut = market(2.2, 1.7)
    shut["1010"]["outcomes"]["1011"]["players"]["0"]["active"] = False
    found = lambda rows: [len(r["prices"]) for r in fg.trimmed(rows, "bet365")]  # noqa: E731
    assert found(answer("bet365", {1: shut})) == [1] and found(answer("bet365", {1: {**market(2.2, 1.7), "999": {}}})) == [2]
    assert found(answer("bet365", {1: {"1010": {**market(2.2, 1.7)["1010"], "marketActive": False}}})) == [0] and fg.trimmed(answer("pinnacle", {1: market(2, 2)}), "bet365") == []
    suspended = answer("bet365", {1: market(2.2, 1.7)})
    suspended[0]["bookmakerOdds"]["bet365"]["suspended"] = True
    assert fg.trimmed(suspended, "bet365") == []
    assert go(world(), Source(ours={n: shut for n in range(8)}))[0]["compared"] == 0  # one side alone is no line


def test_corners_are_kept_and_the_goal_model_never_bets_on_them():
    both = lambda over, under: {n: market(over, under, 10803) for n in range(8)}  # noqa: E731
    db = world()
    assert go(db, Source(both(2.4, 1.6), both(1.95, 1.95)))[0]["compared"] == 0 and not db[c.FRESH_GOAL_TIPS].rows
    assert json.loads(zlib.decompress(db[c.RAW_OTHER_BOOKS].rows[0]["payload"]))[0]["prices"][0][:4] == ["cornerKicks", "all", 9.5, "over"]
    assert fg.OVERS["1022"] == ("goals", "all", 8.5) and fg.OVERS["101472"] == ("cornerKicks", "away", .5) and fg.OVERS["10843"] == ("cornerKicks", "all", 19.5)


def test_a_match_is_known_by_its_numbers_and_never_when_they_disagree_or_the_kickoff_does():
    rows = lambda **more: dict(bet365=[dict(dict(fixture="x", number="1", start=KICKOFF.isoformat(), prices=[]), **more)], pinnacle=[dict(fixture="x", number="9", start=KICKOFF.isoformat(), prices=[])])  # noqa: E731
    a, b = dict(start_time=KICKOFF, numbers={("bet365", "1")}), dict(start_time=KICKOFF, numbers={("pinnacle", "9")})
    assert set(fg.paired(rows(), dict(a=a))) == set(fg.paired(rows(), dict(a=b))) == {"a"}
    assert fg.paired(rows(), dict(a=a, b=b)) == {} and fg.paired(rows(start=(KICKOFF + timedelta(hours=1)).isoformat()), dict(a=a)) == {} and fg.paired(rows(number="2"), dict(a=a)) == {}


def test_a_match_without_numbers_is_found_by_name_in_pinnacles_answers():
    db = world(1, linked=False)
    db[c.FIXTURES_CANONICAL].rows[0].update(home_team_name="Aston Villa", away_team_name="Leeds United")
    assert fg.linked(db, NOW) == {}
    db[c.RAW_OTHER_BOOKS].rows.append(raw("p1", "pinnacle", NOW - timedelta(hours=1), dict(events=[{**event(number=1000), "starts": KICKOFF.strftime("%Y-%m-%dT%H:%M:%SZ")}])))
    assert fg.linked(db, NOW)["sofascore:0"]["numbers"] == {("pinnacle", "1000")}


@pytest.mark.parametrize("change", [dict(status_type="postponed"), dict(league_key="mls"), dict(start_time=NOW + timedelta(minutes=30)), dict(start_time=NOW + timedelta(hours=80))])
def test_matches_that_cannot_be_bet_on_are_not_followed(change):
    db = world(1)
    assert len(fg.linked(db, NOW)) == 1
    db[c.FIXTURES_CANONICAL].rows[0].update(change)
    assert fg.linked(db, NOW) == {}


def test_only_half_lines_between_the_odds_limits_and_worth_two_percent():
    price = lambda over, under: dict(over=dict(odds=over, changed=None), under=dict(odds=under, changed=None))  # noqa: E731
    pick = lambda ours, sharp, line=2.5: [b["odds"] for b in goal_bets.gm.options(fm.compared({("all", line): price(*ours)}, {("all", line): price(*sharp)}, NOW, NOW))]  # noqa: E731
    assert pick((2.2, 1.7), (1.95, 1.95)) == [2.2] and pick((2.03, 1.7), (1.95, 1.95)) == [] and pick((2.2, 1.7), (1.95, 1.95), 2.0) == [] and pick((4.5, 1.1), (4., 1.25)) == []
    assert fm.compared({("all", 2.5): price(2.2, 1.7)}, {("all", 3.5): price(1.95, 1.95)}, NOW, NOW) == []


def test_bets_are_graded_with_pinnacles_last_odds_and_shown_on_the_page():
    db = world()
    go(db)
    db[c.RAW_OTHER_BOOKS].rows.append(raw("p9", "pinnacle", KICKOFF - timedelta(hours=1), dict(events=[{**event(over=1.8, under=2.12, number=1000), "starts": KICKOFF.strftime("%Y-%m-%dT%H:%M:%SZ")}])))
    db[c.MATCH_RESULTS_CANONICAL].rows += [dict(match_key="sofascore:0", status_type="finished", home_score=2, away_score=1), dict(match_key="sofascore:1", status_type="finished", home_score=1, away_score=0)]
    later = KICKOFF + timedelta(hours=6)
    assert goal_bets.settle(db, later, dry_run=False, kind=goal_bets.FRESH)["graded"] == 2
    won = db[c.FRESH_GOAL_RESULTS].find_one({"match_key": "sofascore:0"})
    assert won["won"] and won["profit"] == pytest.approx(1.2) and won["judge_says"]["chance"] == pytest.approx(goal_bets.gm.chances("all", dict(over=1.8, under=2.12))["over"]) and won["closing_odds"] is None
    status, body = dispatch_get(db, "/api/v1/bets/fresh-goals", {})
    assert status == HTTPStatus.OK and body["summary"]["bets"] == 8 and body["summary"]["settled"] == 2 and body["firstRead"] == 50 and body["worth"]["bets"] == 1 and set(body["markets"]) == {"total"}
    assert _cache_policy("/api/v1/bets/fresh-goals") is not None


def test_topplistan_measures_these_bets_by_pinnacles_last_odds():
    tip = dict(_id="x", version=fm.VERSION, match_key="m", stat_key="goals", match_start_time=KICKOFF, bet=dict(book="bet365", odds=2.2, ev=.1))
    value = lambda **more: _row(tip, dict(profit=1.2, closing_odds=None, closing_chance=None, **more), "bet365")["worth"]  # noqa: E731
    assert value(judge_says=dict(chance=.5)) == pytest.approx(.1) and value(judge_says=None) is None
    assert _row({**tip, "version": "goals_v1"}, dict(profit=1.2, closing_odds=None, closing_chance=None, judge_says=dict(chance=.5)), "bet365")["worth"] is None


def test_the_step_runs_after_the_others_and_gets_its_key():
    job, runner = (open(f".github/workflows/{n}", encoding="utf-8").read() for n in ("collect-other-books.yml", "v2-python-job.yml"))
    assert job.index("place_goal_bets.py") < job.index("read_fresh_goals.py") and "ODDSPAPI_KEY: ${{ secrets.ODDSPAPI_KEY }}" in runner
