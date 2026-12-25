"""The nightly training of 218 keeps matches the archive would throw away although everything about them is known (325)."""
from datetime import timedelta

import pytest

pytest.importorskip("pandas")

from tests.v2.test_training_archive import KEY, START, counts, match
from ullebets_v2.ev_model import training_archive as archive
from ullebets_v2.ev_model.archive_integrity import PERIODS
from ullebets_v2.ev_model.research import mended

SHOTS = "shotsOnGoal"


@pytest.fixture
def log(monkeypatch):
    for name in ("_consistent", "v2_matches", "combine_matches"):
        monkeypatch.setattr(archive, name, getattr(archive, name))  # put back after the test
    return mended.repair(archive, {KEY: START.timestamp()})


def stored(shown, start=START):
    stats = [dict(match_key=KEY, stat_key=s, period=p, scope=scope, actual_value=v[i]) for (s, p), v in shown.items() for i, scope in enumerate(("home", "away"))]
    return [dict(match_key=KEY, home_team_key="l:10", away_team_key="l:20", start_time=start, fetched_at=START + timedelta(hours=3), home_score=1, away_score=0)], stats


def halves(one, two, full):
    return {**counts(), (SHOTS, "1ST"): (one, 2), (SHOTS, "2ND"): (two, 2), (SHOTS, "ALL"): (full, 4)}


def test_an_empty_half_shown_as_one_is_kept(log):
    matches, _ = archive.v2_matches(*stored(halves(1, 2, 2)))
    assert [matches[KEY]["counts"][SHOTS, p][0] for p in PERIODS] == [{"ALL": 2, "1ST": 0, "2ND": 2}[p] for p in PERIODS]
    assert len(log["empty half"]) == 1


@pytest.mark.parametrize("shown", [halves(2, 2, 3), halves(1, 2, 1), halves(2, 2, 5)])
def test_a_real_contradiction_is_still_thrown_away(log, shown):
    assert archive.v2_matches(*stored(shown))[0] == {}


def test_a_missing_kickoff_is_taken_from_the_fixture_list(log):
    assert archive.v2_matches(*stored(counts(), start=None))[0][KEY]["start"] == START.timestamp()
    assert log["kickoff"] == {KEY}


def test_a_small_correction_uses_the_later_capture_and_a_large_one_removes_the_match(log):
    small = {**counts(), (SHOTS, "ALL"): (5, 4), (SHOTS, "1ST"): (3, 2)}
    matches, left = archive.combine_matches({KEY: match()}, {KEY: match(counts=small, saved=9.)})
    assert matches[KEY]["counts"] == small and matches[KEY]["source"] == "both" and left == {} and log["corrected"] == {KEY}
    assert archive.combine_matches({KEY: match()}, {KEY: match(counts=counts(5), saved=9.)}) == ({}, {"counts": 1})
