from datetime import timedelta
from http import HTTPStatus
import os
from pathlib import Path
import shutil
import subprocess

import pytest
import yaml

pytest.importorskip("pandas")

from scripts.forward_v2 import place_locks as job
from scripts.forward_v2.settle_count_bets import settle_locks
from tests.v2.test_bet365_bets import Table
from tests.v2.test_other_books import KEY, NOW, START, Database, fixture
from ullebets_v2.automation import render_workflow_command
from ullebets_v2.ev_model import lock_model as lm
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.odds.lock_readings import load_readings
from ullebets_v2.read_api.http import _cache_policy, dispatch_get
from ullebets_v2.read_api.lock_bets import read_lock_bets
from ullebets_v2.storage.collections import (
    BET365_TIPS, COUNT_TIPS, FIXTURES_CANONICAL, LOCK_FINDS, LOCK_RESULTS, LOCK_TIPS, MARKET_SNAPSHOTS, MATCH_RESULTS_CANONICAL, MATCH_STATS_CANONICAL, OTHER_BOOK_PRICES,
)
from ullebets_v2.storage.indexes import build_core_index_plan

STAT = "shotsOnGoal"
HOUR = timedelta(hours=1)
BET = dict(scope="home", side="over", line=4.5, book="unibet", odds=2.2, probability=.5, ev=.1, expected=5., market_expected=4.6, spread=1.2)
AFTER = START + 5 * HOUR
GIT_BASH = Path("C:/Program Files/Git/bin/bash.exe")
BASH = str(GIT_BASH) if os.name == "nt" and GIT_BASH.exists() else shutil.which("bash")


def quote(line, odds, under=None, mean=5., market=4.6, scope="home"):
    return dict(scope=scope, line=line, over=odds, under=under, market_mean=market, mean=mean, blend_mean=mean, blend=over(line, mean, 1.2))


def reading(at, line, odds, book="bet365", side="under", scope="home"):
    return dict(at=at, book=book, rows={(scope, line): {side: odds, lm.OTHER[side]: 1.7}})


def tip(at=NOW - HOUR, quotes=None, stat=STAT, version="average_218", key=KEY, stage="1d"):
    return dict(_id=f"{version}:{key}:{stat}:{stage}", version=version, model_key="average_218:x", match_key=key, stat_key=stat, stage=stage, observed_at=at, match_start_time=START,
                quotes=quotes if quotes is not None else [quote(3.5, 1.4), quote(4.5, 2.2), quote(5.5, 3.9)])


def bet365(at, line=4.5, under=2.1, moment="track", stat=STAT):
    return dict(match_key=KEY, book="bet365", moment=moment, fetched_at=at, ladders={stat: [dict(scope="home", line=line, over=1.7, under=under)]})


def world(tips=(), more=()):
    return Database({COUNT_TIPS: Table(tips), FIXTURES_CANONICAL: Table([fixture()]), LOCK_RESULTS: Table(), OTHER_BOOK_PRICES: Table(more)})


def played(db, home=6, away=2):
    db[MATCH_RESULTS_CANONICAL] = Table([dict(match_key=KEY, status_type="finished", home_score=1, away_score=0)])
    db[MATCH_STATS_CANONICAL] = Table([dict(match_key=KEY, stat_key=STAT, period="ALL", scope=s, actual_value=v, home_value=home, away_value=away, total_value=home + away)
                                       for s, v in (("home", home), ("away", away), ("all", home + away))])
    return db


# --- The first bet

def test_only_the_line_nearest_an_even_chance_is_played():
    # 5.5 is worth far more, but bet365 would not sell the other side of it.
    bet = lm.first_bet([quote(3.5, 1.4), quote(4.5, 2.2), quote(5.5, 3.9)], "unibet")
    assert (bet["line"], bet["side"], bet["book"]) == (4.5, "over", "unibet") and bet["spread"] == pytest.approx(1.2) and bet["ev"] > 0
    assert lm.first_bet([quote(4.5, 1.5)], "unibet") is None and lm.first_bet([], "unibet") is None


def test_the_nearest_line_follows_the_bookmaker_and_not_us():
    assert lm.nearest_even([quote(4.5, 2.2, mean=7., market=4.6), quote(6.5, 3.5, mean=7., market=4.6)])[0]["line"] == 4.5


def test_under_is_played_where_it_is_sold():
    bet = lm.first_bet([quote(4.5, 1.8, 2.2, mean=4., market=4.6)], "bet365")
    assert bet["side"] == "under" and bet["odds"] == 2.2 and bet["probability"] == pytest.approx(1 - over(4.5, 4., 1.2))
    assert lm.first_bet([quote(4.5, 1.8, None, mean=4., market=4.6)], "unibet") is None


# --- The lock

def test_a_lock_gives_the_same_whichever_side_wins():
    lock = lm.find_lock(BET, NOW, START, [reading(NOW + HOUR, 4.5, 2.1)])
    assert lock["side"] == "under" and lock["stake"] == pytest.approx(2.2 / 2.1) and lock["share"] == pytest.approx(1 / (1 / 2.2 + 1 / 2.1) - 1)
    results = [lm.profit(BET, lock, actual) for actual in (0, 4, 5, 12)]
    assert results == pytest.approx([lock["profit"]] * 4) and lock["profit"] == pytest.approx(lock["share"] * (1 + lock["stake"])) and lock["profit"] > 0


def test_both_bets_can_win_between_the_lines_and_never_both_lose():
    higher = lm.find_lock(BET, NOW, START, [reading(NOW + HOUR, 5.5, 2.)])
    assert lm.profit(BET, higher, 5) == pytest.approx(1.2 + higher["stake"]) and lm.profit(BET, higher, 4) == pytest.approx(lm.profit(BET, higher, 6)) == pytest.approx(higher["profit"])
    assert lm.find_lock(BET, NOW, START, [reading(NOW + HOUR, 3.5, 2.6)]) is None
    under = dict(BET, side="under")
    assert lm.find_lock(under, NOW, START, [reading(NOW + HOUR, 3.5, 2., side="over")])["line"] == 3.5 and lm.find_lock(under, NOW, START, [reading(NOW + HOUR, 5.5, 2.4, side="over")]) is None


def test_the_first_good_reading_decides_and_not_the_best_one():
    seen = [reading(NOW + 3 * HOUR, 4.5, 2.3), reading(NOW + 2 * HOUR, 4.5, 2.05), reading(NOW + HOUR, 4.5, 1.8)]
    assert lm.find_lock(BET, NOW, START, seen)["odds"] == 2.05


def test_what_is_not_a_lock():
    enough = lm.needed_odds(2.2)
    assert lm.safe_share(2.2, enough) == pytest.approx(lm.LIMIT)
    assert lm.find_lock(BET, NOW, START, [reading(NOW + HOUR, 4.5, enough + .001)]) and not lm.find_lock(BET, NOW, START, [reading(NOW + HOUR, 4.5, enough - .001)])
    # Before the bet, after kickoff, another team, a wrong price, the same side, a whole line.
    for r in (reading(NOW, 4.5, 2.1), reading(START, 4.5, 2.1), reading(NOW + HOUR, 4.5, 2.1, scope="away"), reading(NOW + HOUR, 4.5, 5.), reading(NOW + HOUR, 4.5, 2.6, side="over"), reading(NOW + HOUR, 5., 2.1)):
        assert lm.find_lock(BET, NOW, START, [r]) is None


def test_the_worth_by_the_last_odds_has_no_margin():
    chance = over(4.5, 5.5, 1.2)
    last = dict(at=START - HOUR, book="bet365", rows={("home", 5.5): dict(over=1 / (over(5.5, 5.5, 1.2) + .04), under=1 / (1 - over(5.5, 5.5, 1.2) + .04))})
    only_over = dict(at=START - HOUR / 2, book="unibet", rows={("home", 4.5): dict(over=1.5, under=None)})
    assert lm.worth(BET, START, [last, only_over, reading(NOW, 4.5, 2.)]) == pytest.approx(chance * 2.2 - 1, abs=1e-3)
    assert lm.worth(BET, START, [only_over]) is None


# --- The job

def test_the_first_decision_with_a_bet_is_placed_once():
    first, second = tip(NOW - 2 * HOUR, [quote(4.5, 1.5)], stage="2d"), tip(NOW - HOUR)
    db = world([second, first, tip(version="count_model_v1", at=NOW - 9 * HOUR)])
    (row,) = job.place(db, NOW, write=True)
    assert row["tip_key"] == second["_id"] and row["observed_at"] == NOW - HOUR and not row["placed_late"] and row["home_team_name"] == "Aston Villa"
    assert job.place(db, NOW, write=True) == [] and len(db[LOCK_TIPS].rows) == 1


def test_bets_on_old_odds_are_marked():
    assert job.place(world([tip(NOW - 4 * HOUR)]), NOW, write=False)[0]["placed_late"]


def test_shots_started_matches_and_leagues_without_bet365_are_left_out():
    assert job.place(world([tip(stat="totalShots")]), NOW, write=False) == [] and job.place(world([tip()]), START + HOUR, write=False) == []
    db = world([tip()])
    db[FIXTURES_CANONICAL].rows[0]["league_key"] = "another"
    assert job.place(db, NOW, write=False) == []


def test_bet365_can_be_first():
    db = world()
    db[BET365_TIPS] = Table([tip(quotes=[quote(4.5, 1.8, 2.2, mean=4.)], version="average_218_bet365")])
    assert job.place(db, NOW, write=False)[0]["bet"]["book"] == "bet365"


def test_a_lock_is_stored_once_and_a_dry_run_stores_nothing():
    db = world([tip()], [bet365(NOW - HOUR / 2)])
    tips = job.place(db, NOW, write=False)
    assert len(job.lock(db, NOW, write=False, extra=tips)) == 1 and not db[LOCK_TIPS].rows and not db[LOCK_FINDS].rows
    job.place(db, NOW, write=True)
    assert job.lock(db, NOW, write=True)[0]["lock"]["book"] == "bet365" and job.lock(db, NOW, write=True) == [] and len(db[LOCK_FINDS].rows) == 1


def test_only_odds_read_before_kickoff_are_used():
    db = world(more=[bet365(NOW, moment="closing"), bet365(NOW, moment="late"), bet365(NOW - 3 * HOUR)])
    capture = dict(match_key=KEY, stat_key="cornerKicks", period="ALL", scope="total", line=9.5, over_odds=1.9, under_odds=1.9, snapshot_time=NOW, snapshot_key="s")
    db[MARKET_SNAPSHOTS] = Table([capture, dict(capture, line=10.5, invalid_for_model=True)])
    found = load_readings(db, [KEY], NOW - HOUR)
    assert len(found[KEY, STAT]) == 1 and found[KEY, "cornerKicks"][0]["rows"] == {("all", 9.5): dict(over=1.9, under=1.9)}


# --- Grading and page

def test_every_bet_is_graded_locked_or_not():
    db = played(world([tip()], [bet365(NOW + HOUR, under=1.8), bet365(START - HOUR, under=2.1)]), home=3)
    job.place(db, NOW, write=True)
    assert settle_locks(db, NOW, dry_run=False)["waiting"] == 0 and settle_locks(db, AFTER, dry_run=True)["locked"] == 1 and not db[LOCK_RESULTS].rows
    assert settle_locks(db, AFTER, dry_run=False)["graded"] == 1 and settle_locks(db, AFTER, dry_run=False)["waiting"] == 0
    row = db[LOCK_RESULTS].rows[0]
    # Found by the grading, in odds read after the last run of the job.
    assert row["alone"] == -1 and row["profit"] == pytest.approx(1.2 - 2.2 / 2.1, abs=1e-4) and row["lock"]["at"] == START - HOUR and row["worth"] is not None


def test_a_stored_lock_stands_and_a_bet_without_one_runs():
    db = played(world([tip()], [bet365(NOW + HOUR)]))
    job.place(db, NOW, write=True)
    db[LOCK_FINDS] = Table([dict(_id=f"lock_v1:{KEY}:{STAT}", match_key=KEY, lock=dict(book="bet365", side="under", line=5.5, odds=2., stake=1.1, share=.05, profit=.1, at=NOW + HOUR))])
    settle_locks(db, AFTER, dry_run=False)
    assert db[LOCK_RESULTS].rows[0]["profit"] == pytest.approx(1.2 - 1.1)
    bare = played(world([tip()]))
    job.place(bare, NOW, write=True)
    settle_locks(bare, AFTER, dry_run=False)
    assert bare[LOCK_RESULTS].rows[0]["lock"] is None and bare[LOCK_RESULTS].rows[0]["profit"] == pytest.approx(1.2) and bare[LOCK_RESULTS].rows[0]["worth"] is None


def page(db, now, **query):
    status, body = dispatch_get(db, "/api/v1/bets/locks", {k: [v] for k, v in query.items()})
    assert status == HTTPStatus.OK and body.keys() == (body := read_lock_bets(db, **query, now=now)).keys()
    return body


def test_the_page_shows_all_bets_beside_the_same_without_locks():
    db = played(world([tip()], [bet365(START - HOUR)]), home=3)
    job.place(db, NOW, write=True)
    body = page(db, NOW)
    assert body["bets"][0]["needs"]["odds"] == pytest.approx(lm.needed_odds(2.2)) and body["bets"][0]["lock"] is None and body["alone"]["settled"] == 0 and body["worth"]["locked"] is None
    job.lock(db, NOW, write=True)
    assert page(db, NOW)["bets"][0]["lock"]["minutesBefore"] == 60 and page(db, NOW)["bets"][0]["needs"] is None and page(db, NOW)["locked"]["bets"] == 1
    settle_locks(db, AFTER, dry_run=False)
    body = page(db, AFTER, status="settled")
    assert body["summary"]["profit"] > 0 > body["alone"]["profit"] == -1 and body["summary"]["won"] == 1 and body["alone"]["won"] == 0
    assert body["split"]["locked"] == body["summary"] and body["split"]["unlocked"]["bets"] == 0
    assert body["bets"][0]["status"] == "won" and body["bets"][0]["alone"] == -1 and body["worth"]["locked"] == pytest.approx(body["locked"]["profit"])
    assert page(db, AFTER, status="pending")["bets"] == [] and page(db, AFTER, stat="cornerKicks")["summary"]["bets"] == 0


def test_a_bet_that_was_never_locked_is_summed_apart_from_the_locked():
    db = played(world([tip()]), home=3)
    job.place(db, NOW, write=True)
    settle_locks(db, AFTER, dry_run=False)
    body = page(db, AFTER)
    assert body["split"]["unlocked"] == body["summary"] and body["summary"]["profit"] == -1 and body["split"]["locked"]["bets"] == 0 and body["split"]["locked"]["profit"] is None


def test_the_collections_the_job_and_the_cache():
    assert {LOCK_TIPS, LOCK_FINDS, LOCK_RESULTS} <= {row["collection"] for row in build_core_index_plan()} and _cache_policy("/api/v1/bets/locks") is not None
    text = (Path(__file__).parents[2] / ".github/workflows/collect-other-books.yml").read_text(encoding="utf-8")
    assert text.index("collect_other_books.py") < text.index("place_locks.py \\\n          --dry-run")


@pytest.mark.parametrize("name", ["collect-other-books.yml", "train-average-model.yml"])
def test_one_failed_step_does_not_stop_the_next_but_ends_in_red(name):
    workflow = yaml.safe_load((Path(__file__).parents[2] / ".github/workflows" / name).read_text(encoding="utf-8"))
    command = next(iter(workflow["jobs"].values()))["with"]["run_command"]
    steps = command[command.index("failed=0"):]
    for dry in (True, False):
        text = render_workflow_command(steps, dry_run=dry)
        assert text.count("|| failed=1") == steps.count("python ") and ("--dry-run" in text) is dry
        for broken in (r"place_conditions|measure_proof", "nothing"):
            script = f'python() {{ echo "$1"; [[ ! "$1" =~ {broken} ]]; }}\n{text}'
            run = subprocess.run([BASH, "-euo", "pipefail", "-c", script], capture_output=True, text=True, timeout=30)
            assert run.stdout.count(".py") == steps.count("python ") and run.returncode == (broken != "nothing")
