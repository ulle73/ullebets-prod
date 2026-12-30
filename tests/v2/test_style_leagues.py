"""The model for shots on target in Scottish Premiership and Primeira Liga, from the season's file to the graded bet."""
from datetime import UTC, date, datetime, timedelta
from http import HTTPStatus
import json
from math import log

import pytest

pytest.importorskip("pandas")

from scripts.forward_v2 import collect_other_books as job
from scripts.forward_v2 import watch_closing_window as watch
from scripts.forward_v2.settle_count_bets import LAST_ASIDE, settle_bet365
from tests.v2.test_bet365_bets import Table
from tests.v2.test_bet_alarm import Runs
from tests.v2.test_other_books import Database
from ullebets_v2.ev_model import style_model as sm
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.odds import corner_leagues as cl
from ullebets_v2.odds import style_leagues as sl
from ullebets_v2.read_api.agreement_bets import SOURCES as AGREEING
from ullebets_v2.read_api.http import _cache_policy, dispatch_get
from ullebets_v2.read_api.leaderboard import read_leaderboard
from ullebets_v2.storage import collections as c
from ullebets_v2.storage.indexes import build_core_index_plan
from ullebets_v2.support.corner_leagues import CORNER_LEAGUES
from ullebets_v2.support.style_leagues import STYLE_LEAGUES, Aside, support_documents
from ullebets_v2.verification.bet_alarm import read_bet_alarm

NOW = datetime(2026, 12, 29, 21, tzinfo=UTC)
START, KEY = datetime(2026, 12, 30, 19, 45, tzinfo=UTC), "sofascore:7"
TEAMS = sorted(STYLE_LEAGUES["scottish-premiership"].teams)
NEW = {c.STYLE_MATCHES, c.STYLE_SNAPSHOTS, c.STYLE_COUNTS, c.STYLE_TIPS, c.STYLE_RESULTS}
HEAD = "Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,HS,AS,HST,AST,HC,AC,AvgCH,AvgCD,AvgCA,AvgC>2.5,AvgC<2.5"


def season(rounds=6, last=date(2026, 12, 27), extra=()):
    """The file: every team plays every round, and the home teams have twice the shots on target."""
    rows = [f"SC0,{last - timedelta(days=7 * (rounds - 1 - r)):%d/%m/%Y},15:00,{TEAMS[i]},{TEAMS[i + 6]},1,1,14,9,6,3,6,4,2.1,3.4,3.5,1.9,1.9" for r in range(rounds) for i in range(6)]
    return ("\ufeff" + "\r\n".join([HEAD, *rows, *extra]) + "\r\n").encode()


def event(number=7, league=36, home="Hibernian", away="St. Mirren", start=START, status="notstarted", **more):
    return dict(id=number, homeTeam=dict(name=home), awayTeam=dict(name=away), tournament=dict(uniqueTournament=dict(id=league)), startTimestamp=int(start.timestamp()), status=dict(type=status), **more)


def days(monkeypatch, events):
    asked = []
    def fetch(*, date, support_docs, **_):
        asked.append((support_docs["leagues"][0]["category_id"], date))
        return [dict(events=[e for e in events if e["tournament"]["uniqueTournament"]["id"] in {x["league_id"] for x in support_docs["leagues"]}])]
    monkeypatch.setattr(sl, "fetch_live_fixture_batches", fetch)
    return asked


@pytest.fixture(autouse=True)
def unibet_list(monkeypatch):
    monkeypatch.setattr(sl, "fetch_list_view_payload", lambda url, transport=None: (url, dict(events=[dict(event=dict(id=5, homeName="Hibernian", awayName="St Mirren", start=START.isoformat()))])))


def unibet(mean=dict(home=3.6, away=3., all=6.6), scopes=sm.SCOPES, asked=None, fee=sm.FEE):
    """A ladder with only over, as Unibet has it, that points at the given counts."""
    def read(targets, support, now):
        if asked is not None:
            asked.append([(t["home_team_name"], t["away_team_name"]) for t in targets])
        spread = lambda s: sm.frozen()["spread"]["total" if s == "all" else "team"]  # noqa: E731
        rows = [dict(match_key=t["match_key"], event_id="5", stat_key=stat, period="ALL", scope=s, line=line, over_odds=round(1 / (over(line, mean[s], spread(s)) + fee), 3), under_odds=None, snapshot_time=now)
                for t in targets for stat in (sm.STAT, "totalShots") for s in scopes for line in (int(mean[s]) - .5, int(mean[s]) + .5)]
        return rows, {t["match_key"]: (1.6, 1.1) for t in targets}, [dict(raw_key=f"u{now}", source="unibet_se", kind="before")]
    return read


def world(monkeypatch, *events):
    db = Database()
    days(monkeypatch, events or [event()])
    sl.read_matches(db, NOW, None)
    return db


def place(db, now=NOW, read=None, write=True, file=None, **more):
    return job.place_style(db, now, write=write, read=read or unibet(), get=lambda url: file or season(), clock=lambda: now, **more)


# --- Teams and matches ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("league, names", [
    ("scottish-premiership", {"Heart of Midlothian": "Hearts", "Hearts": "Hearts", "St. Johnstone": "St Johnstone", "Rangers FC": "Rangers", "Dundee FC": "Dundee", "Dundee United": "Dundee United", "Falkirk FC": "Falkirk"}),
    ("primeira-liga", {"Sporting CP": "Sp Lisbon", "Sporting Lissabon": "Sp Lisbon", "Sporting Braga": "Sp Braga", "S.C. Braga": "Sp Braga", "Vitória SC": "Guimaraes", "Vitoria Guimarães": "Guimaraes", "CS Marítimo": "Maritimo",
                       "Marítimo Funchal": "Maritimo", "CD Nacional": "Nacional", "Nacional Madeira": "Nacional", "Estoril Praia": "Estoril", "Académico Viseu": "Academico Viseu", "CF Estrela Amadora": "Estrela", "FC Porto": "Porto"}),
])
def test_every_name_leads_to_one_team_and_a_stranger_to_none(league, names):
    team = STYLE_LEAGUES[league].team
    assert {name: team(name) for name in names} == names and all(team(t) == t for t in STYLE_LEAGUES[league].teams)
    assert team("Sporting") is None and team("United") is None and team("") is None
    assert set(STYLE_LEAGUES[league].teams) >= {t for s in sm.frozen()["start"][league]["stats"].values() for t in s["attack"]} - {"Livingston", "Ross County", "AVS", "Tondela", "Boavista", "Farense"}


def test_two_matches_at_once_are_never_mixed():
    match = lambda key, home, away: dict(match_key=key, home_team_name=home, away_team_name=away, start_time=START)  # noqa: E731
    events = {1: dict(home="Rangers FC", away="Dundee FC", start=START), 2: dict(home="Dundee United", away="Celtic", start=START), 3: dict(home="St Johnstone", away="Hearts", start=START + timedelta(minutes=16))}
    assert sl.pair("scottish-premiership", events, [match("a", "Rangers", "Dundee FC"), match("b", "Dundee United", "Celtic"), match("c", "St. Johnstone", "Heart of Midlothian"), match("d", "Celtic", "Dundee United")]) == {"a": 1, "b": 2}


def test_the_matches_live_apart_and_the_corner_leagues_never_see_them(monkeypatch):
    db = Database()
    asked = days(monkeypatch, [event(), event(8, 238, "FC Porto", "Benfica")])
    rows, report = sl.read_matches(db, NOW, None)
    assert report == dict(seen=2, failed=0) and {country for country, _ in asked} == {22, 44} and {m["league_key"] for m in db[c.STYLE_MATCHES].rows} == set(STYLE_LEAGUES)
    assert {name for name, table in db.items() if table.rows} == {c.STYLE_MATCHES, c.RAW_OTHER_BOOKS} and cl.coming(db, NOW) == []  # though both leagues are followed for corners too
    # Their own list of Portugal must still be asked for, so the raw answers go by another name.
    assert {r["kind"] for r in db[c.RAW_OTHER_BOOKS].rows} == {"style_matches"}
    asked.clear()
    assert sl.read_matches(db, NOW + timedelta(hours=1), None)[1]["seen"] == 0 and not asked
    assert set(STYLE_LEAGUES) <= set(CORNER_LEAGUES) and set(support_documents()) and NEW <= set(c.CANONICAL_COLLECTION_NAMES) & {r["collection"] for r in build_core_index_plan()}


# --- The season's file and the forecast ----------------------------------------------------------------------------------

def test_the_file_is_read_and_rows_that_lack_something_are_left_out():
    rows = sl.matches_of(season(1, extra=("SC0,28/12/2026,15:00,Celtic,Hearts,1,1,14,9,,3,6,4,2.1,3.4,3.5,1.9,1.9", "SC0,28/12/2026,15:00,Celtic,Hearts,1,1,14,9,6,3,6,4,,,,1.9,1.9")).decode("utf-8-sig"))
    assert len(rows) == 6 and rows[0]["day"] == date(2026, 12, 27) and rows[0]["counts"] == dict(totalShots=(14, 9), shotsOnGoal=(6, 3), cornerKicks=(6, 4))
    assert rows[0]["goals"][0] > rows[0]["goals"][1] > .5


def test_only_earlier_days_are_used_and_the_start_is_never_changed():
    before, matches = json.dumps(sm.frozen()), sl.matches_of(season().decode("utf-8-sig"))
    known = sm.follow("scottish-premiership", [m for m in matches if m["day"] < date(2026, 12, 27)], date(2026, 12, 27))
    assert known == sm.follow("scottish-premiership", matches, date(2026, 12, 27)) != sm.follow("scottish-premiership", matches, date(2026, 12, 28))
    assert json.dumps(sm.frozen()) == before


def test_a_team_that_shoots_more_is_expected_to_go_on():
    matches = sl.matches_of(season(12).decode("utf-8-sig"))
    state = sm.follow("scottish-premiership", matches, date(2026, 12, 30))
    strong, weak = TEAMS[0], TEAMS[6]
    assert sm.forecast(state, strong, weak, (1.3, 1.3))["home"] > sm.forecast(state, weak, strong, (1.3, 1.3))["home"]
    found = sm.forecast(state, strong, weak, (1.3, 1.3))
    assert found["all"] == pytest.approx(found["home"] + found["away"]) and 1 < found["home"] < 12


def test_what_is_missing_stops_the_decision():
    rows = lambda *a, **k: sl.matches_of(season(*a, **k).decode("utf-8-sig"))  # noqa: E731
    assert sm.missing("Hibernian", "St Mirren", rows(), START) is None and sm.missing(None, "St Mirren", rows(), START) == "unknown_team"
    assert sm.missing("Hibernian", "St Mirren", rows(4), START) == "too_few_matches"
    assert sm.missing("Hibernian", "St Mirren", rows(last=date(2026, 12, 8)), START) == sm.missing("Hibernian", "St Mirren", [], START) == "old_results"
    assert sm.missing("Hibernian", "St Mirren", [{**m, "season": 2027} for m in rows()], START) == "old_results"


# --- The bet -------------------------------------------------------------------------------------------------------------

def ladder(mean, scope="home"):
    spread = sm.frozen()["spread"]["total" if scope == "all" else "team"]
    return [dict(scope=scope, line=line, over=1 / (over(line, mean, spread) + sm.FEE)) for line in (3.5, 4.5, 5.5)]


def test_the_mean_lies_halfway_and_only_over_is_bet():
    said = sm.decide(ladder(4.), dict(home=5.6, away=3., all=8.6))
    assert said["quotes"][0]["market_mean"] == pytest.approx(4., abs=.01) and log(said["quotes"][0]["blend_mean"]) == pytest.approx((log(4.) + log(5.6)) / 2, abs=.01)
    assert (said["bet"]["side"], said["bet"]["book"], said["bet"]["scope"]) == ("over", "unibet", "home") and 1.5 <= said["bet"]["odds"] <= 4 and said["bet"]["ev"] > 0
    assert sm.decide(ladder(4.), dict(home=4., away=3., all=7.))["bet"] is None and sm.decide(ladder(5.), dict(home=4., away=3., all=7.))["bet"] is None


def test_a_line_too_far_from_unibet_is_not_bet():
    assert sm.decide(ladder(4.), dict(home=6.1, away=3., all=9.1))["bet"] is None
    assert sm.decide([], dict(home=5., away=3., all=8.)) == dict(quotes=[], bet=None, reason="no_lines")


def test_when_a_reading_is_decided_on():
    hours = lambda h: timedelta(hours=h)  # noqa: E731
    assert sm.ready({"home", "away", "all"}, hours(36)) and not sm.ready({"home", "away", "all"}, hours(37)) and not sm.ready({"home", "away", "all"}, timedelta(minutes=9))
    assert not sm.ready({"all"}, hours(20)) and sm.ready({"all"}, hours(2)) and not sm.ready(set(), hours(2))


# --- The job -------------------------------------------------------------------------------------------------------------

def test_a_match_is_decided_once_and_the_bet_is_kept_apart(monkeypatch):
    db, asked = world(monkeypatch), []
    (tip,), report = place(db, read=unibet(asked=asked))
    assert asked == [[("Hibernian", "St Mirren")]] and report == dict(matches=1, paired=1, with_lines=1, skipped={})
    assert (tip["_id"], tip["home_team_name"], tip["league_key"], tip["bet"]["side"], tip["results"]["until"]) == (f"style_leagues_v1:{KEY}:shotsOnGoal", "Hibernian", "scottish-premiership", "over", "2026-12-27")
    assert {r["stat_key"] for r in db[c.STYLE_SNAPSHOTS].rows} == {sm.STAT} and len(db[c.STYLE_TIPS].rows) == 1
    assert place(db)[1] == dict(matches=0) and len(db[c.STYLE_TIPS].rows) == 1
    assert {name for name, table in db.items() if table.rows} == {c.STYLE_MATCHES, c.STYLE_SNAPSHOTS, c.STYLE_TIPS, c.RAW_OTHER_BOOKS}


def test_no_bet_is_a_decision_too(monkeypatch):
    db = world(monkeypatch)
    (tip,), _ = place(db, read=unibet(dict(home=6., away=4.5, all=10.5)))
    assert tip["bet"] is None and len(db[c.STYLE_TIPS].rows) == 1 and place(db)[0] == []
    _, body = dispatch_get(db, "/api/v1/bets/style", {})
    assert body["judged"] == 1 and body["bets"] == [] and body["summary"]["bets"] == 0


def test_it_waits_for_the_lines_and_for_what_is_missing(monkeypatch):
    db = world(monkeypatch)
    assert place(db, read=unibet(scopes=("all",)))[1]["skipped"] == {"waiting_for_lines": 1}
    assert place(world(monkeypatch), file=season(3))[1]["skipped"] == {"too_few_matches": 1}
    blind = lambda targets, support, now: (unibet()(targets, support, now)[0], {}, [])  # noqa: E731
    assert place(db, read=blind)[1]["skipped"] == {"no_goal_odds": 1} and not db[c.STYLE_TIPS].rows
    assert len(place(db)[0]) == 1


def test_a_dry_run_reads_everything_and_stores_nothing(monkeypatch):
    db = Database()
    days(monkeypatch, [event()])
    new, _ = sl.read_matches(db, NOW, None, store=False)
    rows, _ = place(db, write=False, extra=new)
    assert len(rows) == 1 and rows[0]["bet"] and not any(table.rows for table in db.values())


def test_the_file_is_asked_for_every_sixth_hour(monkeypatch):
    db, urls = Database(), []
    get = lambda url: urls.append(url) or season()  # noqa: E731
    for hours in (0, 5, 7):
        found = sl.read_results(db, "scottish-premiership", NOW + timedelta(hours=hours), get=get)
        assert len(found["matches"]) == 36
    assert urls == ["https://www.football-data.co.uk/mmz4281/2627/SC0.csv"] * 2
    sl.read_results(db, "primeira-liga", NOW, get=get)
    assert urls[-1].endswith("/P1.csv")


# --- Last odds, counts and grading ---------------------------------------------------------------------------------------

STATS = [dict(period="ALL", groups=[dict(statisticsItems=[dict(key="shotsOnGoal", homeValue=7, awayValue=3)])]), dict(period="1ST", groups=[dict(statisticsItems=[dict(key="shotsOnGoal", homeValue=1, awayValue=1)])])]


def test_the_last_odds_are_read_only_where_there_is_a_bet(monkeypatch):
    db, asked = world(monkeypatch), []
    near = START - timedelta(minutes=30)
    assert sl.read_last(db, near, unibet(asked=asked)) == dict(calls=0, read=0, problem=False) and sl.read_closing(db, near, unibet(asked=asked)) == 0 and not asked
    place(db)
    monkeypatch.setattr(job, "read_unibet", unibet(asked=asked))
    assert sl.read_closing(db, START - timedelta(minutes=151), unibet(asked=asked)) == 0 and sl.read_closing(db, START - timedelta(minutes=149), unibet(asked=asked)) == 1
    assert watch.read_last_style(db, near) == dict(calls=0, read=1, problem=False) and watch.read_last_style(db, near + timedelta(minutes=5)) == dict(calls=0, read=0, problem=False)
    assert len(asked) == 2


def test_the_bet_is_graded_and_reaches_the_page_the_leaderboard_and_the_alarm(monkeypatch):
    db = world(monkeypatch)
    db[c.STYLE_RESULTS], db[c.JOB_RUNS] = Table(), Runs()
    (tip,), _ = place(db)
    sl.read_last(db, START - timedelta(minutes=20), unibet(dict(home=4., away=3.2, all=7.2)))
    later = START + timedelta(hours=20)
    assert [r["match"] for r in read_bet_alarm(db, later)["ungraded"]] == ["Hibernian - St. Mirren"]
    days(monkeypatch, [event(status="finished", homeScore=dict(current=2), awayScore=dict(current=0))])
    monkeypatch.setattr(sl, "fetch_match_statistics", lambda match_id, **_: type("R", (), dict(data=STATS))())
    assert sl.read_counts(db, later, None, None) == dict(waiting=1, asked=1, counted=1)
    grade = lambda: settle_bet365(Aside(db), later, dry_run=False, source=c.STYLE_TIPS, target=c.STYLE_RESULTS, last_minutes=LAST_ASIDE)  # noqa: E731
    assert grade()["graded"] == 1 and grade()["waiting"] == 0
    (result,) = db[c.STYLE_RESULTS].rows
    assert result["counts"] == dict(home=7, away=3, all=10) and result["won"] is True and result["profit"] == pytest.approx(tip["bet"]["odds"] - 1) and 1 < result["closing_odds"] < tip["bet"]["odds"]
    status, body = dispatch_get(db, "/api/v1/bets/style", {})
    assert status == HTTPStatus.OK and [(b["leagueName"], b["status"]) for b in body["bets"]] == [("Scottish Premiership", "won")] and [x["settled"] for x in body["leagues"]] == [1, 0]
    assert _cache_policy("/api/v1/bets/style") is not None
    row = next(m for m in read_leaderboard(db)["models"] if m["model"] == "style")
    assert (row["bets"], row["settled"], row["since"]["settled"], row["books"]["unibet"]["bets"]) == (1, 1, 1, 1) and row["worth"]["average"] is not None
    assert read_bet_alarm(db, later)["ungraded"] == [] and all(m["model"] != "style" for m in read_leaderboard(db, safe=True)["models"])


def test_a_match_that_was_moved_is_not_counted(monkeypatch):
    db = world(monkeypatch)
    place(db)
    days(monkeypatch, [event(status="finished", start=START + timedelta(hours=4), homeScore=dict(current=2), awayScore=dict(current=0))])
    assert sl.read_counts(db, START + timedelta(hours=20), None, None)["counted"] == 0


def test_no_other_model_takes_these_bets():
    assert c.STYLE_TIPS not in AGREEING
