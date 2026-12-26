from datetime import UTC, datetime

from ullebets_v2.read_api import recent
from ullebets_v2.read_api.recent import read_recent


class Collection:
    def __init__(self, rows):
        self.rows = rows

    def find(self, query, projection=None):
        if "$or" in query:
            keys = query["$or"][0]["home_team_key"]["$in"]
            return [r for r in self.rows if {r["home_team_key"], r["away_team_key"]} & set(keys) and r["start_time"] < query["start_time"]["$lt"]]
        return [r for r in self.rows if r["match_key"] in query["match_key"]["$in"]]

    def distinct(self, field, query):
        return [r[field] for r in self.rows if r["match_key"] in query["match_key"]["$in"] and r["status_type"] in query["status_type"]["$in"]]


def match(day, home, away, score):
    return {"match_key": f"m{day}", "start_time": datetime(2026, 12, day, tzinfo=UTC), "home_team_key": home, "away_team_key": away,
            "home_team_name": home, "away_team_name": away, "home_score": score[0], "away_score": score[1]}


def test_newest_first_from_the_teams_own_side_without_later_or_stopped_matches() -> None:
    results = [match(day, "a", "x", (1, 0)) for day in range(1, 8)] + [match(9, "b", "a", (0, 2)), match(10, "a", "y", (0, 0)), match(20, "a", "y", (9, 9))]
    database = {
        "match_results_canonical": Collection(results),
        "fixtures_canonical": Collection([{"match_key": "m10", "status_type": "canceled"}]),
        "match_stats_canonical": Collection([{"match_key": "m9", "scope": "home", "actual_value": 1.5}, {"match_key": "m9", "scope": "away", "actual_value": 0.5},
                                             {"match_key": "m7", "scope": "home", "actual_value": 1.0}]),
    }

    found = read_recent(database, "a", "b", datetime(2026, 12, 20, tzinfo=UTC))

    assert [row["matchKey"] for row in found["home"]] == ["m9", "m7", "m6", "m5", "m4"]
    first = found["home"][0]
    assert (first["atHome"], first["opponentKey"], first["scored"], first["conceded"], first["expectedScored"], first["expectedConceded"]) == (False, "b", 2, 0, 0.5, 1.5)
    assert found["home"][1]["expectedScored"] is None  # one side alone says nothing
    assert [(row["matchKey"], row["scored"]) for row in found["away"]] == [("m9", 0)]
    assert [row["matchKey"] for row in found["meetings"]] == ["m9"]


def test_a_team_gets_its_last_results_and_no_place_without_a_table(monkeypatch) -> None:
    monkeypatch.setattr(recent, "read_league_table", lambda database, league: None)
    monkeypatch.setattr(recent, "read_season_goals", lambda *rest: None)
    database = {"match_results_canonical": Collection([match(day, "a", "x", (1, 0)) for day in range(1, 8)]), "fixtures_canonical": Collection([]),
                "match_stats_canonical": Collection([]), "raw_shotmaps": Collection([])}
    monkeypatch.setattr(recent.service, "utc_now", lambda: datetime(2026, 12, 7, tzinfo=UTC))

    found = recent.read_team_context(database, "a", "league")

    assert [row["matchKey"] for row in found["recent"]] == ["m6", "m5", "m4", "m3", "m2"]
    assert found["place"] is None
    assert found["shots"] is None


def test_goals_of_the_season_leave_out_other_seasons_later_and_stopped_matches() -> None:
    from tests.v2.test_read_api import FakeCollection, FakeDatabase

    scores = {1: (2, 1), 2: (0, 0), 3: (3, 1), 4: (1, 0), 5: (2, 2), 6: (9, 9), 7: (9, 9), 25: (9, 9)}
    results = [match(day, *(("a", "x") if day % 2 else ("x", "a")), score) for day, score in scores.items()]
    fixtures = [{"match_key": r["match_key"], "league_key": "league", "start_time": r["start_time"], "season_id": 1 if r["match_key"] == "m6" else 2,
                 "status_type": "abandoned" if r["match_key"] == "m7" else "finished"} for r in results]
    database = FakeDatabase(fixtures_canonical=FakeCollection(fixtures), match_results_canonical=FakeCollection(results))

    found = recent.read_season_goals(database, "league", {"team": "a", "new": "y"}, datetime(2026, 12, 20, tzinfo=UTC), 2)

    assert found["team"]["all"] == {"matches": 5, "over15": 3, "over25": 3, "over35": 2, "both": 3, "clean": 1, "blank": 2}
    assert found["team"]["away"] == {"matches": 2, "over15": 0, "over25": 0, "over35": 0, "both": 0, "clean": 1, "blank": 2}
    assert found["new"] is None  # too few matches
    assert (found["league"]["matches"], found["league"]["over25"], found["league"]["clean"]) == (10, 6, 3)
    assert recent.read_season_goals(database, "league", {"team": "a"}, datetime(2026, 12, 20, tzinfo=UTC))["team"] == found["team"]
    assert recent.read_season_goals(database, None, {"team": "a"}, datetime(2026, 12, 20, tzinfo=UTC)) is None


def test_the_served_match_and_team_carry_the_context() -> None:
    """Two functions share the name read_match_detail. What counts is what the address answers."""
    from tests.v2.test_read_api import FakeCollection, FakeDatabase

    from ullebets_v2.read_api.http import dispatch_get

    coming = {**match(1, "a", "b", (None, None)), "match_key": "next", "start_time": datetime(2099, 1, 1, tzinfo=UTC),
              "fixture_date_stockholm": "2099-01-01", "league_key": "league"}
    table = {"league_key": "league", "fetched_at": datetime(2026, 12, 26, tzinfo=UTC), "rows": [
        {"position": n, "team_key": key, "team_name": key, "played": 1, "won": 0, "drawn": 0, "lost": 0, "scored": 0, "conceded": 0, "points": 9 - n,
         "expected_scored": None, "expected_conceded": None, "zone": None} for n, key in ((1, "b"), (2, "a"))]}
    database = FakeDatabase(
        fixtures_canonical=FakeCollection([coming]), match_results_canonical=FakeCollection([match(5, "a", "x", (2, 1))]),
        support_teams=FakeCollection([{"team_key": "a", "league_key": "league", "team_name": "a"}]),
        support_leagues=FakeCollection([{"league_key": "league", "league_name": "League"}]), league_tables=FakeCollection([table]))

    game = dispatch_get(database, "/api/v1/matches/next", {})[1]["context"]
    team = dispatch_get(database, "/api/v1/teams/a", {})[1]["context"]

    assert [row["matchKey"] for row in game["home"]] == ["m5"]
    assert game["places"] == {"home": {"position": 2, "points": 7}, "away": {"position": 1, "points": 8}}
    assert [row["matchKey"] for row in team["recent"]] == ["m5"]
    assert team["place"] == {"position": 2, "points": 7, "teams": 2}


def test_the_model_ids_are_asked_for_until_the_counts_add_up() -> None:
    from ullebets_v2.read_api.service import _indexed_values

    class Scores:
        def __init__(self, values, stuck=False):
            self.values, self.stuck, self.asked = values, stuck, 0

        def count_documents(self, query):
            return sum(not query or value == query["model_id"] for value in self.values)

        def find_one(self, query, projection):
            self.asked += 1
            left = [value for value in self.values if self.stuck or value not in query["model_id"]["$nin"]]
            return {"model_id": left[0]} if left else None

    scores = Scores(["v2", "v1", "v2", "v6"])
    assert _indexed_values(scores, "model_id") == (["v1", "v2", "v6"], 4)
    assert scores.asked == 3  # a search for a fourth would read every document
    assert _indexed_values(Scores(["v1", "v2"], stuck=True), "model_id") == (["v1"], 2)
    assert _indexed_values(Scores(["v1", None]), "model_id") == (["v1"], 2)
    assert _indexed_values(Scores([]), "model_id") == ([], 0)
