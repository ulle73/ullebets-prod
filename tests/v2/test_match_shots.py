from tests.v2.test_read_api import FakeCollection, FakeDatabase

from ullebets_v2.read_api.match_shots import complete, read_match_shots, read_team_shots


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


def test_a_team_gets_its_own_and_given_away_shots_from_whole_maps_only():
    def result(number: int, **more) -> dict:
        return {"match_key": f"m{number}", "home_team_key": "a" if number % 2 else "b", "away_team_key": "b" if number % 2 else "a",
                "home_score": 1, "away_score": 0, **more}

    shots = [shot(True, 7, "goal", playerCoordinates={"x": 5, "y": 20}), shot(False, 9), shot(False, 20, situation="penalty")]
    database = FakeDatabase(raw_shotmaps=FakeCollection(
        [{"match_key": f"m{n}", "payload": shots} for n in range(1, 7)] + [{"match_key": "m1", "payload": shots[:1]}]))
    results = [result(n) for n in range(1, 7)]
    found = read_team_shots(database, results, "a")
    assert (found["matches"], len(found["own"]), len(found["against"])) == (6, 6, 6)
    assert sum(s["kind"] == "goal" for s in found["own"]) == 3
    assert found["own"][0] == {"x": 5, "y": 20, "kind": "goal", "xg": 0.12}
    assert read_team_shots(database, [*results[:5], result(6, home_score=2)], "a")["matches"] == 5
    assert read_team_shots(database, results[:4], "a") is None
    assert read_team_shots(database, [], "a") is None
