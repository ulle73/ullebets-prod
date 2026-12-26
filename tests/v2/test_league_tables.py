from copy import deepcopy
from datetime import UTC, datetime

import pytest

from tests.v2.test_teamprofiles import FakeCollection
from ullebets_v2.enrichment.live import EnrichmentSourceConfig, HttpJsonResponse
from ullebets_v2.support.tables import read_league_table, refresh_league_tables, table_rows

NOW = datetime(2026, 12, 26, tzinfo=UTC)


def team(position, number, wins, losses, goals, against, points, **more):
    return {"position": position, "team": {"id": number, "name": f"Team {number}"}, "matches": wins + losses, "wins": wins, "draws": 0, "losses": losses,
            "scoresFor": goals, "scoresAgainst": against, "points": points, "expectedGoals": 1.5, "expectedGoalsAgainst": 2.5, **more}


ANSWER = {"standings": [{"type": "total", "rows": [team(1, 7, 2, 0, 5, 1, 6, promotion={"text": "Promotion"}), team(2, 9, 0, 2, 1, 5, -4)]}]}


def test_rows_keep_a_deduction_and_the_goals_the_chances_were_worth() -> None:
    first, last = table_rows(ANSWER, "league")

    assert (first["team_key"], first["points"], first["zone"], first["expected_scored"]) == ("league:7", 6, "Promotion", 1.5)
    assert (last["points"], last["zone"]) == (-4, None)


@pytest.mark.parametrize("change", [{"matches": 3}, {"points": 7}, {"scoresFor": 6}, {"position": 2}, {"points": None}])
def test_a_table_that_does_not_add_up_is_refused(change) -> None:
    answer = deepcopy(ANSWER)
    answer["standings"][0]["rows"][0].update(change)

    with pytest.raises(ValueError):
        table_rows(answer, "league")


class Sorted(list):
    def sort(self, order):
        (field, way), = order
        return Sorted(sorted(self, key=lambda row: row[field], reverse=way < 0))

    def limit(self, count):
        return self[:count]


class Collection(FakeCollection):
    def find(self, query=None, projection=None):
        return Sorted(dict(d) for d in self.docs if d.get("league_key") == (query or {}).get("league_key", d.get("league_key")))

    def find_one(self, query, projection=None):
        return next(iter(self.find(query)), None)


def test_a_league_that_fails_keeps_its_old_table_and_the_season_is_the_newest() -> None:
    old = {"league_key": "b", "season_id": 1, "fetched_at": "earlier", "rows": []}
    database = {
        "support_leagues": Collection([{"league_key": "a", "league_id": 10}, {"league_key": "b", "league_id": 20}]),
        "fixtures_canonical": Collection([{"league_key": "a", "season_id": 1, "start_time": 1}, {"league_key": "a", "season_id": 2, "start_time": 5},
                                          {"league_key": "b", "season_id": 3, "start_time": 5}]),
        "league_tables": Collection([dict(old)]),
    }
    asked = []

    def transport(url, headers, timeout):
        asked.append((url.split("?")[1], headers["x-rapidapi-key"]))
        if headers["x-rapidapi-key"] == "empty" or "=20&" in url:
            return HttpJsonResponse(status=429, headers={}, data=None)
        return HttpJsonResponse(status=200, headers={}, data=ANSWER)

    source = EnrichmentSourceConfig.from_env({"RAPIDAPI_KEYS": "empty,full"})
    dry = refresh_league_tables(database, source=source, transport=transport, now=NOW)
    assert len(database["league_tables"].docs) == 1 and list(dry["failed"]) == ["b"]

    refresh_league_tables(database, source=source, transport=transport, now=NOW, write=True)
    assert asked[1] == ("tournamentId=10&seasonId=2&type=total", "full")
    assert database["league_tables"].docs[0] == old
    assert read_league_table(database, "a")["rows"][0]["teamKey"] == "league:7".replace("league", "a")
    assert read_league_table(database, "c") is None
