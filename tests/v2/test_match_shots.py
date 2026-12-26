from tests.v2.test_read_api import FakeCollection, FakeDatabase

from ullebets_v2.read_api.match_shots import complete, read_match_shots


def shot(home: bool, minute: int, kind: str = "miss", **more) -> dict:
    return {"isHome": home, "time": minute, "shotType": kind, "situation": "assisted", "bodyPart": "head", "xg": 0.12345,
            "playerCoordinates": {"x": 10, "y": 50, "z": 0}, "player": {"id": 1, "name": "Lång Namn", "shortName": "L. Namn"}, **more}


def read(shots, incidents=()):
    return read_match_shots(FakeDatabase(
        raw_shotmaps=FakeCollection([{"match_key": "m", "payload": p} for p in shots]),
        raw_incidents=FakeCollection([{"match_key": "m", "payload": {"incidents": list(incidents)}}])), "m")


def test_the_longest_map_is_read_in_playing_order_and_an_own_goal_is_named():
    own = shot(False, 62, "goal", goalType="own", xg=None)
    found = read([[shot(True, 5)], {"shotmap": [own, shot(True, 45, addedTime=2), shot(True, 45), shot(True, 7, "goal", goalType="regular")]}])
    assert [(s["minute"], s["added"], s["kind"]) for s in found["shots"]] == [(7, None, "goal"), (45, None, "miss"), (45, 2, "miss"), (62, None, "own")]
    assert found["shots"][0] == {"home": True, "minute": 7, "added": None, "player": "L. Namn", "kind": "goal", "situation": "assisted",
                                 "head": True, "x": 10, "y": 50, "xg": 0.123}
    assert found["shots"][-1]["xg"] is None


def test_only_a_map_with_every_goal_is_shown():
    found = read([[shot(True, 7, "goal"), shot(False, 62, "goal", goalType="own")]])
    assert complete(found, {"home_score": 1, "away_score": 1}) is found
    assert complete(found, {"home_score": 2, "away_score": 1}) is None
    assert complete(found, None) is None
    assert complete(read([]), {"home_score": 0, "away_score": 0}) is None


def test_a_shot_without_a_place_and_a_card_outside_playing_time_are_left_out():
    card = {"incidentType": "card", "incidentClass": "red", "isHome": False, "time": 55, "player": {"name": "Röd"}}
    found = read([[shot(True, 7), shot(True, 8, playerCoordinates=None)]], [
        card, {**card, "time": -5}, {**card, "rescinded": True}, {**card, "incidentClass": "yellow"}, {**card, "incidentClass": "yellowRed", "time": 80}])
    assert len(found["shots"]) == 1
    assert [(c["minute"], c["player"], c["home"]) for c in found["redCards"]] == [(55, "Röd", False), (80, "Röd", False)]
