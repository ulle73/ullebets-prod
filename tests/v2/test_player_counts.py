from tests.v2.test_team_habits import league
from ullebets_v2.teamprofiles.players import load_player_stats, new_starters, player_counts
from ullebets_v2.teamprofiles.service import build_teamprofile_docs


def documents(results: list[dict]) -> list[dict]:
    """Player 1 fouls twice a match, player 2 tackles, player 3 plays only the first matches and player 4 only four."""
    rows = []
    for index, result in enumerate(results):
        sides = {}
        for side in ("home", "away"):
            team = result[f"{side}_team_key"]
            players = [(1, {"fouls": 2}), (2, {"totalTackle": 3, "wasFouled": 1, "keyPass": 2, "goalAssist": 1}), *([(3, {"fouls": 5})] if index < len(results) // 2 else []),
                       *([(4, {"fouls": 9})] if index >= len(results) - 4 else [])]
            sides[side] = [{"player_id": f"{team}{n}", "name": f"{team}{n}", "position": "M", "statistics": {"minutesPlayed": 90, **s}} for n, s in players]
        rows.append({"match_key": result["match_key"], **sides})
    return rows


def test_counts_only_matches_played_by_those_still_playing():
    results = league()[0]
    rows = {row["playerId"]: row for row in player_counts(results, documents(results))["a"]}
    assert set(rows) == {"a1", "a2"}
    assert rows["a1"]["matches"] == len(rows["a1"]["fouls"]) <= 10
    assert set(rows["a1"]["fouls"]) == {2} and set(rows["a1"]["tackles"]) == {0}
    assert set(rows["a2"]["keyPasses"]) == {2} and set(rows["a2"]["assists"]) == {1} and set(rows["a1"]["assists"]) == {0}
    assert set(rows["a2"]["tackles"]) == {3} and set(rows["a2"]["fouled"]) == {1}


def test_says_nothing_while_the_last_matches_are_not_fetched():
    results = league()[0]
    assert player_counts(results, documents(results)[:-9]).get("a") is None
    assert player_counts(results, []) == {}


def test_profiles_carry_the_players_and_nothing_from_the_day_itself():
    results, stats, shots, goals = league()
    base = dict(
        match_stats_canonical=[{"match_key": k[0], "stat_key": k[1], "period": k[2], "scope": k[3], "actual_value": v} for k, v in stats.items()],
        match_results_canonical=results, support_docs={"teams": [], "leagues": []}, profile_date=results[-1]["source_date"],
        raw_incidents=[{"match_key": k, "payload": v} for k, v in goals.items()], raw_shotmaps=[{"match_key": k, "payload": v} for k, v in shots.items()])
    before = [row for row in results if row["source_date"] < results[-1]["source_date"]]
    expected = player_counts(before, documents(results))
    plain, docs = build_teamprofile_docs(**base), build_teamprofile_docs(**base, raw_player_stats=documents(results))
    assert expected["a"]
    for old, new in zip(plain, docs):
        habits = dict(new["specials"]["habits"])
        assert habits.pop("players") == expected[new["team_key"]]
        assert habits == old["specials"]["habits"]
        assert new["statistics"] == old["statistics"]  # the model reads these


def test_reads_only_the_fields_in_use():
    asked = []

    class Collection:
        def find(self, query, projection):
            asked.append((query, projection))
            return [{"match_key": key} for key in query["match_key"]["$in"]]

    assert len(load_player_stats({"raw_player_stats": Collection()}, {f"m{n}" for n in range(60)})) == 60
    assert [len(query["match_key"]["$in"]) for query, _ in asked] == [50, 10]
    assert asked[0][1]["home.statistics.totalTackle"] == 1 and "home.statistics" not in asked[0][1]


def elevens(results: list[dict], fresh: int) -> list[dict]:
    """Every team starts with players 0 to 10, but team a swaps `fresh` of them in every second of its matches."""
    rows, played = [], {}
    for result in results:
        sides = {}
        for side in ("home", "away"):
            team = result[f"{side}_team_key"]
            played[team] = number = played.get(team, 0) + 1
            swapped = fresh if team == "a" and number % 2 else 0
            sides[side] = [{"player_id": n + 100 * (n < swapped), "substitute": False, "statistics": {"minutesPlayed": 90}} for n in range(11)] + [
                {"player_id": 50, "substitute": True, "statistics": {"minutesPlayed": 10}}]
        rows.append({"match_key": result["match_key"], **sides})
    return rows


def test_new_starters_are_counted_from_the_match_before():
    results = league()[0]
    rows = new_starters(results, elevens(results, 4))
    assert {row[0] for row in rows["a"]} == {4.0} and {row[0] for row in rows["b"]} == {0.0}
    # A match without players, or a long break, has nothing before it to compare with.
    hole = [row for row in elevens(results, 4) if row["match_key"] != results[len(results) // 2]["match_key"]]
    assert len(new_starters(results, hole)["a"]) + len(new_starters(results, hole)["b"]) < len(rows["a"]) + len(rows["b"])
    apart = [{**row, "start_time": row["start_time"] + 30 * index * (results[1]["start_time"] - results[0]["start_time"])} for index, row in enumerate(results)]
    assert not any(new_starters(apart, elevens(results, 4)).values())


def test_profiles_rank_the_team_that_changes_most():
    results, stats, shots, goals = league()
    docs = build_teamprofile_docs(
        match_stats_canonical=[{"match_key": k[0], "stat_key": k[1], "period": k[2], "scope": k[3], "actual_value": v} for k, v in stats.items()],
        match_results_canonical=results, support_docs={"teams": [], "leagues": []}, raw_player_stats=elevens(results, 4),
        raw_incidents=[{"match_key": k, "payload": v} for k, v in goals.items()], raw_shotmaps=[{"match_key": k, "payload": v} for k, v in shots.items()])
    traits = {doc["team_key"]: doc["specials"]["habits"]["traits"] for doc in docs}
    assert traits["a"]["newStarters"]["rank"] == 1 and traits["a"]["newStarters"]["value"] > 3.5 and traits["a"]["newStarters"]["clear"]
    assert traits["b"]["newStarters"]["value"] < 0.5
