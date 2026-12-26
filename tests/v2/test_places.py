from __future__ import annotations

from ullebets_v2.teamprofiles.places import places
from ullebets_v2.teamprofiles.specials import assign_special_ranks


def test_equal_values_share_the_place_whatever_order_they_come_in() -> None:
    values = {"a": 5.0, "b": 7.5, "c": 5.0, "d": 4.0, "e": 0.1 + 0.2, "f": 0.3}
    expected = {"b": 1, "a": 2, "c": 2, "d": 4, "e": 5, "f": 5}
    assert places(values) == expected
    assert places(dict(reversed(values.items()))) == expected
    assert places(values, lowest_first=True) == {"e": 1, "f": 1, "d": 3, "a": 4, "c": 4, "b": 6}
    assert places({}) == {}


def test_shots_and_first_goal_share_places_and_the_quickest_goal_comes_first() -> None:
    def profile(value: float | None) -> dict:
        window = {"0-10": value}
        return {"specials": {"shotsPerMinute": {side: {"leading": value} for side in ("for", "against")},
                             "shotsPerTenMinutes": {side: dict(window) for side in ("for", "against")},
                             "firstGoal": {"scoreFirstPercentage": value, "averageTimeScoredFirst": value}}}

    profiles = [profile(2.0), profile(3.0), profile(2.0), profile(None), profile(1.0)]
    assign_special_ranks(profiles)
    specials = [row["specials"] for row in profiles]
    assert [row["shotsPerMinute"]["for"]["rank-leading"] for row in specials] == [2, 1, 2, None, 4]
    assert [row["shotsPerTenMinutes"]["against"]["rank-0-10"] for row in specials] == [2, 1, 2, None, 4]
    assert [row["firstGoal"]["rank-scoreFirstPercentage"] for row in specials] == [2, 1, 2, None, 4]
    assert [row["firstGoal"]["rank-averageTimeScoredFirst"] for row in specials] == [2, 4, 2, None, 1]
