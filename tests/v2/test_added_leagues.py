from datetime import UTC, datetime
from hashlib import sha256
import json
from pathlib import Path

import pytest

from ullebets_v2.fixtures.live import build_category_plan
from ullebets_v2.fixtures.replay import build_fixture_documents
from ullebets_v2.odds.discovery import find_unibet_event_for_match
from ullebets_v2.support.loaders import load_support_documents

ROOT = Path(__file__).resolve().parents[2]
SUPPORT = load_support_documents(leagues_path=ROOT / "data/support/leagues-and-teams.json", league_urls_path=ROOT / "data/support/unibetLeagueUrls.json")
START = 1798290000


def fixture(league, home, away):
    event = dict(id=1, startTimestamp=START, status=dict(type="notstarted"), tournament=dict(uniqueTournament=dict(id=league)),
                 homeTeam=dict(id=home[0], name=home[1]), awayTeam=dict(id=away[0], name=away[1]))
    payload = dict(date="2026-12-26", savedAt="2026-12-25T12:00:00Z", matches=[event])
    return build_fixture_documents(payload=payload, support_docs=SUPPORT, source_path=Path("x"))["canonical"][0]


def test_championship_comes_with_the_schedule_already_fetched_for_the_premier_league():
    plan = {row["category_id"]: row["league_ids"] for row in build_category_plan(SUPPORT)}
    assert plan[1] == [17, 18] and plan[35] == [37]
    assert len(SUPPORT["leagues"]) == 9


def test_the_added_leagues_have_no_team_list_so_the_models_do_not_name_them():
    assert not {row["league_key"] for row in SUPPORT["teams"]} & {"championship", "eredivisie"}


def test_a_relegated_team_gets_the_key_of_the_league_it_plays_in():
    row = fixture(18, (37, "West Ham United"), (263, "Norwich City"))
    assert (row["home_team_key"], row["away_team_key"]) == ("championship:37", "championship:263")
    row = fixture(17, (37, "West Ham United"), (42, "Arsenal"))
    assert (row["home_team_key"], row["away_team_key"]) == ("premier-league:37", "premier-league:42")


@pytest.mark.parametrize("league,home,away,unibet_home,unibet_away", [
    (18, (5, "Bolton Wanderers"), (6, "Burnley"), "Bolton", "Burnley"),
    (18, (8, "West Bromwich Albion"), (9, "Birmingham City"), "West Bromwich", "Birmingham"),
    (18, (3, "Wolverhampton"), (37, "West Ham United"), "Wolves", "West Ham"),
    (37, (2967, "Excelsior"), (2953, "AFC Ajax"), "Excelsior Rotterdam", "Ajax"),
    (37, (2970, "SC Cambuur"), (2961, "Willem II Tilburg"), "Cambuur Leeuwarden", "Willem II"),
])
def test_unibets_team_names_are_found(league, home, away, unibet_home, unibet_away):
    event = dict(id=7, homeName=unibet_home, awayName=unibet_away, start=datetime.fromtimestamp(START, UTC).isoformat(), group="x")
    assert find_unibet_event_for_match(match=fixture(league, home, away), list_view_events=[event], support_docs=SUPPORT).event_id == "7"


def test_prices_of_added_leagues_stay_out_of_the_locked_test(tmp_path, monkeypatch):
    pd = pytest.importorskip("pandas")
    train = pytest.importorskip("scripts.forward_v2.train_average_model")
    begin = train.forward.BEGIN
    pd.DataFrame(dict(match_key=["old", "new", "dutch", "england"], tournament_id=[18, 18, 37, 17], start=[begin - 1, begin, begin + 9, begin + 9])).to_parquet(tmp_path / "fixtures.parquet")
    pd.DataFrame(dict(match_key=["old", "new", "new", "dutch", "england"], over=[1.5, 1.6, 1.7, 1.8, 1.9])).to_parquet(tmp_path / "prices.parquet")
    (tmp_path / "report.json").write_text(json.dumps(dict(files=dict(prices=dict(rows=5, sha256="x"), counts=dict(rows=1, sha256="same")))))
    monkeypatch.setattr(train.bench, "ARCHIVE", tmp_path)
    monkeypatch.setattr(train.bench, "load", lambda name: pd.read_parquet(tmp_path / f"{name}.parquet"))
    assert train.without_added_prices() == 3
    assert list(pd.read_parquet(tmp_path / "prices.parquet").match_key) == ["old", "england"]
    files = json.loads((tmp_path / "report.json").read_text())["files"]
    assert files["prices"] == dict(rows=2, sha256=sha256((tmp_path / "prices.parquet").read_bytes()).hexdigest()) and files["counts"]["sha256"] == "same"


def test_two_unknown_teams_get_the_stand_in_and_never_stop_the_night(tmp_path, monkeypatch):
    pd = pytest.importorskip("pandas")
    train = pytest.importorskip("scripts.forward_v2.train_average_model")
    (tmp_path / "forecasts").mkdir()
    saved = pd.DataFrame(dict(match_key=["a", "b", "b", "c"], day=[5., 5., 4., 5.], stat="totalShots", h=[9., 12., 1., 1.], a=[8., 10., 1., 1.]))
    for name in ("138_odds_partner", "151_odds_and_stats"):
        saved.to_parquet(tmp_path / f"forecasts/{name}.parquet")
    monkeypatch.setattr(train.bench, "DATA", tmp_path)
    part = lambda *keys: pd.concat([pd.DataFrame(dict(match_key=list(keys), tried=name, stat="totalShots", h=12., a=10.)) for name in train.TRIED])
    with pytest.raises(ValueError):
        train.relations([part("a"), part("a", "b"), part("a")])
    out = train.relations([train.with_unknown(part("a"), "138", 5., ["a", "b"]), part("a", "b"), train.with_unknown(part("a"), "151", 5., ["a", "b"])])
    assert set(out) == {"a", "b"}
    for goals in (None, (1.2, .8), (3., .4)):
        counts = train.expected_counts(out["b"]["totalShots"], goals, 48.)
        assert (counts["home"], counts["away"]) == (pytest.approx(12.), pytest.approx(10.))


def test_the_old_formulas_skip_the_added_leagues(monkeypatch):
    from datetime import UTC, datetime, timedelta
    from types import SimpleNamespace

    from scripts.forward_v2 import watch_closing_window as watch
    from scripts.forward_v2.resume_checkpoint_processing import pending_scopes

    now = datetime.now(UTC)
    rows = [dict(match_key=key, snapshot_key=key, snapshot_label="T_MINUS_1D", match_start_time=now + timedelta(days=1), league_key=league)
            for key, league in (("a", "championship"), ("b", "eredivisie"), ("c", "premier-league"))]
    found = lambda docs: SimpleNamespace(find=lambda *a, **k: docs)
    scopes = pending_scopes({"market_snapshots": found(rows), "job_runs": found([])}, now=now, version="v1")
    assert [row["match_key"] for row in scopes] == ["c"]

    calls = []
    monkeypatch.setattr(watch.subprocess, "run", lambda command, **k: calls.append(command) or SimpleNamespace(returncode=0, stdout="{}", stderr=""))
    captured = dict(market_snapshots=3, captured_match_keys=["a", "c"])
    assert watch.score_captured_matches(repo_root=watch.ROOT, capture_summary=captured, skip=frozenset({"a"}))["match_keys"] == ["c"]
    assert len(calls) == 2 and all("a" not in command for command in calls)
    assert watch.score_captured_matches(repo_root=watch.ROOT, capture_summary=captured, skip=frozenset({"a", "c"}))["status"] == "skipped"
    assert len(calls) == 2


def test_the_nightly_check_knows_the_goal_odds_of_two_unknown_teams(tmp_path, monkeypatch):
    """146 reads their odds, the odds tables of the chain leave the match out. The check once compared with odds against without (26 December)."""
    pd = pytest.importorskip("pandas")
    train = pytest.importorskip("scripts.forward_v2.train_average_model")
    np = train.np
    (tmp_path / "forecasts").mkdir()
    goals = dict(known=(1.6, 1.1), unknown=(2., .8))
    relation = dict(none=[10., 9.], early=[[2.3, .5, -.1], [2.2, -.1, .5]], late=[[2.3, .5, -.1], [2.2, -.1, .5]])
    counts = {k: train.expected_counts(relation, g, 48.) for k, g in goals.items()}
    f = pd.DataFrame([dict(match_key=k, day=5., stat="totalShots", h=c["home"], a=c["away"]) for k, c in counts.items()])
    for number in train.e218.CHOSEN:
        f.to_parquet(tmp_path / f"forecasts/{train.e218.F[number]}.parquet")
    pd.DataFrame([dict(match_key=k, day=d, gh=g[0], ga=g[1], kind="kambi") for k, g in goals.items() for d in (4., 5.)]).to_parquet(tmp_path / "goals_jobs.parquet")
    table = pd.DataFrame([dict(match_key="known", day=5., h_now=np.log(1.6), a_now=np.log(1.1), lead=30., kind="kambi")])
    monkeypatch.setattr(train.bench, "DATA", tmp_path)
    monkeypatch.setattr(train.bench, "load", lambda name: pd.read_parquet(tmp_path / f"{name}.parquet"))
    monkeypatch.setattr(train.od, "tables", lambda: (None, table, None))
    matches = {k: dict(totalShots=relation) for k in goals}
    assert train.goals_known(5.).index.tolist() == ["known", "unknown"]
    assert train.same_as_research(matches, 5.) < 1e-9
    matches["unknown"] = dict(totalShots=dict(relation, early=[[2.4, .5, -.1], [2.2, -.1, .5]]))
    assert train.same_as_research(matches, 5.) > .05  # a relation that is really wrong still stops the night
