from datetime import UTC, datetime, timedelta
import json
import zlib

import pytest

pytest.importorskip("pandas")

from scripts.forward_v2 import collect_other_books as job
from scripts.forward_v2.report_data_alarm import PARTS as NAMES
from tests.v2.test_other_books import Database, Table
from ullebets_v2.ev_model import team_shots_model as sm
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.odds import bet365_builder as bb, goal_bets, other_books as ob
from ullebets_v2.storage import collections as c
from ullebets_v2.verification.bet_alarm import PARTS

NOW = datetime(2027, 1, 2, 12, tzinfo=UTC)
hours = lambda n: timedelta(hours=n)  # noqa: E731
WHO, WHEN = "Both Teams Combined\u00acLeeds\u00acEverton", "Match\u00ac1st Half\u00ac2nd Half"


def side(name, part, *prices, **more):
    return dict(name=name, ti=part, pa=[dict(HA=line, decimal=odds, SU="0", **more) for line, odds in prices])


def answer(*groups, tab="Bet Builder", live=0):
    """The shape Bet365Data gave on 31 December 2026."""
    return dict(data=[dict(tab="Market", home="Leeds", away="Everton", live=live), dict(tab=tab, home="Leeds", away="Everton", live=live, mg=list(groups))])


def shots(*markets, name="Total Shots"):
    return dict(name=name, ld=WHO, rd=WHEN, ma=list(markets))


SOLD = answer(shots(side("Over", "0-0", ("26.5", "1.9000")), side("Under", "0-0", ("26.5", "1.8000"))))


# --- What an answer says ---------------------------------------------------------------------------------------------------

def test_every_part_of_the_match_is_told_apart():
    found = bb.prices(answer(shots(side("Over", "0-0", ("26.5", "1.9000"), ("27.5", "2.1000")), side("Under", "1-1", ("7.5", "1.8333")), side("Over", "2-2", ("5.5", "2.0000"))),
                             shots(side("Under", "2-0", ("3.5", "1.7000")), name="Total Shots on Target")))
    assert [(p["stat"], p["scope"], p["half"], p["line"], p["side"], p["odds"]) for p in found] == [
        ("totalShots", "all", None, 26.5, "over", 1.9), ("totalShots", "all", None, 27.5, "over", 2.1), ("totalShots", "home", "first", 7.5, "under", 1.8333),
        ("totalShots", "away", "second", 5.5, "over", 2.), ("shotsOnGoal", "away", None, 3.5, "under", 1.7)]


@pytest.mark.parametrize("odd", [
    shots(side("Over", "0-0", ("26.5", "1.9")), name="Corners"),
    shots(side("Exactly", "0-0", ("26.5", "1.9"))),
    shots(side("Over", "0-0", ("26", "1.9"))),
    shots(side("Over", "3-0", ("26.5", "1.9"))),
    shots(side("Over", None, ("26.5", "1.9"))),
    shots(side("Over", "0-0", ("26.5", "1.0"), ("", "1.9"), ("26.5", None))),
    dict(name="Total Shots", ld=None, rd=None, ma=[side("Over", "0-0", ("26.5", "1.9"))]),
])
def test_what_is_not_a_price_on_shots_is_left_out(odd):
    assert bb.prices(answer(odd)) == []


def test_closed_prices_other_tabs_and_matches_that_have_started_are_left_out():
    closed = side("Over", "0-0", ("26.5", "1.9"))
    closed["pa"][0]["SU"] = "1"
    fine = shots(side("Over", "0-0", ("26.5", "1.9")))
    assert bb.prices(answer(shots(closed))) == bb.prices(answer(fine, tab="Popular")) == bb.prices(answer(fine, live=1)) == bb.prices(dict(data=[])) == bb.prices({}) == []
    assert len(bb.prices(answer(fine))) == 1


# --- Which matches are read, and when --------------------------------------------------------------------------------------

def world(*matches, left=200, answers=None, accounts=None):
    """matches: (league, hours to kickoff). accounts: key -> calls left, or None without the plan."""
    links = [dict(match_key=f"m{i}", league_key=league, bet365_id=str(i), start_time=NOW + hours(start)) for i, (league, start) in enumerate(matches)]
    db, asked = Database(), []
    db[c.OTHER_BOOK_LINKS] = Table(links)
    db[c.FIXTURES_CANONICAL] = Table([dict(match_key=r["match_key"], status_type="notstarted") for r in links])
    plan = dict(accounts or dict(k=left))

    def transport(url, headers, timeout):
        key = headers["x-rapidapi-key"]
        if plan[key] is None:
            return ob.Answer(status=403, body=b"{}", headers={})
        plan[key] -= 1
        number = url.split("FI=")[1]
        asked.append(number)
        assert url == f"https://bet365data.p.rapidapi.com/events/{number}?FI={number}"
        return ob.Answer(status=200, body=json.dumps({**(answers or {}).get(number, SOLD), "fi": number}).encode(),
                         headers={"x-ratelimit-requests-remaining": str(plan[key]), "x-ratelimit-requests-reset": "86400"})

    def go(at=NOW):
        asked.clear()
        return bb.follow(db, list(plan), at, transport=transport, clock=lambda: at)
    return db, go, asked


def test_a_match_is_read_the_day_before_and_once_more_near_kickoff():
    db, go, asked = world(("serie-a", 30))
    assert (first := go())["read"] == dict(early=1, late=0) and first["calls"] == 1 and first["problem"] is None and "failed" not in first
    row = db[c.RAW_OTHER_BOOKS].rows[0]
    assert (row["source"], row["kind"], row["match_key"], row["start_time"], row["lines"], row["markets"]) == ("bet365data", "early", "m0", NOW + hours(30), 1, ["Total Shots"])
    assert json.loads(zlib.decompress(row["payload"])) == {**SOLD, "fi": "0"}
    assert go(NOW + hours(2))["calls"] == go(NOW + hours(20))["calls"] == 0
    assert go(NOW + hours(28))["read"] == dict(early=0, late=1) and asked == ["0"]
    assert go(NOW + hours(29))["calls"] == 0 and len(db[c.RAW_OTHER_BOOKS].rows) == 2


@pytest.mark.parametrize("start, due", [(37, (0, 0)), (36, (1, 0)), (12, (1, 0)), (11, (0, 0)), (2.5, (0, 1)), (10 / 60, (0, 1)), (.1, (0, 0))])
def test_the_two_windows(start, due):
    _, go, _ = world(("serie-a", start))
    assert tuple(go()["due"].values()) == due


def test_the_order_of_the_leagues():
    _, go, asked = world(("eredivisie", 20), ("serie-a", 20), ("premier-league", 20))
    go()
    assert asked == ["2", "1", "0"]


def test_a_match_without_shots_is_asked_for_again_after_eight_hours():
    db, go, asked = world(("serie-a", 34), answers={"0": answer()})
    assert go()["without_shots"] == 1
    assert go(NOW + hours(7))["calls"] == 0 and go(NOW + hours(8))["calls"] == 1


def test_postponed_matches_and_matches_without_a_number_are_not_read():
    db, go, asked = world(("serie-a", 20), ("serie-a", 20))
    db[c.FIXTURES_CANONICAL].rows[0]["status_type"] = "postponed"
    del db[c.OTHER_BOOK_LINKS].rows[1]["bet365_id"]
    assert go()["calls"] == 0


def test_the_second_reading_has_a_call_waiting():
    db, go, asked = world(*[("serie-a", 20)] * 6, left=ob.RESERVE[bb.BET365DATA] + 7)  # renewed within a day, so all but the reserve may be used
    said = go()
    assert said["read"]["early"] == 3 and said["left_today"] == 4  # a fourth match would leave three calls for four second readings
    seen = {r["match_key"][1:] for r in db[c.RAW_OTHER_BOOKS].rows}
    assert go(NOW + hours(18))["read"] == dict(early=0, late=4) and set(asked[:3]) == seen  # and the call that is left goes to a match not seen before


def test_those_seen_the_day_before_and_those_with_a_bet_come_first_near_kickoff():
    db, go, asked = world(*[("premier-league", 2)] * 3, ("serie-a", 2), ("serie-a", 2))
    db[c.RAW_OTHER_BOOKS] = Table([dict(raw_key="a", source=bb.BET365DATA, kind="early", match_key="m3", lines=9, fetched_at=NOW - hours(20), query=dict(FI="3"), quota={"x-ratelimit-requests-remaining": "200", "x-ratelimit-requests-reset": "86400"}, account=ob.account_id("k"))])
    db[c.TEAM_SHOT_TIPS] = Table([dict(match_key="m4", bet=dict(line=14.5)), dict(match_key="m0", bet=None)])
    assert go()["read"] == dict(early=0, late=5) and set(asked[:2]) == {"3", "4"}


def test_all_accounts_with_the_plan_are_used_and_the_others_are_left_alone_for_a_day():
    db, go, asked = world(*[("serie-a", 20)] * 3, accounts=dict(none=None, one=ob.RESERVE[bb.BET365DATA] + 3, two=200))
    said = go()
    assert said["read"]["early"] == 3 and said["problem"] is None
    rows = db[c.RAW_OTHER_BOOKS].rows
    assert [r["account"] for r in rows if r["kind"] == ob.REFUSED] == [ob.account_id("none")]
    assert {r["account"] for r in rows if r["kind"] == "early"} <= {ob.account_id("one"), ob.account_id("two")} and "none" not in json.dumps(rows, default=str)


def test_no_account_with_the_plan_is_told():
    db, go, _ = world(("serie-a", 20), accounts=dict(a=None, b=None))
    assert go()["failed"] == go(NOW + hours(2))["failed"] == "no account has the plan"


def test_shots_that_cannot_be_read_are_told():
    changed = answer(dict(name="Total Shots", ld="Both teams/Leeds/Everton", rd=WHEN, ma=[side("Over", "1-0", ("14.5", "1.9"))]))
    said = world(("serie-a", 20), answers={"0": changed})[1]()
    assert said["unreadable"] == 1 and "no line" in said["failed"]
    assert "failed" not in world(("serie-a", 20), ("serie-a", 20), answers={"0": changed})[1]()


# --- The last odds of the shot model ---------------------------------------------------------------------------------------

def bet(line=14.5, start=NOW + hours(2)):
    return dict(match_key="m0", bet365_id="77", observed_at=NOW - hours(20), match_start_time=start, bet=dict(scope="home", side="over", line=line, odds=2.))


def near(db, at, payload, kind="late"):
    db[c.RAW_OTHER_BOOKS].rows.append(dict(raw_key=f"{at}", source=bb.BET365DATA, kind=kind, match_key="m0", fetched_at=at, lines=len(bb.prices(payload)), payload=zlib.compress(json.dumps(payload).encode())))


def test_the_last_odds_come_from_bet365s_own_line():
    db = Database()
    home = lambda a, b: answer(shots(side("Over", "1-0", ("13.5", "1.6"), ("14.5", a)), side("Under", "1-0", ("13.5", "2.2"), ("14.5", b)), side("Over", "1-1", ("14.5", "9.0")), side("Under", "1-1", ("14.5", "1.01"))))  # noqa: E731
    near(db, NOW - hours(1), home("1.5", "2.4"))  # more than 150 minutes before kickoff
    near(db, NOW + hours(.5), home("1.7", "2.1"))
    near(db, NOW + hours(1), home("1.8", "1.95"))
    near(db, NOW + hours(1.5), answer())  # holds no shots
    near(db, NOW + hours(1.98), home("1.2", "4.0"))  # after the last minute that counts
    said = goal_bets._last_at_bet365(db, bet(), goal_bets.TEAM_SHOTS)
    assert said["closing_odds"] == 1.8 and said["closing_chance"] == pytest.approx(.5 + (1 / 1.8 - 1 / 1.95) / 2) and "closing_moved" not in said


def test_without_that_reading_the_other_source_answers_as_before():
    db = Database()
    price = lambda side, odds: dict(header="1", handicap=f"{side} 16.5", odds=odds)  # noqa: E731
    payload = dict(results=[dict(main=dict(sp=dict(team_shots=dict(odds=[price("Over", "1.8"), price("Under", "1.95")]))))])
    db[c.RAW_OTHER_BOOKS].rows.append(dict(raw_key="b", source="bet365", query=dict(FI="77"), fetched_at=NOW + hours(1), payload=zlib.compress(json.dumps(payload).encode())))
    said = goal_bets._last_at_bet365(db, bet(), goal_bets.TEAM_SHOTS)
    assert said["closing_odds"] is None and said["closing_moved"]["line"] == 16.5 and 0 < said["closing_chance"] < 1
    near(db, NOW + hours(1), SOLD)  # only the whole match: nothing on the home team
    assert goal_bets._last_at_bet365(db, bet(), goal_bets.TEAM_SHOTS)["closing_moved"]["line"] == 16.5


def test_the_job_and_the_alarm_know_it():
    source = open(job.__file__, encoding="utf-8").read()
    assert source.index("bet365_builder.follow(") < source.index("bet365_track.track(")
    assert "bet365_builder" in PARTS and set(PARTS) <= set(NAMES)
    assert over(14.5, 14., sm.SPREAD["home"]) < .5
