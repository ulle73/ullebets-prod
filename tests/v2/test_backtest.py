from datetime import UTC, datetime, timedelta
import json
from math import exp, log
import zlib

import pytest

pytest.importorskip("pandas")

from tests.v2.test_average_model import average
from tests.v2.test_bet365_bets import Table
from tests.v2.test_bet365_builder import answer, shots, side
from tests.v2.test_other_books import Database
from tests.v2.test_team_corners import ENGLISH, Files, ladder
from ullebets_v2.ev_model import average_model as am, backtest_models as bm, corner_halves_model, shot_halves_model as sh, team_corners_model as tc, team_shots_model as ts
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.odds import backtest_lines as bl
from ullebets_v2.odds.other_books import BET365, BET365DATA, PINNACLE
from ullebets_v2.read_api.backtest import read_backtest
from ullebets_v2.storage import collections as c

NOW = datetime(2027, 1, 9, 9, tzinfo=UTC)
KICKOFF = NOW + timedelta(hours=20)
SCOPES = ("all", "home", "away")


def fair(mean, spread, *lines, margin=.04, under=True):
    """A bookmaker's rows when it expects this count."""
    p = lambda line: over(line, mean, spread)  # noqa: E731
    return [dict(line=line, over=1 / (p(line) + margin / 2), under=1 / (1 - p(line) + margin / 2) if under else None) for line in lines]


SAVED = average()["matches"]["m"]
AVERAGE = dict(match=SAVED, stats=average()["stats"])
SHOTS = {("totalShots", "ALL", s): fair(m, ts.SPREAD[s], *lines) for s, m, lines in (("all", 25., (23.5, 24.5, 25.5)), ("home", 14., (13.5, 14.5)), ("away", 11., (10.5, 11.5)))}
SHARP = {key: two for key, two in ladder(5.6, 4.3).items()}


def expected(books=None, ours=None, pinnacle=None, average=AVERAGE, hours=20.):
    return bm.expected(books or {}, average, (1.5, 1.2), ours or {}, pinnacle or {}, hours, "first")


# --- Shots in each half --------------------------------------------------------------------------------------------------

def test_the_halves_make_up_the_match():
    for stat in sh.PARTS:
        parts = sh.split(stat, dict(all=26., home=15., away=11.))
        for scope, whole in (("home", 15.), ("away", 11.), ("all", 26.)):
            assert parts["1ST", scope][0] + parts["2ND", scope][0] == pytest.approx(whole) and parts["1ST", scope][0] < parts["2ND", scope][0]
        assert parts["1ST", "all"][0] == pytest.approx(parts["1ST", "home"][0] + parts["1ST", "away"][0])
        assert all(0 < over(line, *part) < 1 for part in parts.values() for line in (.5, 4.5, 20.5))  # one of the spreads is below 1
    assert set(sh.split("totalShots", dict(all=26.))) == {("1ST", "all"), ("2ND", "all")} and sh.split("totalShots", {}) == {}


# --- Which model -----------------------------------------------------------------------------------------------------------

def test_shots_use_the_form_where_it_is_allowed_and_218_elsewhere():
    found = expected(dict(bet365=SHOTS), dict(totalShots=(16., 10.)))
    for scope, market, ours in (("home", 14., 16.), ("away", 11., 10.), ("all", 25., 26.)):
        assert found["totalShots", "ALL", scope]["model"] == "shots_blend_v1" and found["totalShots", "ALL", scope]["mean"] == pytest.approx((market * ours) ** .5, rel=1e-3)
        assert found["totalShots", "1ST", scope]["model"] == "shot_halves_v1" and found["totalShots", "1ST", scope]["least"] is None
    for ours in ({}, dict(totalShots=None)):  # another league, and a team that plays another match first
        assert {found["model"] for key, found in expected(dict(bet365=SHOTS), ours).items() if key[:2] == ("totalShots", "ALL")} == {"average_218"}
    assert expected(dict(unibet=SHOTS), dict(totalShots=(16., 10.)))["totalShots", "ALL", "home"]["model"] == "average_218"  # the form is blended with bet365 only


def test_218_says_the_same_as_its_own_bets_at_bet365():
    """On shots in a league without the form."""
    from ullebets_v2.ev_model import bet365_model
    learned = average()["stats"]["totalShots"]
    learned["stages"]["first"]["weight"] = .4
    rows = [dict(scope=s, **r) for s, m in (("home", 4.6), ("away", 3.4)) for r in fair(m, 1.2, 3.5, 4.5)]
    quotes = bet365_model.decide("totalShots", rows, SAVED, learned, (1.5, 1.2), 20., "first")["quotes"]
    books = dict(bet365={("totalShots", "ALL", s): [r for r in rows if r["scope"] == s] for s in ("home", "away")})
    found = expected(books, average=dict(match=SAVED, stats=average()["stats"] | dict(totalShots=learned)))
    assert quotes and all(found["totalShots", "ALL", q["scope"]]["mean"] == pytest.approx(q["blend_mean"]) for q in quotes)


def test_218_takes_unibet_where_bet365_has_no_usable_odds():
    unibet = {("shotsOnGoal", "ALL", "home"): fair(4.6, 1.1, 3.5, 4.5, under=False)}
    broken = {("shotsOnGoal", "ALL", "home"): [dict(line=3.5, over=2., under=1.8), dict(line=4.5, over=1.5, under=2.4)]}
    mean = am.scope_means(dict(home=unibet["shotsOnGoal", "ALL", "home"]), SAVED["shotsOnGoal"], average()["stats"]["shotsOnGoal"], (1.5, 1.2), 20., "first")["home"]["mean"]
    for books in (dict(unibet=unibet), dict(unibet=unibet, bet365=broken), dict(unibet=unibet, bet365={("shotsOnGoal", "ALL", "home"): [dict(line=3.5, over=2., under=None)]})):
        assert expected(books)["shotsOnGoal", "ALL", "home"]["mean"] == pytest.approx(mean)
    assert ("shotsOnGoal", "ALL", "away") not in expected(dict(unibet=unibet)) and expected(dict(unibet=unibet), average=None) == {}


def test_corners_follow_pinnacle_and_218_steps_in_without_it():
    books = dict(unibet={("cornerKicks", "ALL", s): fair(m, 1.1, *lines) for s, m, lines in (("all", 10., (9.5, 10.5)), ("home", 5.5, (4.5, 5.5)), ("away", 4.5, (3.5, 4.5)))})
    found, said = expected(books, dict(cornerKicks=(6.4, 4.)), SHARP), tc.expected(SHARP, (6.4, 4.))
    halves = corner_halves_model.split(said, None)
    for scope in SCOPES:
        assert found["cornerKicks", "ALL", scope] == dict(model="corners_blend_v1", mean=said[scope]["both"], spread=tc.SPREAD[scope], least=.02)
        assert found["cornerKicks", "2ND", scope]["mean"] == pytest.approx(halves["second", scope]) and found["cornerKicks", "2ND", scope]["least"] == .02
    alone = expected(books, dict(cornerKicks=None), SHARP)  # the form may not be used, Pinnacle still is
    assert alone["cornerKicks", "ALL", "home"]["mean"] == pytest.approx(tc.expected(SHARP, None)["home"]["both"])
    for ours, sharp in (({}, SHARP), (dict(cornerKicks=(6.4, 4.)), {})):
        fallback = expected(books, ours, sharp)
        assert fallback["cornerKicks", "ALL", "all"]["model"] == "average_218" and fallback["cornerKicks", "1ST", "all"]["model"] == "corner_halves_v1"
        assert fallback["cornerKicks", "ALL", "all"]["least"] is fallback["cornerKicks", "1ST", "all"]["least"] is None  # its rule takes no bets on corners
        assert fallback["cornerKicks", "1ST", "all"]["mean"] + fallback["cornerKicks", "2ND", "all"]["mean"] == pytest.approx(fallback["cornerKicks", "ALL", "all"]["mean"])


def test_pinnacles_first_half_moves_the_halves_and_not_the_match():
    first = {("first_all", 4.5): fair(5.4, corner_halves_model.SPREAD["all"], 4.5)[0]}
    plain, moved = (expected(ours=dict(cornerKicks=(6., 4.)), pinnacle=p) for p in (SHARP, SHARP | first))
    assert moved["cornerKicks", "1ST", "all"]["mean"] > plain["cornerKicks", "1ST", "all"]["mean"] and moved["cornerKicks", "ALL", "all"] == plain["cornerKicks", "ALL", "all"]


def test_nothing_is_said_about_cards():
    assert not any(key[0] == "yellowCards" for key in expected(dict(bet365={("yellowCards", "ALL", "all"): fair(4.2, 1., 3.5, 4.5)})))


# --- bet365's lines --------------------------------------------------------------------------------------------------------

def sold(**markets):
    return dict(results=[dict(main=dict(sp={name: dict(odds=rows) for name, rows in markets.items()}))])


def row(header, name, odds, **more):
    return dict(header=header, name=name, odds=str(odds), **more)


def test_lines_with_exactly_beside_them_become_half_lines():
    parts = bl.from_betsapi(sold(
        alternative_corners=[row("Over", "9", 2.1), row("Exactly", "9", 8.), row("Under", "9", 2.3), row("Over", "9.5", 1.1)],
        corners_2_way=[row("Over", "10.5", 1.909), row("Under", "10.5", 1.8)],
        team_corners=[row("1", "", 1.83, handicap="Over 5.5"), row("2", "", 2.1, handicap="Under 3.5")],
        match_shots=[row("Over", "27.5", 1.9), row("Under", "27.5", 1.8)],
        number_of_cards_in_match=[row("Over", "4.5", 1.8), row("Under", "4.5", 1.9)]))
    assert parts["cornerKicks", "ALL", "all"] == {9.5: dict(over=2.1), 8.5: dict(under=2.3), 10.5: dict(over=1.909, under=1.8)}
    assert parts["cornerKicks", "ALL", "home"] == {5.5: dict(over=1.83)} and parts["cornerKicks", "ALL", "away"] == {3.5: dict(under=2.1)}
    assert parts["totalShots", "ALL", "all"] == {27.5: dict(over=1.9, under=1.8)} and parts["yellowCards", "ALL", "all"] == {4.5: dict(over=1.8, under=1.9)}
    assert bl.from_betsapi(dict(results=[])) == {}


def test_the_builder_and_oddspapi_are_told_apart_by_half():
    parts = bl.from_builder(answer(shots(side("Over", "0-0", ("26.5", "1.9")), side("Under", "1-1", ("7.5", "1.8")), side("Over", "2-2", ("5.5", "2.0")))))
    assert parts == {("totalShots", "ALL", "all"): {26.5: dict(over=1.9)}, ("totalShots", "1ST", "home"): {7.5: dict(under=1.8)}, ("totalShots", "2ND", "away"): {5.5: dict(over=2.)}}
    prices = [("cornerKicks", "first_all", 4.5, "over", 1.9, None), ("cornerKicks", "home", 5.5, "under", 1.8, None), ("cornerKicks", "all", 9., "over", 1.8, None), ("cornerKicks", "gap", -1.5, "over", 1.9, None), ("goals", "all", 2.5, "over", 1.9, None)]
    assert bl.from_oddspapi(dict(prices=prices)) == {("cornerKicks", "1ST", "all"): {4.5: dict(over=1.9)}, ("cornerKicks", "ALL", "home"): {5.5: dict(under=1.8)}}


def test_a_full_answer_beats_a_newer_one_with_a_single_line():
    two, part = dict(over=1.9, under=1.9), ("totalShots", "ALL", "all")
    full, single = {part: {line: two for line in (24.5, 25.5, 26.5)}}, {part: {27.5: two}}
    (kept,) = bl.chosen([(NOW - timedelta(hours=9), full), (NOW, single)])
    assert kept["at"] == NOW - timedelta(hours=9) and [r[0] for r in kept["rows"]] == [24.5, 25.5, 26.5]
    (kept,) = bl.chosen([(NOW - timedelta(hours=9), single), (NOW, {part: {28.5: two}})])
    assert kept["rows"] == [[28.5, 1.9, 1.9]]


# --- The job ---------------------------------------------------------------------------------------------------------------

class Kept(Table):
    def replace_one(self, where, row, upsert):
        assert upsert
        self.rows = [r for r in self.rows if r["_id"] != where["_id"]] + [dict(row)]


def pack(**more):
    return lambda payload: dict(payload=zlib.compress(json.dumps(payload).encode()), **more)


def event(number, parent=None, **periods):
    return dict(event_id=number, parent_id=parent, league_id=1980, league_name="England - Premier League" + (" Corners" if parent else ""), starts=KICKOFF.strftime("%Y-%m-%dT%H:%M:%S"), home="Home 0", away="Away 0",
                periods=dict(num_0=dict(period_status=1, **periods.pop("whole")), **{f"num_{1}": dict(period_status=1, **p) for p in periods.values()}))


def totals(rows):
    return {str(line): dict(points=line, over=two["over"], under=two["under"]) for line, two in rows}


def database(start=KICKOFF, league="premier-league", sharp=True):
    teams = dict(home_team_key=f"{league}:{ENGLISH[0][0]}", away_team_key=f"{league}:{ENGLISH[1][0]}", home_team_name="Home 0", away_team_name="Away 0")
    corners = {scope: [(line, two) for (s, line), two in SHARP.items() if s == scope] for scope in ("all", "home", "away", "gap")}
    first = lambda rows: dict(points=rows[1][0], **rows[1][1])  # noqa: E731
    call = dict(events=[
        event(70, whole=dict(money_line=dict(home=2.1, draw=3.4, away=3.6), totals=totals([(2.5, dict(over=1.95, under=1.95))]))),
        event(71, 70, whole=dict(totals=totals(corners["all"]), team_total=dict(home=first(corners["home"]), away=first(corners["away"])), spreads={str(h): dict(hdp=h, home=two["over"], away=two["under"]) for h, two in corners["gap"]}),
              half=dict(totals=totals([(4.5, dict(over=1.9, under=1.9))])))])
    raw = [pack(raw_key="a", source=BET365, query=dict(FI="1000"), fetched_at=NOW - timedelta(hours=3))(sold(match_shots=[row("Over", "27.5", 1.9), row("Under", "27.5", 1.8)],
               team_shots=[row(team, "", 1.85, handicap=f"{side} {line}") for team, line in (("1", 14.5), ("2", 12.5)) for side in ("Over", "Under")], corners_2_way=[row("Over", "10.5", 1.9), row("Under", "10.5", 1.8)])),
           pack(raw_key="b", source=BET365, query=dict(FI="1000"), fetched_at=NOW - timedelta(hours=30))(sold(match_shots=[row("Over", "20.5", 1.1)])),
           pack(raw_key="c", source=BET365DATA, query=dict(FI="1000"), lines=3, fetched_at=NOW - timedelta(hours=6))(answer(shots(side("Over", "0-1", ("11.5", "1.5"), ("12.5", "1.8"), ("13.5", "2.2")), side("Under", "0-1", ("11.5", "2.4"), ("12.5", "1.9"), ("13.5", "1.6"))))),
           pack(raw_key="d", source=BET365DATA, query=dict(FI="1000"), lines=0, fetched_at=NOW)(dict(data=[])),
           pack(raw_key="e", source=BET365, query=dict(FI="9999"), fetched_at=NOW)(sold(match_shots=[row("Over", "1.5", 1.1)]))]
    raw += [pack(raw_key="p", source=PINNACLE, kind="goals", fetched_at=NOW - timedelta(hours=1))(call)] if sharp else []
    return Database({c.FIXTURES_CANONICAL: Table([dict(match_key="sofascore:1", league_key=league, start_time=start, status_type="notstarted", **teams)]), c.RAW_OTHER_BOOKS: Table(raw), c.BACKTEST_LINES: Kept(),
                     c.OTHER_BOOK_LINKS: Table([dict(match_key="sofascore:1", bet365_id="1000", pinnacle_id=70)])})


def build(db, write=True, files=None, now=NOW):
    return bl.build(db, now, write=write, get=files or Files())


def test_one_document_for_a_coming_match():
    db = database()
    report, (doc,) = build(db)
    assert report == dict(matches=1, corner_leagues=0, with_bet365=1, with_halves=1, with_goals=1, with_corners=1, with_form=1, problem=None)
    parts = {(p["stat"], p["period"], p["scope"]): p for p in doc["bet365"]}
    assert parts["totalShots", "ALL", "all"]["rows"] == [[27.5, 1.9, 1.8]] and parts["totalShots", "ALL", "all"]["at"] == NOW - timedelta(hours=3)
    assert [r[0] for r in parts["totalShots", "1ST", "all"]["rows"]] == [11.5, 12.5, 13.5] and ("cornerKicks", "ALL", "all") in parts
    assert doc["goals"][0] > doc["goals"][1] and set(doc["ours"]) == {"cornerKicks", "totalShots", "shotsOnGoal"} and all(doc["ours"].values())
    lines = {(scope, line): dict(over=o, under=u) for scope, line, o, u in doc["pinnacle"]}
    assert lines.keys() >= {("all", 9.5), ("gap", -1.5), ("first_all", 4.5)} and tc.means(lines)["gap"] == pytest.approx(1.3, abs=.01)
    assert db[c.BACKTEST_LINES].find_one({"_id": "sofascore:1"})["made_at"] == NOW


def test_the_result_files_are_read_again_only_when_they_are_old():
    db, files = database(), Files()
    _, (first,) = build(db, files=files)
    asked = len(files.asked)
    _, (again,) = build(db, files=files, now=NOW + timedelta(hours=2))
    assert asked == 18 and len(files.asked) == asked and again["ours"] == first["ours"]
    build(db, files=files, now=NOW + timedelta(hours=11))
    assert len(files.asked) == 2 * asked


def test_without_the_result_files_the_lines_are_still_there():
    report, (doc,) = build(database(), files=Files(down=("E0",)))
    assert report["problem"] == "form: OSError" and report["with_form"] == 0 and doc["ours"] == {} and doc["bet365"] and doc["pinnacle"]


def test_the_form_is_used_only_where_its_models_hold():
    assert set(build(database(league="eredivisie"))[1][0]["ours"]) == {"cornerKicks"}
    assert build(database(league="a-league-men"))[1][0]["ours"] == {}
    assert build(database(sharp=False))[1][0]["ours"] == dict(cornerKicks=None, totalShots=None)
    later = database()
    later[c.FIXTURES_CANONICAL].rows.append(later[c.FIXTURES_CANONICAL].rows[0] | dict(match_key="sofascore:0", start_time=KICKOFF - timedelta(hours=15), away_team_name="Another"))
    ours = {d["match_key"]: d["ours"] for d in build(later)[1]}["sofascore:1"]
    assert ours["cornerKicks"] is None and ours["totalShots"] is None and ours["shotsOnGoal"]  # the home team plays another match first, which was so in the test of shots on target too


def test_a_dry_run_stores_nothing_and_a_started_match_is_left_as_it_was():
    db = database()
    assert build(db, write=False)[1] and not db[c.BACKTEST_LINES].rows and len(db[c.RAW_OTHER_BOOKS].rows) == 6
    build(db)
    before = db[c.BACKTEST_LINES].find_one({"_id": "sofascore:1"})
    assert build(db, now=KICKOFF + timedelta(hours=1))[0]["matches"] == 0 and db[c.BACKTEST_LINES].find_one({"_id": "sofascore:1"}) == before


def test_the_job_runs_last_and_every_step_runs():
    text = open(".github/workflows/collect-other-books.yml", encoding="utf-8").read()
    assert text.index("read_fresh_goals.py") < text.index("build_backtest_lines.py") < text.index("exit $failed")


# --- The page ----------------------------------------------------------------------------------------------------------------

def unibet(stat, scope, line, o, u=None, period="ALL"):
    return dict(stat_key=stat, scope=scope, period=period, line=line, over_odds=o, under_odds=u, offer_key=f"sofascore:1|{stat}|{scope}|{period}|{line}", event_id="77")


def page(db, offers, now=NOW):
    model = average(cutoff=NOW.timestamp() - 3600)
    db[c.COUNT_MODELS] = Table([model | dict(matches={"sofascore:1": SAVED})])
    found = read_backtest(db, "sofascore:1", offers, now, KICKOFF)
    return found and {(p["statKey"], p["period"], p["scope"]): p for p in found["parts"]}


def test_both_bookmakers_stand_on_the_same_line_with_the_same_chance():
    db = database()
    build(db)
    parts = page(db, [unibet("totalShots", "total", 27.5, 1.95), unibet("totalShots", "total", 28.5, 2.2), unibet("offsides", "total", 3.5, 1.9), unibet("cornerKicks", "total", 10.5, None, None)])
    part = parts["totalShots", "ALL", "total"]
    assert [(line["line"], "bet365" in line, "unibet" in line) for line in part["lines"]] == [(27.5, True, True), (28.5, False, True)]
    assert part["lines"][0]["bet365"] == dict(over=1.9, under=1.8) and part["lines"][0]["unibet"] == dict(over=1.95, under=None, offerKey="sofascore:1|totalShots|total|ALL|27.5", eventId="77")
    assert part["lines"][0]["chance"] == pytest.approx(over(27.5, part["expected"], ts.SPREAD["all"])) and part["lines"][0]["chance"] > part["lines"][1]["chance"]
    assert part["model"] == "shots_blend_v1"
    assert part["bet365At"] == (NOW - timedelta(hours=3)).isoformat() and parts["offsides", "ALL", "total"]["model"] is None and parts["offsides", "ALL", "total"]["lines"][0]["chance"] is None
    assert "unibet" not in parts["cornerKicks", "ALL", "total"]["lines"][0] and parts["cornerKicks", "ALL", "total"]["model"] == "corners_blend_v1"
    json.dumps(list(parts.values()))


def test_a_match_without_the_document_still_has_unibet_and_218():
    parts = page(Database(), [unibet("shotsOnGoal", "home", 4.5, 2.)])
    assert parts["shotsOnGoal", "ALL", "home"]["model"] == "average_218" and parts["shotsOnGoal", "ALL", "home"]["bet365At"] is None
    assert page(Database(), []) is None and read_backtest(Database(), "sofascore:1", [], NOW, None) is None


def test_a_played_match_never_sees_a_model_made_after_kickoff():
    db = Database({c.COUNT_MODELS: Table([average(cutoff=(KICKOFF + timedelta(hours=1)).timestamp()) | dict(matches={"sofascore:1": SAVED})])})
    found = read_backtest(db, "sofascore:1", [unibet("shotsOnGoal", "home", 4.5, 2.)], KICKOFF + timedelta(days=1), KICKOFF)
    assert found["parts"][0]["model"] is None
