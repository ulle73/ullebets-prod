from datetime import timedelta

import pytest

from scripts.forward_v2 import report_data_alarm as report
from tests.v2.test_data_alarm import database
from tests.v2.test_data_alarm import NOW as WHEN
from tests.v2.test_other_books import NOW, Database
from ullebets_v2.ev_model.count_bet_rules import AVERAGE
from ullebets_v2.storage import collections as c
from ullebets_v2.verification import bet_alarm as ba
from ullebets_v2.verification.data_alarm import read_data_alarm


class Runs(list):
    """The latest runs of a job, newest first."""
    def find(self, query, projection=None, sort=None, limit=0):
        return self[:limit]


def world():
    db = Database()
    db[c.JOB_RUNS] = Runs()
    return db


def bet(db, key, hours=13, table=c.BET365_TIPS, result=None, line=9.5, match=c.FIXTURES_CANONICAL, status="notstarted", start=None, stage="1d", name=None, odds=1.9, **more):
    """A bet on a match that began this many hours ago. result: what the grading stored."""
    at, name = NOW - timedelta(hours=hours), name or f"{table}:{key}:{line}"
    value = dict(scope="all", side="over", line=line, odds=odds, **more) if odds else None
    db[table].rows.append(dict(_id=name, version="v", match_key=key, stat_key="cornerKicks", stage=stage, observed_at=at - timedelta(hours=30), match_start_time=at, bet=value))
    if match and key not in {r["match_key"] for r in db[match].rows}:
        db[match].rows.append(dict(match_key=key, start_time=start or at, status_type=status, home_team_name="Hull", away_team_name="Leeds"))
    if result is not None:
        db[ba.TABLES[table][0]].rows.append(dict(_id=name, **result))


def read(db):
    return ba.read_bet_alarm(db, NOW)


def waiting(**more):
    db = world()
    bet(db, "a", **more)
    return [(r["match"], r["bets"]) for r in read(db)["ungraded"]]


@pytest.mark.parametrize("table", ba.TABLES)
def test_a_bet_of_any_model_that_is_never_graded_is_reported(table):
    assert waiting(table=table) == [("Hull - Leeds", 1)] and waiting(table=table, result=dict(closing_odds=1.8)) == []


def test_a_bet_gets_the_time_the_grading_needs():
    assert waiting(hours=11.9) == [] and waiting(hours=80) == []
    assert waiting(hours=17, match=c.STYLE_MATCHES, table=c.STYLE_TIPS) == [] and waiting(hours=19, match=c.STYLE_MATCHES, table=c.STYLE_TIPS) == [("Hull - Leeds", 1)]
    assert waiting(hours=17, match=c.CORNER_MATCHES) == [] and waiting(hours=19, match=c.CORNER_MATCHES) == [("Hull - Leeds", 1)]
    assert waiting(status="postponed") == waiting(start=NOW - timedelta(hours=2)) == waiting(odds=None) == []
    assert waiting(match=None) == [("None - None", 1)]


def test_a_later_decision_that_the_grading_skips_is_not_missed():
    db = world()
    for minute in (20, 10):
        bet(db, "a", table=c.COUNT_TIPS, stage="last", name=f"{minute}")
    db[c.COUNT_TIPS].rows[1]["observed_at"] += timedelta(minutes=10)
    db[c.COUNT_RESULTS].rows.append(dict(_id="20", closing_odds=None))
    assert read(db)["ungraded"] == []


def rounds(missing, bets=10, known=dict(closing_odds=1.8), **more):
    db = world()
    for i in range(bets):
        bet(db, f"m{i}", result=dict(closing_odds=None) if i < missing else known, **more)
    return [(r["book"], r["corner_leagues"], r["missing"], r["bets"]) for r in read(db)["last_odds"]]


def test_last_odds_are_reported_when_most_bets_at_a_bookmaker_lack_them():
    assert rounds(6) == [("bet365", False, 6, 10)] and rounds(5) == rounds(9, bets=9) == []
    assert rounds(5, known=dict(closing_odds=None, closing_moved=dict(line=10.5, chance=.5, odds=1.9))) == []
    assert rounds(6, table=c.COUNT_TIPS) == [("unibet", False, 6, 10)] and rounds(10, table=c.COUNT_TIPS, stage="last") == []
    assert rounds(7, table=c.PINNACLE_TIPS, match=c.CORNER_MATCHES, book="unibet") == [("unibet", True, 7, 10)]
    # Primeira Liga is followed for corners too. A bet of the model for shots on target there is not one of the corner leagues.
    assert rounds(7, table=c.STYLE_TIPS, match=c.CORNER_MATCHES) == [("unibet", False, 7, 10)]


def test_the_same_bet_of_two_models_is_one_bet():
    db = world()
    for i in range(6):
        for table in (c.PINNACLE_TIPS, c.DISAGREEMENT_TIPS):
            bet(db, f"m{i}", table=table, book="bet365", result=dict(closing_odds=None))
    assert read(db)["last_odds"] == [] and read(db)["checked"] == 12


def test_a_step_that_fails_three_times_in_a_row_is_reported():
    def parts(*failed):
        db = world()
        db[c.JOB_RUNS] = Runs(dict(metrics=dict(corner_leagues=dict(failed="KeyError") if f else dict(matches=dict(seen=0, failed=2)), bet365_track=dict(due=0))) for f in failed)
        return read(db)["failed_parts"]
    assert parts(1, 1, 1) == ["corner_leagues"] and parts(1, 1, 0) == parts(1, 1) == parts() == [] and set(ba.PARTS) == set(report.PARTS)


def test_the_alarm_and_its_issue_say_it_in_words():
    db = database(final=False)
    db[c.BET365_TIPS].append(dict(_id="t", version=AVERAGE, match_key="m", stat_key="cornerKicks", stage="1d", observed_at=WHEN - timedelta(days=1), match_start_time=WHEN - timedelta(hours=13), bet=dict(odds=2)))
    db["fixtures_canonical"][0]["start_time"] = WHEN - timedelta(hours=13)
    db["market_snapshots"][0]["snapshot_time"] = WHEN - timedelta(hours=13, minutes=10)
    alarm = read_data_alarm(db, now=WHEN)
    assert [r["missing"] for r in alarm["problems"]] == [["result"]] and alarm["bets"]["ungraded"] == []  # said once
    db["match_results_canonical"].append(dict(match_key="m", home_score=1, away_score=0))
    alarm = read_data_alarm(db, now=WHEN)
    assert alarm["status"] == "alarm" and alarm["problems"] == [] and "**A - B** (2026-12-20 23:00 UTC): 1 spel är inte rättade" in report.body(alarm)
    text = report.body({**alarm, "bets": dict(ungraded=[], failed_parts=["corner_leagues"], last_odds=[dict(book="bet365", corner_leagues=True, bets=12, missing=8)])})
    assert "**bet365 i hörnligorna**: 8 av 12 rättade spel" in text and "**Hörnligorna** har" in text and "misslyckats" in text
    assert report.body({k: v for k, v in alarm.items() if k != "bets"})
