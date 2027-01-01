from dataclasses import dataclass
from datetime import timedelta
from http import HTTPStatus
import json
import math

import pytest

pytest.importorskip("pandas")

from scripts.forward_v2 import place_conditions as job
from scripts.forward_v2.settle_count_bets import settle_bet365
from tests.v2.test_best_price_bets import BET365, GOALS, UNIBET, model, row
from tests.v2.test_bet365_bets import Table
from tests.v2.test_other_books import KEY, NOW, START, Database, fixture
from ullebets_v2.ev_model import average_model as am, best_price_model as bp, bet365_model, conditions_model as cm
from ullebets_v2.ev_model.count_math import over
from ullebets_v2.enrichment.live import EnrichmentSourceConfig
from ullebets_v2.lineups import LineupSource, venue_state
from ullebets_v2.read_api.http import _cache_policy, dispatch_get
from ullebets_v2.storage.collections import (
    BEST_PRICE_TIPS, BET365_TIPS, CONDITIONS_RESULTS, CONDITIONS_TIPS, COUNT_MODELS, FIXTURES_CANONICAL, MARKET_SNAPSHOTS, MATCH_CONDITIONS, MATCH_RESULTS_CANONICAL, MATCH_STATS_CANONICAL, OTHER_BOOK_PRICES,
)
from ullebets_v2.storage.indexes import build_core_index_plan

AT = NOW + timedelta(minutes=5)
DAY = 86400
PLACE = (52.509, -1.885)
KNOWN = dict(average=dict(wind=11., rain=.3), cities=[dict(name="Birmingham", lat=52.48, lon=-1.9, wind=12., rain=.4)], coaches_known={"1": dict(coach="Ünai Emery", since=START.timestamp() - 40 * DAY)})
SAME = dict(home=1., away=1.)
MATCH = KEY.partition(":")[2]


def tip(stat="shotsOnGoal"):
    m = model()
    hours = (START - NOW).total_seconds() / 3600
    base = dict(match_key=KEY, stat_key=stat, model_key=m["_id"], stage="1d", observed_at=NOW, created_at=NOW, match_start_time=START, goals=dict(home=GOALS[0], away=GOALS[1]))
    if stat == "cornerKicks":
        return {**base, "_id": f"b:{stat}", **bet365_model.decide(stat, BET365, m["matches"][KEY], m["stats"][stat], GOALS, hours, "1d")}
    return {**base, "_id": f"p:{stat}", **bp.decide(stat, dict(unibet=UNIBET, bet365=BET365), m["matches"][KEY], m["stats"][stat], GOALS, hours, "1d")}


def said(stat="shotsOnGoal", weather=1., coach=SAME):
    m = model()
    return cm.decide(stat, tip(stat), m["matches"][KEY], m["stats"][stat], weather, coach)


# --- The rule

def test_rain_adds_and_wind_takes_away_against_a_normal_day_there():
    normal = cm.normal_at(PLACE, KNOWN)
    assert normal == dict(wind=12., rain=.4) and cm.normal_at((40., 20.), KNOWN) == dict(wind=11., rain=.3)
    assert all(cm.weather_factor(s, normal, normal) == 1 for s in cm.STATS)
    assert cm.weather_factor("totalShots", dict(wind=22., rain=.4), normal) == pytest.approx(1 - .013)
    assert cm.weather_factor("cornerKicks", dict(wind=12., rain=2.4), normal) == pytest.approx(1.032)
    assert cm.weather_factor("totalShots", dict(wind=12., rain=30.), normal) == cm.weather_factor("totalShots", dict(wind=12., rain=5.), normal)


def test_the_distance_between_two_cities():
    assert cm.distance((59.33, 18.07), (57.71, 11.97)) == pytest.approx(397, abs=5)


def test_the_same_coach_is_known_under_two_spellings():
    assert cm.same_person("Mauricio Pochettino", "M. Pochettino") and cm.same_person("Edward Iordănescu", "Edward Iordanescu") and cm.same_person("Fabian Hürzeler", "Hurzeler Fabian")
    assert not cm.same_person("Mikel Arteta", "Unai Emery") and not cm.same_person("", "")


def test_when_a_coach_took_over():
    coach, known = dict(id=2, name="Unai Emery"), dict(coach="Unai Emery", since=5.)
    assert cm.coach_since(coach, [], known) == 5 and cm.coach_since(coach, [], dict(known, coach="Dean Smith")) is None and cm.coach_since(None, [], known) is None
    # What we have seen ourselves is newer than the list.
    seen = [dict(at=10., coach=1), dict(at=20., coach=1), dict(at=30., coach=2)]
    assert cm.coach_since(coach, seen, known) == 21 and cm.coach_since(coach, seen[2:], None) is None


def history(new, before=12, ratio=1.5):
    return [[float(i), 10., 10., 10., 10.] for i in range(before)] + [[100. + i, 10. * ratio, 10., 10. / ratio, 10.] for i in range(new)]


def test_the_change_under_a_new_coach_is_learned_and_held_back():
    found = cm.coach_shift(history(5), 100., 1000., 1.25)
    # Five matches of ten shots weigh 40, a usual change of 5 percent weighs 400.
    assert found["matches"] == 5 and found["own"] == pytest.approx(5 * 5 / 1.25 / (40 + 400)) and found["against"] < 0
    assert cm.coach_shift(history(10), 100., 1000., 1.25)["own"] > found["own"]
    assert cm.coach_factors(found, None) == dict(home=1 + found["own"], away=1 + found["against"]) and cm.coach_factors(None, None) == SAME
    assert cm.coach_factors(found, found)["home"] == pytest.approx(1 + found["own"] + found["against"])


def test_only_match_two_to_twenty_counts_and_only_what_was_played_before():
    shift = lambda rows, before=1000.: cm.coach_shift(rows, 100., before, 1.25)  # noqa: E731
    assert shift(history(0)) is None and shift(history(19))["matches"] == 19 and shift(history(20)) is None and shift(history(5, before=9)) is None
    assert shift(history(5), before=102.)["matches"] == 2 and cm.coach_shift(history(5), None, 1000., 1.25) is None


def test_nothing_known_gives_the_bet_of_218():
    for stat in ("shotsOnGoal", "totalShots"):
        assert said(stat)["bet"] == tip(stat)["bet"] and said(stat)["quotes"] == tip(stat)["quotes"]


def test_a_coach_that_changes_nothing_reads_the_odds_the_same_way():
    ours, theirs = said("totalShots", coach=dict(home=1 + 1e-12, away=1.)), tip("totalShots")
    assert [q["blend_mean"] for q in ours["quotes"]] == pytest.approx([q["blend_mean"] for q in theirs["quotes"]]) and [q["over"] for q in ours["quotes"]] == [q["over"] for q in theirs["quotes"]]


def test_the_weather_moves_the_count_fully_and_a_coach_only_our_part_of_it():
    plain, wet, coach = (said("totalShots", **k)["quotes"][0]["blend_mean"] for k in ({}, dict(weather=1.04), dict(coach=dict(home=1.04, away=1.))))
    assert wet / plain == pytest.approx(1.04) and 1 < coach / plain < 1.04
    found = said("totalShots", weather=1.04, coach=dict(home=1.1, away=.9))["forecast"]
    assert found["home"]["ours"] / found["home"]["plain"] == pytest.approx(1.144) and found["away"]["ours"] / found["away"]["plain"] == pytest.approx(.936)


def test_more_shots_make_over_worth_more_and_the_chance_follows_the_count():
    dry, wet = said(weather=.9), said(weather=1.2)
    assert wet["bet"]["side"] == "over" and wet["bet"]["ev"] > (dry["bet"]["ev"] if dry["bet"] and dry["bet"]["side"] == "over" else 0) and "safe_ev" in wet["bet"]
    q = wet["quotes"][0]
    assert q["chance"] == pytest.approx(over(q["line"], q["blend_mean"], model()["stats"]["shotsOnGoal"]["team_spread"]))


def test_corners_are_counted_without_a_bet():
    found = said("cornerKicks", weather=1.3)
    assert found["bet"] is None and found["quotes"][0]["blend_mean"] == pytest.approx(1.3 * tip("cornerKicks")["quotes"][0]["blend_mean"]) and found["forecast"]["home"]["ours"] > found["forecast"]["home"]["plain"]


def test_the_log_loss_is_that_of_the_counts():
    for spread in (1., 1.3):
        assert sum(math.exp(-cm.miss(n, 6., spread)) for n in range(80)) == pytest.approx(1)
        assert math.exp(-cm.miss(0, 6., spread)) == pytest.approx(1 - over(.5, 6., spread))
    t = dict(spread=1.3, forecast=dict(home=dict(plain=10., ours=12.), away=dict(plain=8., ours=8.)))
    assert cm.nearer(t, dict(home=14, away=8)) < 0 < cm.nearer(t, dict(home=8, away=8))
    assert cm.verdict([-.1, -.3, .1])["better"] == 2 and cm.verdict([-.1, -.3, .1])["z"] < 0 and cm.verdict([]) == dict(matches=0, better=0, gap=None, z=None)


# --- The job

@dataclass
class Answer:
    data: object
    status: int = 200


def detail(coach="Unai Emery", number=7, event=MATCH, venue=True):
    spot = dict(name="Villa Park", venueCoordinates=dict(latitude=PLACE[0], longitude=PLACE[1])) if venue else {}
    return dict(event=dict(id=event, venue=spot, homeTeam=dict(id=1, manager=dict(id=number, name=coach)), awayTeam=dict(id=2)))


class Source:
    def __init__(self, payload=None):
        self.payload, self.asked = payload or detail(), []

    def fetch_venue(self, number):
        self.asked.append(number)
        return "missing", self.payload, "x"


def sky(rain=1., wind=12., hours=120, status=200):
    asked = []
    def transport(url, headers, timeout):
        asked.append(url)
        first = int(NOW.timestamp() // DAY * DAY)
        return Answer(dict(hourly=dict(time=[first + 3600 * i for i in range(hours)], wind_speed_10m=[wind] * hours, precipitation=[rain] * hours)), status)
    transport.asked = asked
    return transport


def histories(cutoff=None):
    t0 = START.timestamp()
    rows = [[t0 - (60 - i) * DAY, 10., 10., 10., 10.] for i in range(12)] + [[t0 - (30 - i) * DAY, 15., 10., 8., 10.] for i in range(5)]
    return dict(_id="h", version=cm.VERSION, cutoff=NOW.timestamp() if cutoff is None else cutoff, teams={"1": rows, "2": rows})


class Models(Table):
    def find(self, where=None, *rest):
        return [r for r in self.rows if r["version"] == where["version"] and r["cutoff"] >= where["cutoff"]["$gte"]]

    def find_one(self, where):
        return next((r for r in self.rows if r["_id"] == where["_id"]), None)


class Seen(Table):
    def find(self, where=None, *rest):
        return [r for r in self.rows if set(r["team_keys"]) & set(where["team_keys"]["$in"])] if "team_keys" in (where or {}) else super().find(where, *rest)


def world(**more):
    return Database({FIXTURES_CANONICAL: Table([fixture()]), BEST_PRICE_TIPS: Table([tip("shotsOnGoal"), tip("totalShots")]), BET365_TIPS: Table([tip("cornerKicks"), tip("totalShots")]),
                     COUNT_MODELS: Models([model(), histories()]), CONDITIONS_TIPS: Table(), CONDITIONS_RESULTS: Table(), MATCH_CONDITIONS: Seen(), **more})


def go(db, source=None, transport=None, write=True, at=AT):
    return job.place(db, at, source or Source(), write=write, known=KNOWN, transport=transport or sky(), clock=lambda: at)


def test_the_job_decides_once_on_the_stored_odds():
    db, source = world(), Source()
    assert len(go(db, source, write=False)) == 3 and not db[CONDITIONS_TIPS].rows and not db[MATCH_CONDITIONS].rows
    rows = {r["stat_key"]: r for r in go(db, source)}
    assert set(rows) == set(cm.STATS) and rows["totalShots"]["tip_key"] == "p:totalShots" and rows["cornerKicks"]["tip_key"] == "b:cornerKicks"
    shots = rows["totalShots"]
    assert (shots["_id"], shots["placed_late"], shots["weather"]["rain"], shots["weather"]["wind"]) == (f"{cm.VERSION}:{KEY}:totalShots", False, 3., 12.)
    assert shots["coach"]["new"]["home"]["matches"] == 5 and shots["coach"]["new"]["away"] is None and shots["coach"]["factor"]["home"] > 1 > shots["coach"]["factor"]["away"]
    assert rows["shotsOnGoal"]["coach"] == dict(factor=SAME, new=dict(home=None, away=None))
    asked = len(source.asked)
    assert go(db, source) == [] and len(source.asked) == asked and len(db[CONDITIONS_TIPS].rows) == 3 and len(db[MATCH_CONDITIONS].rows) == 1


def test_only_the_place_is_sent_to_the_weather_source():
    transport = sky()
    go(world(), transport=transport)
    assert len(transport.asked) == 1 and "latitude=52.509&longitude=-1.885" in transport.asked[0] and "Villa" not in transport.asked[0] and "sofascore" not in transport.asked[0]


def test_a_place_in_the_wrong_order_is_turned_and_an_impossible_one_stops_no_other():
    assert job.on_earth([52.509, -1.885]) == [52.509, -1.885] and job.on_earth([174.776, -41.287]) == [-41.287, 174.776] and job.on_earth([200., 10.]) is job.on_earth([95., 95.]) is None
    db, transport = world(), sky()
    stored = lambda place: Seen([dict(match_key=KEY, start_time=START, team_keys=["1", "2"], place=place, stadium="x", teams={s: dict(team=n, coach=None) for s, n in (("home", "1"), ("away", "2"))})])  # noqa: E731
    db[MATCH_CONDITIONS] = stored([174.776, -41.287])
    assert len(go(db, transport=transport)) == 3 and "latitude=-41.287&longitude=174.776" in transport.asked[0]
    db, transport = world(), sky()
    db[MATCH_CONDITIONS] = stored([200., 10.])
    assert go(db, transport=transport) == [] and transport.asked == []


def test_a_coach_we_have_seen_ourselves_before():
    db = world()
    db[MATCH_CONDITIONS].rows.append(dict(match_key="old", team_keys=["1", "9"], start_time=START - timedelta(days=28, hours=1), teams=dict(home=dict(team="9", coach=None), away=dict(team="1", coach=dict(id=3, name="Before")))))
    shots = next(r for r in go(db) if r["stat_key"] == "totalShots")
    assert shots["coach"]["new"]["home"]["matches"] == 3


def test_a_match_without_a_place_a_forecast_or_time_left_is_not_decided():
    assert go(world(), Source(detail(venue=False))) == [] and go(world(), Source(detail(event="999"))) == []
    assert go(world(), transport=sky(hours=1)) == [] and go(world(), at=START + timedelta(minutes=1)) == []
    with pytest.raises(RuntimeError):
        go(world(), transport=sky(status=429))


def test_old_histories_stop_the_decision():
    with pytest.raises(RuntimeError):
        go(world(**{COUNT_MODELS: Models([model(), histories(NOW.timestamp() - 4 * DAY)])}))


def test_a_bet_on_old_odds_is_marked():
    assert all(r["placed_late"] for r in go(world(), at=NOW + timedelta(minutes=31)))


def test_the_list_of_places_and_coaches_is_whole():
    known = json.loads(job.KNOWN.read_text(encoding="utf-8"))
    assert len(known["cities"]) > 150 and all(-90 < c["lat"] < 90 and 2 < c["wind"] < 30 and 0 <= c["rain"] < 1 for c in [*known["cities"], dict(known["average"], lat=0)])
    assert len(known["coaches_known"]) > 50 and all(k.isdigit() and v["coach"] and v["since"] < NOW.timestamp() + 3 * DAY for k, v in known["coaches_known"].items())


def test_a_match_without_a_referee_still_has_its_place():
    assert (venue_state(detail()), venue_state(detail(venue=False)), venue_state(None), venue_state({})) == ("placed", "missing", "missing", "missing")
    config = EnrichmentSourceConfig.from_env({"RAPIDAPI_KEY": "k"})
    source = LineupSource(config, transport=lambda url, headers, timeout: Answer(dict(data=detail())))
    assert source.fetch_venue(MATCH)[:2] == ("placed", detail()) and source.fetch_details(MATCH)[:2] == ("missing", None)


# --- Grading and page

def graded():
    start = NOW - timedelta(hours=5)
    def one(key, bet, other, late=False):
        make = lambda scope, side, book: dict(scope=scope, side=side, line=8.5, book=book, odds=2., other_odds=1.8, probability=.52, ev=.04, safe_ev=.01, expected=9., market_expected=8.8)  # noqa: E731
        bet, other = (make(*b) if b else None for b in (bet, other))
        return dict(_id=f"{cm.VERSION}:{key}:shotsOnGoal", version=cm.VERSION, match_key=key, stat_key="shotsOnGoal", stage="1d", observed_at=start - timedelta(hours=24), created_at=start - timedelta(hours=20 if late else 24),
                    placed_late=late, match_start_time=start, home_team_name="A", away_team_name="B", quotes=[], bet=bet, bet_218=other, same_218=cm.same_bet(bet, other), spread=1.2,
                    forecast=dict(home=dict(plain=5., ours=6.), away=dict(plain=4., ours=4.)), weather=dict(wind=20., rain=3., factor=1.02, normal=dict(wind=12., rain=.3)),
                    coach=dict(factor=dict(home=1.03, away=1.), new=dict(home=dict(name="Ny", matches=4, own=.03, against=0.), away=None)))
    db = Database({
        CONDITIONS_TIPS: Table([one("a", ("all", "over", "unibet"), ("all", "over", "unibet")), one("b", ("all", "under", "bet365"), None, late=True), one("c", None, ("all", "over", "bet365"))]),
        CONDITIONS_RESULTS: Table(), MARKET_SNAPSHOTS: Table(), OTHER_BOOK_PRICES: Table(),
        MATCH_RESULTS_CANONICAL: Table([dict(match_key=k, status_type="finished", home_score=1, away_score=0) for k in "abc"]),
        MATCH_STATS_CANONICAL: Table([dict(match_key=k, stat_key="shotsOnGoal", period="ALL", scope=s, actual_value=v, home_value=7, away_value=3, total_value=10) for k in "abc" for s, v in (("home", 7), ("away", 3), ("all", 10))]),
    })
    settle_bet365(db, NOW, dry_run=False, source=CONDITIONS_TIPS, target=CONDITIONS_RESULTS)
    return db


def test_the_page_gets_the_bets_beside_those_of_218_on_the_same_odds():
    status, body = dispatch_get(graded(), "/api/v1/bets/conditions", {"status": ["settled"]})
    assert status == HTTPStatus.OK and (body["matches"], body["newCoaches"], body["needed"]) == (3, 3, 300) and body["counts"] == dict(pending=0, settled=2)
    assert (body["summary"]["profit"], body["with218"]["profit"], body["with218"]["settled"]) == (0, 2, 2) and body["late"] == dict(bets=1, settled=1)
    assert {n["stat"]: (n["matches"], n["better"]) for n in body["nearer"]} == dict(totalShots=(0, 0), shotsOnGoal=(3, 3), cornerKicks=(0, 0))
    bets = {b["matchKey"]: b for b in body["bets"]}
    assert (bets["a"]["same218"], bets["b"]["same218"], bets["b"]["placedLate"], bets["b"]["book"]) == (True, False, True, "bet365")
    assert bets["a"]["weather"] == dict(wind=20., rain=3., change=pytest.approx(.02)) and bets["a"]["coach"] == dict(change=dict(home=pytest.approx(.03), away=0), home=dict(name="Ny", matches=4), away=None)
    assert dispatch_get(graded(), "/api/v1/bets/conditions", {"stat": ["totalShots"]})[1]["bets"] == [] and _cache_policy("/api/v1/bets/conditions") is not None


def test_the_nightly_histories_hold_the_latest_played_matches():
    pytest.importorskip("pyarrow")
    pd = pytest.importorskip("pandas")
    from scripts.forward_v2 import train_conditions_model as nightly
    f = pd.DataFrame([dict(match_key=f"m{i}", stat=s, h=11., a=9.) for i in range(40) for s in ("totalShots", "cornerKicks")])
    m = pd.DataFrame([dict(match_key=f"m{i}", start=float(i), home="1", away="2", source="coming" if i == 39 else "app", h_totalShots_ALL=i, a_totalShots_ALL=3) for i in range(40)])
    teams = nightly.team_histories(f, m, "totalShots")
    assert len(teams["1"]) == nightly.KEPT and teams["1"][-1] == [38., 38., 11., 3., 9.] and teams["2"][-1] == [38., 3., 9., 38., 11.]


def test_the_collections_have_indexes():
    assert {CONDITIONS_TIPS, CONDITIONS_RESULTS, MATCH_CONDITIONS} <= {r["collection"] for r in build_core_index_plan()}
