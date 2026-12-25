from datetime import UTC, datetime, timedelta

from tests.v2.test_read_api import FakeCollection

from ullebets_v2.read_api.lineups import read_lineup, read_referee

START = datetime(2026, 12, 26, 15, tzinfo=UTC)


class Database(dict):
    def __missing__(self, name):
        return FakeCollection()


def payload(first: str) -> dict:
    team = {"formation": "4-4-2", "players": [
        {"player": {"id": 1, "name": first, "shortName": first}, "position": "F", "substitute": False},
        {"player": {"id": 2, "name": "Bänk"}, "position": "M", "substitute": True}],
        "missingPlayers": [{"player": {"id": 3, "name": "Skadad"}, "type": "missing"}, {"player": {"id": 4, "name": "Osäker"}, "type": "doubtful"}]}
    return {"home": team, "away": team}


def row(state: str, minutes: int, name: str = "A") -> dict:
    at = START - timedelta(minutes=minutes)
    return {"match_key": "m", "state": state, "payload": None if state == "missing" else payload(name), "first_seen_at": at, "last_seen_at": at}


def test_a_confirmed_lineup_beats_a_later_preliminary_one():
    lineup = read_lineup(Database(raw_lineups=FakeCollection([row("predicted", 70, "Tidig"), row("confirmed", 60, "Klar"), row("predicted", 50, "Sen")])), "m")
    assert lineup["confirmed"] is True
    assert lineup["seenAt"].startswith("2026-12-26T14:00")
    assert lineup["home"]["starters"] == [{"playerId": 1, "name": "Klar", "position": "F"}]
    assert lineup["home"]["bench"] == [{"playerId": 2, "name": "Bänk"}]
    assert [(p["name"], p["doubtful"]) for p in lineup["away"]["missing"]] == [("Skadad", False), ("Osäker", True)]


def test_the_newest_preliminary_lineup_is_used_until_then():
    lineup = read_lineup(Database(raw_lineups=FakeCollection([row("missing", 40), row("predicted", 70, "Tidig"), row("predicted", 50, "Sen")])), "m")
    assert (lineup["confirmed"], lineup["home"]["starters"][0]["name"]) == (False, "Sen")


def test_nothing_captured_gives_nothing():
    assert read_lineup(Database(), "m") is None
    assert read_lineup(Database(raw_lineups=FakeCollection([row("missing", 40)])), "m") is None
    assert read_referee(Database(), "m") is None


def test_the_referee_with_yellow_cards_per_match():
    details = FakeCollection([{"match_key": "m", "fetched_at": START, "referee": {"name": "Domare", "games": 200, "yellowCards": 650}}])
    assert read_referee(Database(raw_match_details=details), "m") == {"name": "Domare", "games": 200, "yellowPerGame": 3.25}
