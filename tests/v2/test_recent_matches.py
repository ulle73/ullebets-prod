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
    database = {"match_results_canonical": Collection([match(day, "a", "x", (1, 0)) for day in range(1, 8)]), "fixtures_canonical": Collection([]),
                "match_stats_canonical": Collection([])}
    monkeypatch.setattr(recent.service, "utc_now", lambda: datetime(2026, 12, 7, tzinfo=UTC))

    found = recent.read_team_context(database, "a", "league")

    assert [row["matchKey"] for row in found["recent"]] == ["m6", "m5", "m4", "m3", "m2"]
    assert found["place"] is None
