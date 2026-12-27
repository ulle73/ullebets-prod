from datetime import UTC, datetime, timedelta
from http import HTTPStatus

from ullebets_v2.read_api.http import dispatch_get
from ullebets_v2.read_api.prices import read_prices
from ullebets_v2.storage.collections import FIXTURES_CANONICAL, MARKET_OFFERS, MARKET_SNAPSHOTS, OTHER_BOOK_PRICES, RAW_ODDS_KAMBI, TEAMPROFILES

NOW = datetime(2026, 12, 26, 12, tzinfo=UTC)
START = NOW + timedelta(hours=8)


class Rows(list):
    """Equality, $in and $lt, sorting and limit. The aggregation returns what the database would after its own filter."""

    def _match(self, row, query):
        for key, want in query.items():
            value = row.get(key)
            if isinstance(want, dict):
                if "$in" in want and value not in want["$in"] or "$lt" in want and not value < want["$lt"]:
                    return False
            elif value != want:
                return False
        return True

    def find(self, query, projection=None, sort=None, limit=0):
        rows = [r for r in self if self._match(r, query)]
        for key, way in reversed(sort or []):
            rows.sort(key=lambda r: r[key], reverse=way < 0)
        return rows[:limit or None]

    def find_one(self, query, projection=None):
        return next(iter(self.find(query)), None)

    def aggregate(self, stages):
        rows = sorted(self.find(stages[0]["$match"]), key=lambda r: r["fetched_at"], reverse=True)[:1]
        return iter([dict(event_id=r["event_id"], offers=r["offers"], fetched_at=r["fetched_at"], payload=dict(events=r.get("events", []))) for r in rows])


def offer(criterion, label, line, *outcomes):
    return dict(criterion=dict(id=criterion, label=label, englishLabel=label), outcomes=[
        dict(id=i, englishLabel=side, line=int(line * 1000), odds=int(odds * 1000), status=status) for i, side, odds, status in outcomes])


def snapshot(key, hours, over, under=None, label="A"):
    _, stat, scope, period, line = key.split("|")
    return dict(match_key="m", offer_key=key, snapshot_key=f"{key}{label}", stat_key=stat, scope=scope, period=period, line=float(line), event_id="77",
                raw_payload_hash="h", over_odds=over, under_odds=under, snapshot_time=START - timedelta(hours=hours))


TOTAL, HOME, AWAY = "m|cornerKicks|total|ALL|9.5", "m|shotsOnGoal|home|ALL|4.5", "m|shotsOnGoal|away|ALL|4.5"


def game(match, days, val, other):
    return dict(matchId=match, timestamp=(START - timedelta(days=days)).timestamp(), date="2026-12-01", opp="X", val=val, oppVal=other)


def database(offers, stored):
    history = lambda *games: dict(statistics={"for": {"cornerKicks": {"ALL": dict(history=list(games))}}})
    return {
        FIXTURES_CANONICAL: Rows([dict(match_key="m", start_time=START, home_team_name="Alfa", away_team_name="Beta", home_team_key="l:1", away_team_key="l:2")]),
        OTHER_BOOK_PRICES: Rows(),
        MARKET_SNAPSHOTS: Rows([snapshot(TOTAL, 30, 1.9, 1.8), snapshot(TOTAL, 50, 2.0, 1.7), snapshot(TOTAL, 30, 1.9, 1.8, "B"), snapshot(TOTAL, -1, 1.1, 5.0)]),
        MARKET_OFFERS: Rows([dict(match_key="m", offer_key=k, over_odds=o, under_odds=u) for k, (o, u) in stored.items()]),
        RAW_ODDS_KAMBI: Rows([dict(match_key="m", payload_kind="event_odds", fetched_at=NOW, event_id="77", offers=offers)]),
        TEAMPROFILES: Rows([
            dict(team_key="l:1", match_type="home", profile_date="2026-12-01", **history(game(9, 90, 1, 1))),
            dict(team_key="l:1", match_type="home", profile_date="2026-12-25", **history(game(1, 3, 7, 4), game(2, 10, 5, 2))),
            dict(team_key="l:1", match_type="away", profile_date="2026-12-25", **history(game(3, 5, 6, 6), game(4, 0, 9, 9))),
            dict(team_key="l:1", match_type="home", profile_date="current", **history(game(8, 80, 1, 1))),
        ]),
    }


CORNERS = offer(1001159897, "Antal hörnor", 9.5, (11, "Over", 1.9, "OPEN"), (12, "Under", 1.8, "OPEN"))


def test_every_capture_before_kickoff_is_one_point():
    line = read_prices(database([CORNERS], {TOTAL: (1.9, 1.8)}), "m", now=NOW)["lines"][TOTAL]
    assert [(over, under) for _, over, under in line["history"]] == [(2.0, 1.7), (1.9, 1.8)]
    assert line["links"] == {"over": "https://www.unibet.se/betting/sports/event/77?coupon=single%7C11%7C%7Cappend%7C",
                             "under": "https://www.unibet.se/betting/sports/event/77?coupon=single%7C12%7C%7Cappend%7C"}


def test_a_link_never_opens_another_line():
    # Odds that differ from the stored ones, a closed line and a line we do not have.
    body = read_prices(database([CORNERS], {TOTAL: (1.95, 1.8)}), "m", now=NOW)
    assert list(body["lines"][TOTAL]["links"]) == ["under"] and body["eventUrl"].endswith("/77")
    closed = offer(1001159897, "Antal hörnor", 9.5, (11, "Over", 1.9, "SUSPENDED"))
    assert read_prices(database([closed], {TOTAL: (1.9, 1.8)}), "m", now=NOW)["lines"][TOTAL]["links"] == {}
    # Unibet lists the teams the other way around: its home criterion is our away team.
    shots = [offer(1002035672, "Totalt antal skott på mål av Beta", 4.5, (21, "Over", 1.6, "OPEN")), offer(1002035671, "Totalt antal skott på mål av Alfa", 4.5, (22, "Over", 2.4, "OPEN"))]
    turned = read_prices(database(shots, {HOME: (2.4, None), AWAY: (1.6, None)}), "m", now=NOW)["lines"]
    assert "%7C22%7C" in turned[HOME]["links"]["over"] and "%7C21%7C" in turned[AWAY]["links"]["over"]


def test_no_links_after_kickoff_but_the_history_stays():
    body = read_prices(database([CORNERS], {TOTAL: (1.9, 1.8)}), "m", now=START + timedelta(hours=1))
    assert body["eventUrl"] is None and body["lines"][TOTAL]["links"] == {} and len(body["lines"][TOTAL]["history"]) == 2


def test_earlier_matches_come_from_the_newest_profile_and_never_after_the_match():
    earlier = read_prices(database([CORNERS], {}), "m", now=START + timedelta(days=2))["earlier"]
    assert [(m["id"], m["venue"], m["counts"]["cornerKicks"]["ALL"]) for m in earlier["home"]] == [("1", "home", [7, 4]), ("3", "away", [6, 6]), ("2", "home", [5, 2])]
    assert earlier["away"] == []


def test_the_route():
    db = database([CORNERS], {})
    assert dispatch_get(db, "/api/v1/prices/m", {})[0] == HTTPStatus.OK
    assert dispatch_get(db, "/api/v1/prices/none", {}) == (HTTPStatus.NOT_FOUND, {"error": "match_not_found"})


def test_goal_bets_need_1x2_and_total_goals_and_leave_out_closed_scores():
    from ullebets_v2.read_api.goal_bets import goal_bets
    side = lambda kind, odds, line=None, status="OPEN", label=None: dict(type=kind, odds=odds, line=line, status=status, label=label)  # noqa: E731
    made = lambda name, *sides: dict(criterion=dict(englishLabel=name), outcomes=list(sides))  # noqa: E731
    winner = made("Full Time", side("OT_ONE", 2000), side("OT_CROSS", 3400), side("OT_TWO", 3500))
    goals = [made(name, side("OT_OVER", 1900, line), side("OT_UNDER", 1850, line)) for name, line in (("Total Goals", 2500), ("Total Goals", 2000), ("Total Goals by Beta", 1500))]
    scores = made("Correct Score", side("OT_UNTYPED", 7000, label="1-0"), side("OT_UNTYPED", None, status="SUSPENDED", label="0-9"))
    event = dict(homeName="Alfa", awayName="Beta")
    players = [made("To Score", {**side(kind, odds, status=status), "participant": name}) for kind, odds, status, name in (
        ("OT_YES", 5000, "OPEN", "B Back"), ("OT_YES", 2500, "OPEN", "A Striker "), ("OT_YES", 3000, "SUSPENDED", "C Out"))]
    players += [made(f"{bet} (Settled using Opta data)", {**side("OT_YES", odds), "participant": "D Passer"}) for bet, odds in (
        ("To give an assist", 4000), ("To score or give an assist", 2000))]
    found = goal_bets([winner, *goals, scores, *players], event, NOW)
    assert (found["assists"], found["involved"]) == ([["D Passer", 4.0]], [["D Passer", 2.0]])
    assert found["scorers"] == [["A Striker", 2.5], ["B Back", 5.0]]
    assert found["three"] == [2.0, 3.4, 3.5] and found["totals"] == [[2.5, 1.9, 1.85]] and found["awayGoals"] == [[1.5, 1.9, 1.85]]
    assert found["scores"] == [[1, 0, 7.0]] and found["both"] is None
    named = [made(f"Total Goals by {name}", side("OT_OVER", 1900, 1500), side("OT_UNDER", 1850, 1500)) for name in ("Hull City", "Leeds United", "Leeds United - 1st Half")]
    found = goal_bets([winner, goals[0], *named], dict(homeName="Hull ", awayName="Leeds"), NOW)
    assert found["home"] == "Hull" and len(found["homeGoals"]) == len(found["awayGoals"]) == 1
    assert goal_bets([winner], event, NOW) is None and goal_bets(goals, event, NOW) is None


def test_goal_bets_on_one_half_stand_beside_the_others():
    from ullebets_v2.read_api.goal_bets import goal_bets
    made = lambda name, line=None, **odds: dict(criterion=dict(englishLabel=name), outcomes=[dict(type=f"OT_{kind}", odds=o, line=line, status="OPEN") for kind, o in odds.items()])  # noqa: E731
    base = [made("Full Time", ONE=2000, CROSS=3400, TWO=3500), made("Total Goals", 2500, OVER=1900, UNDER=1850)]
    nine = {f"{a}_{b}": 2000 + 100 * i for i, (a, b) in enumerate((a, b) for a in ("ONE", "CROSS", "TWO") for b in ("ONE", "CROSS", "TWO"))}
    found = goal_bets([*base, made("Half Time/Full Time", **nine), made("Half Time", ONE=2600, CROSS=2100, TWO=4100), made("2nd Half", ONE=2600, CROSS=2500),
                       made("Leeds United to Win At Least One Half", YES=1500, NO=2400), made("Total Goals - 1st Half", 1500, OVER=2700, UNDER=1400),
                       made("Total Goals - 1st Half", 500, OVER=1300, UNDER=3200), made("Total Goals by Leeds United - 2nd Half", 500, OVER=1700, UNDER=2000)],
                      dict(homeName="Hull ", awayName="Leeds"), NOW)
    halves = found["halves"]
    assert halves["breakAndEnd"] == [2.0, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8] and halves["firstResult"] == [2.6, 2.1, 4.1]
    assert halves["secondResult"] is None and halves["homeHalf"] is None and halves["awayHalf"] == [1.5, 2.4]
    assert halves["firstTotals"] == [[.5, 1.3, 3.2], [1.5, 2.7, 1.4]] and halves["secondAwayGoals"] == [[.5, 1.7, 2.0]]
    assert found["totals"] == [[2.5, 1.9, 1.85]] and found["awayGoals"] == []


def test_corner_bets_need_a_line_on_the_total_and_each_team():
    made = lambda name, line=None, status="OPEN", **odds: dict(criterion=dict(id=1, label=name, englishLabel=name), outcomes=[dict(id=9, type=f"OT_{kind}", odds=o, line=line, status=status) for kind, o in odds.items()])  # noqa: E731
    lines = [made("Total Corners", 10500, OVER=2300, UNDER=1550), made("Total Corners", 9500, OVER=1850, UNDER=1870), made("Total Corners by Hull City", 5500, OVER=1950, UNDER=1770),
             made("Total Corners by Leeds", 4500, OVER=2000, UNDER=1720)]
    more = [made("Corners 3-Way Handicap", -2000, ONE=2500, CROSS=7000, TWO=1800), made("Most Corners", 0, ONE=1700, CROSS=8000, TWO=2600), made("Most Corners - 2nd Half", 0, ONE=2000, CROSS=5500),
            made("Total Corners - 1st Half", 4500, OVER=1900, UNDER=1800), made("Total Corners By Leeds United - 2nd Half", 1500, OVER=1400, UNDER=2700),
            made("Total Corners - 1st Half", 5500, "SUSPENDED", OVER=2900, UNDER=1400), made("Total Corners", 9000, OVER=1700, UNDER=2000), made("Total Corners Interval - 0:00-14:59", 500, OVER=1500)]
    db = database([*lines, *more], {})
    db[RAW_ODDS_KAMBI][0]["events"] = [dict(homeName="Hull ", awayName="Leeds")]
    body = read_prices(db, "m", now=NOW)
    found = body["cornerBets"]
    assert body["goalBets"] is None and found["home"] == "Hull" and found["fetchedAt"] == NOW.isoformat()
    assert found["whole"] == dict(most=[1.7, 8.0, 2.6], totals=[[9.5, 1.85, 1.87], [10.5, 2.3, 1.55]], home=[[5.5, 1.95, 1.77]], away=[[4.5, 2.0, 1.72]])
    assert found["handicap"] == [[-2.0, 2.5, 7.0, 1.8]] and found["first"]["totals"] == [[4.5, 1.9, 1.8]]
    assert found["second"] == dict(most=None, totals=[], home=[], away=[[1.5, 1.4, 2.7]])
    db[RAW_ODDS_KAMBI][0]["offers"] = [*lines[:3], *more]
    assert read_prices(db, "m", now=NOW)["cornerBets"] is None
    assert read_prices(db, "m", now=START + timedelta(hours=1))["cornerBets"] is None
