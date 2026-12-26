from __future__ import annotations

import unittest
from datetime import UTC, datetime, timedelta

from ullebets_v2.read_api import service
from ullebets_v2.read_api.habits import read_habits
from ullebets_v2.teamprofiles.habits import build_team_habits, goal_rates, with_zeros
from ullebets_v2.teamprofiles.service import build_teamprofile_docs
from ullebets_v2.teamprofiles.leagues import compare, league_numbers

TEAMS = ["a", "b", "c", "d"]
START = datetime(2026, 9, 1, 18, tzinfo=UTC)


def shot(home: bool, player: int, *, head: bool = False, corner: bool = False, minute: int = 30, kind: str = "miss") -> dict:
    return {"isHome": home, "player": {"id": player, "shortName": f"P{player}", "position": "F"}, "time": minute, "shotType": kind,
            "situation": "corner" if corner else "assisted", "bodyPart": "head" if head else "right-foot", "playerCoordinates": {"x": 10, "y": 50}}


def league(rounds: int = 6) -> tuple[list[dict], dict, dict, dict]:
    """Team a heads half its shots; nobody else does. Team a always scores first."""
    results, stats, shots, goals, number = [], {}, {}, {}, 0
    for r in range(rounds):
        for home in TEAMS:
            for away in TEAMS:
                if home == away or (r + TEAMS.index(home) + TEAMS.index(away)) % 2:
                    continue
                number += 1
                key, day = f"m{number}", START + timedelta(days=number)
                results.append({"match_key": key, "source_date": day.date().isoformat(), "start_time": day, "league_key": "l",
                                "home_team_key": home, "away_team_key": away, "home_team_name": home, "away_team_name": away,
                                "home_score": 1, "away_score": 0, "source_match_id": number, "status": "finished"})
                shots[key] = [shot(side, 10 * TEAMS.index(team) + i % 3, head=team == "a" and i % 2 == 0, corner=i == 0, kind="save" if i == 0 else "miss")
                              for side, team in ((True, home), (False, away)) for i in range(8 + (number + side) % 2)]
                goals[key] = [{"incidentType": "goal", "time": 20, "isHome": away != "a"}, {"incidentType": "goal", "time": 70, "isHome": away == "a"}]
                for side in ("home", "away"):
                    stats[key, "totalShots", "ALL", side] = float(sum(s["isHome"] is (side == "home") for s in shots[key]))
                for side, value in (("home", 6.0), ("away", 4.0)):
                    stats[key, "cornerKicks", "ALL", side] = value + (3 if (home if side == "away" else away) == "d" else 0)
    return results, stats, shots, goals


class HabitTest(unittest.TestCase):
    def build(self, **change):
        results, stats, shots, goals = league()
        return build_team_habits(results=change.get("results", results), stats=stats, shots_by_match=change.get("shots", shots),
                                 incidents_by_match=change.get("incidents", goals))

    def test_a_real_habit_stands_out_and_is_pulled_toward_the_league(self) -> None:
        teams = self.build()
        header = teams["a"]["traits"]["headerShare"]
        self.assertTrue(header["clear"])
        self.assertEqual((header["rank"], header["teams"]), (1, 4))
        self.assertLess(header["leagueAverage"], header["expected"])
        self.assertLess(header["expected"], header["value"])
        self.assertFalse(teams["b"]["traits"]["setPieceShare"]["clear"])
        self.assertGreater(teams["a"]["traits"]["firstGoal"]["value"], teams["b"]["traits"]["firstGoal"]["value"])

    def test_an_own_goal_is_no_shot_and_a_shot_cleared_off_the_line_is_on_target(self) -> None:
        _, _, shots, _ = league()
        before = self.build()
        own_goals = {key: [*found, {**shot(True, 999, kind="goal"), "goalType": "own"}] for key, found in shots.items()}
        self.assertEqual(self.build(shots=own_goals), before)
        cleared = {key: [{**s, "shotType": "blocked-off-line"} if s["shotType"] == "save" else s for s in found] for key, found in shots.items()}
        self.assertEqual(self.build(shots=cleared)["a"]["shooters"], before["a"]["shooters"])
        self.assertTrue(any(row["onTarget"] for row in before["a"]["shooters"]))

    def test_an_offside_trap_is_read_from_the_opponents_offsides(self) -> None:
        results, stats, _, _ = league()
        for number, r in enumerate(results):
            for side, other in (("home", "away"), ("away", "home")):
                stats[r["match_key"], "offsides", "ALL", side] = 3.5 + number % 3 if r[f"{other}_team_key"] == "a" else 1.0
        teams = build_team_habits(results=results, stats=stats, shots_by_match={}, incidents_by_match={})
        trap = teams["a"]["traits"]["offsidesAgainst"]
        self.assertEqual((trap["value"] > 3, trap["clear"], trap["rank"]), (True, True, 1))
        self.assertLess(teams["b"]["traits"]["offsidesAgainst"]["value"], 2)
        self.assertNotIn("fouls", teams["a"]["traits"])
        trapper, other = (teams[team]["nextCounts"]["offsides"] for team in ("a", "b"))
        self.assertGreater(trapper["drawn"], 1)
        self.assertLess(other["drawn"], 0)
        self.assertNotIn("fouls", teams["a"]["nextCounts"])

    def test_a_match_without_a_card_counts_as_zero_and_not_as_missing(self) -> None:
        results, stats, _, _ = league()
        for number, r in enumerate(results):
            for side in ("home", "away"):
                stats[r["match_key"], "cornerKicks", "ALL", side] = 5.0
                if number % 2:
                    stats[r["match_key"], "yellowCards", "ALL", side] = 2.0
        cards = build_team_habits(results=results, stats=stats, shots_by_match={}, incidents_by_match={})["a"]["nextCounts"]["yellowCards"]
        self.assertAlmostEqual((cards["home"] + cards["away"]) / 2, 1.0, delta=0.05)
        # A match without any statistics says nothing.
        self.assertEqual(with_zeros([{"match_key": "x"}], {}), {})

    def test_a_league_is_told_apart_only_when_the_gap_is_clear(self) -> None:
        def numbers(home: int, corners: float) -> dict:
            rows = [{"match_key": str(i), "source_date": f"2026-10-{i % 28 + 1:02d}", "home_score": home, "away_score": i % 2} for i in range(100)]
            stats = {(str(i), "cornerKicks", "ALL", side): corners + i % 3 for i in range(100) for side in ("home", "away")}
            return league_numbers([*rows, {"match_key": "x", "home_score": None, "away_score": None}], stats)

        many, few = (compare({"many": numbers(4, 5.0), "few": numbers(1, 5.1)})[key] for key in ("many", "few"))
        self.assertEqual((many["matches"], many["from"]), (100, "2026-10-01"))
        self.assertEqual((many["stats"]["goals"], few["stats"]["goals"]), ({"value": 4.5, "clear": 1}, {"value": 1.5, "clear": -1}))
        self.assertEqual((few["stats"]["draw"]["value"], many["stats"]["over25"]["value"], many["stats"]["bothScore"]["value"], many["stats"]["homeWin"]["value"]), (0.5, 1, 0.5, 1))
        self.assertEqual(many["stats"]["cornerKicks"]["clear"], 0)
        self.assertNotIn("fouls", many["stats"])
        self.assertIsNone(league_numbers([], {}))

    def test_goal_kicks_are_left_out_where_they_did_not_hold(self) -> None:
        results, _, _, _ = league()
        stats = {(r["match_key"], stat, "ALL", side): 5.0 for r in results for stat in ("goalKicks", "throwIns", "totalShots") for side in ("home", "away")}
        shown = {}
        for name in ("championship", "premier-league"):
            rows = [{**r, "league_key": name} for r in results]
            shown[name] = set(build_team_habits(results=rows, stats=stats, shots_by_match={}, incidents_by_match={})["a"]["nextCounts"])
        self.assertEqual(shown, {"championship": {"throwIns"}, "premier-league": {"throwIns", "goalKicks"}})

    def test_goals_to_expect_are_pulled_toward_the_league(self) -> None:
        results, stats, _, _ = league()
        for r in results:
            r["home_score"], r["away_score"] = (3 if r[f"{side}_team_key"] == "a" else 1 for side in ("home", "away"))
        teams = build_team_habits(results=results, stats=stats, shots_by_match={}, incidents_by_match={})
        strong, other = teams["a"]["goals"], teams["b"]["goals"]
        self.assertGreater(strong["scored"], 1.3)
        self.assertLess(strong["scored"], 3)
        self.assertGreater(other["given"], strong["given"])
        self.assertEqual((strong["home"], strong["away"]), (other["home"], other["away"]))
        self.assertIsNone(build_team_habits(results=results[:4], stats=stats, shots_by_match={}, incidents_by_match={})["a"]["goals"])

    def test_goals_use_the_xg_of_the_match_without_a_shot_map(self) -> None:
        results, _, shots, _ = league(rounds=8)
        xg = {(r["match_key"], "expectedGoals", "ALL", side): 2.5 if r[f"{side}_team_key"] == "a" else 0.5 for r in results for side in ("home", "away")}
        mapped = {key: [{**s, "xg": 0.1} for s in rows] for key, rows in shots.items()}
        plain, better, by_map = (goal_rates(results, *source)["a"] for source in (({},), ({}, xg), (mapped, xg)))
        self.assertGreater(better["scored"], plain["scored"])
        self.assertEqual(by_map, goal_rates(results, mapped)["a"])  # the shot map goes first
        self.assertEqual(goal_rates(results, {}, {k: v for k, v in xg.items() if k[3] == "home"})["a"], plain)
        # Championship and Eredivisie: goals against beyond xG did not pass, so no luck without shot maps.
        self.assertIsNone(build_team_habits(results=results, stats=xg, shots_by_match={}, incidents_by_match={})["a"]["luck"])

    def test_goals_are_set_beside_the_chances_of_the_last_ten_matches(self) -> None:
        results, _, shots, _ = league(rounds=8)
        shots = {key: [{**s, "xg": 0.1 if s["isHome"] else 0.2} for s in rows] for key, rows in shots.items()}
        luck = self.build(results=results, shots=shots)["a"]["luck"]
        played = [r for r in results if "a" in (r["home_team_key"], r["away_team_key"])][-10:]
        at_home = lambda r: r["home_team_key"] == "a"  # noqa: E731
        xg = lambda home: sum(s["xg"] for r in played for s in shots[r["match_key"]] if s["isHome"] is (at_home(r) is home))  # noqa: E731
        self.assertEqual((luck["matches"], luck["goals"], luck["against"]), (10, sum(map(at_home, played)), 10 - sum(map(at_home, played))))
        self.assertAlmostEqual(luck["xg"], xg(True), places=2)
        self.assertAlmostEqual(luck["xgAgainst"], xg(False), places=2)
        self.assertIsNone(self.build(results=results, shots={key: shots[key] for key in list(shots)[:-12]})["a"]["luck"])

    def test_shots_come_from_the_statistics_and_need_no_shot_map(self) -> None:
        with_maps, without = self.build()["a"], self.build(shots={})["a"]
        self.assertEqual(with_maps["traits"]["shots"], without["traits"]["shots"])
        self.assertIn("corners", without["traits"])
        self.assertNotIn("headerShare", without["traits"])
        self.assertEqual(without["shotMaps"], {"have": 0, "of": 10})

    def test_form_is_measured_against_what_the_same_opponents_give_away(self) -> None:
        form = self.build()["a"]["form"]["cornerKicks"]
        self.assertEqual(form["matches"], 5)
        self.assertAlmostEqual(form["average"], form["opponentNormal"], delta=1.2)

    def test_shooters_count_matches_without_a_shot_and_drop_the_absent(self) -> None:
        results, _, shots, _ = league()
        mine = [r for r in results if "a" in (r["home_team_key"], r["away_team_key"])]
        for r in mine[-3:]:
            shots[r["match_key"]] = [s for s in shots[r["match_key"]] if s["player"]["id"] != 1]
        gone = mine[-1]["match_key"]
        shots[gone] = [s for s in shots[gone] if s["player"]["id"] != 2]
        shooters = {s["playerId"]: s for s in self.build(shots=shots)["a"]["shooters"]}
        self.assertNotIn(1, shooters)
        self.assertEqual(shooters[2]["last"][-1], 0)
        self.assertEqual(shooters[2]["matchesWithShot"], shooters[2]["matches"] - 1)
        self.assertLess(shooters[2]["nextShot"], shooters[2]["matchesWithShot"] / shooters[2]["matches"])

    def test_shooters_say_when_they_came_on_or_went_off(self) -> None:
        results, _, _, events = league()
        *_, before, last = [r for r in results if "a" in (r["home_team_key"], r["away_team_key"])]
        for r, change in ((before, {"playerIn": {"id": 1}, "playerOut": {"id": 2}, "time": 61}), (last, {"playerIn": {"id": 9}, "playerOut": {"id": 1}, "time": 78})):
            home = r["home_team_key"] == "a"
            # The other team's change of a player with the same number must not count.
            events[r["match_key"]] = [*events[r["match_key"]], {"incidentType": "substitution", "isHome": home, **change},
                                      {"incidentType": "substitution", "isHome": not home, "playerIn": {"id": 0}, "playerOut": {"id": 2}, "time": 50}]
        shooters = {s["playerId"]: s for s in self.build(incidents=events)["a"]["shooters"]}
        self.assertEqual((shooters[1]["cameOn"][-3:], shooters[1]["wentOff"][-3:]), ([0, 61, 0], [0, 0, 78]))
        self.assertEqual((shooters[2]["wentOff"][-3:], shooters[0]["cameOn"][-3:]), ([0, 61, 0], [0, 0, 0]))
        self.assertEqual(shooters[1]["changesKnown"], 2)

    def test_takers_of_free_kicks_and_penalties_still_play(self) -> None:
        results, _, shots, _ = league()
        mine = [r for r in results if "a" in (r["home_team_key"], r["away_team_key"])]
        def add(match: int, player: int, situation: str, kind: str = "miss") -> None:
            r = mine[match]
            shots[r["match_key"]] = [*shots[r["match_key"]], {**shots[r["match_key"]][0], "isHome": r["home_team_key"] == "a", "situation": situation, "shotType": kind,
                                                             "player": {"id": player, "name": f"P{player}", "position": "M"}}]
        self.assertIsNone(self.build(shots=shots)["a"]["takers"])
        for match, player in ((-9, 2), (-8, 2), (-7, 2), (-6, 1)):
            add(match, player, "free-kick")
        add(-9, 77, "penalty", "goal")  # has left the team
        add(-8, 1, "penalty")
        add(-7, 2, "penalty", "goal")
        takers = self.build(shots=shots)["a"]["takers"]
        self.assertEqual((takers["freeKicks"]["playerId"], takers["freeKicks"]["taken"], takers["freeKicks"]["of"]), (2, 3, 4))
        self.assertEqual([(p["playerId"], p["taken"], p["scored"]) for p in takers["penalties"]], [(2, 1, 1), (1, 1, 0)])
        for r in mine[-3:]:
            shots[r["match_key"]] = []
        self.assertIsNone(self.build(shots=shots)["a"]["takers"])  # the maps are too old to say who plays

    def test_no_chance_is_given_when_the_last_matches_lack_shots(self) -> None:
        results, _, shots, _ = league()
        self.assertEqual(self.build()["a"]["shotMaps"], {"have": 10, "of": 10})
        mine = [r for r in results if "a" in (r["home_team_key"], r["away_team_key"])]
        for r in mine[-3:]:
            shots[r["match_key"]] = []
        team = self.build(shots=shots)["a"]
        self.assertEqual(team["shotMaps"], {"have": 7, "of": 10})
        self.assertTrue(team["shooters"])
        self.assertTrue(all(s["nextShot"] is None and s["nextOnTarget"] is None for s in team["shooters"]))

    def test_booked_players_are_counted_once_a_match_and_ranked(self) -> None:
        results, stats, shots, goals = league()
        mine = [r for r in results if "a" in (r["home_team_key"], r["away_team_key"])]
        def card(r: dict, player: int, **more) -> dict:
            return {"incidentType": "card", "incidentClass": "yellow", "isHome": r["home_team_key"] == "a",
                    "player": {"id": player, "shortName": f"P{player}", "position": "F"}, **more}
        for r in results:
            goals[r["match_key"]].append({"incidentType": "substitution", "isHome": True, "playerIn": {"id": 90}, "playerOut": {"id": 91}})
        for r in mine[:5]:
            goals[r["match_key"]] += [card(r, 1), card(r, 1, incidentClass="yellowRed")]
        for r in mine[:4]:
            goals[r["match_key"]] += [card(r, 2), card(r, 0, rescinded=True)]
        for r in mine[:2]:  # no more often than others, so not listed
            goals[r["match_key"]].append(card(r, 0))
        # Yellow cards in the statistics but no names: nobody knows who, so the match says nothing.
        stats[mine[5]["match_key"], "yellowCards", "ALL", "home"] = 3.0
        booked = build_team_habits(results=results, stats=stats, shots_by_match=shots, incidents_by_match=goals)["a"]["booked"]
        self.assertEqual([(b["playerId"], b["cards"], b["matches"]) for b in booked], [(1, 5, len(mine) - 1), (2, 4, len(mine) - 1)])
        self.assertEqual(booked[0]["last"][:6], [1, 1, 1, 1, 1, 0])
        for r in mine[-3:]:
            shots[r["match_key"]] = [s for s in shots[r["match_key"]] if s["player"]["id"] != 1]
        booked = build_team_habits(results=results, stats=stats, shots_by_match=shots, incidents_by_match=goals)["a"]["booked"]
        self.assertEqual([b["playerId"] for b in booked], [2])

    def test_a_relegated_team_is_measured_but_not_ranked(self) -> None:
        results, _, shots, _ = league()
        old = [{**r, "source_date": "2026-01-10"} if "d" in (r["home_team_key"], r["away_team_key"]) else r for r in results]
        teams = self.build(results=old)
        self.assertNotIn("rank", teams["d"]["traits"]["shots"])
        self.assertEqual(teams["a"]["traits"]["shots"]["teams"], 3)

    def test_too_few_matches_give_no_habit(self) -> None:
        results, stats, shots, goals = league()
        teams = build_team_habits(results=results[:4], stats=stats, shots_by_match=shots, incidents_by_match=goals)
        self.assertTrue(all(not team["traits"] and not team["shooters"] and not team["form"] for team in teams.values()))
        self.assertEqual(build_team_habits(results=results, stats={}, shots_by_match={}, incidents_by_match={}), {})

    def test_profiles_carry_habits_and_never_read_the_day_itself(self) -> None:
        results, stats, shots, goals = league()
        cut = results[-1]["source_date"]
        docs = build_teamprofile_docs(
            match_stats_canonical=[{"match_key": k[0], "stat_key": k[1], "period": k[2], "scope": k[3], "actual_value": v} for k, v in stats.items()],
            match_results_canonical=results, support_docs={"teams": [], "leagues": []}, profile_date=cut,
            raw_incidents=[{"match_key": k, "payload": v} for k, v in goals.items()], raw_shotmaps=[{"match_key": k, "payload": v} for k, v in shots.items()])
        before = build_team_habits(results=results[:-1], stats=stats, shots_by_match=shots, incidents_by_match=goals)
        for doc in docs:
            self.assertEqual(doc["specials"]["habits"], before[doc["team_key"]])


class Rows(list):
    def __init__(self, rows, log):
        super().__init__(rows)
        self.log = log

    def _match(self, row, query):
        for key, wanted in query.items():
            if key == "$or":
                if not any(self._match(row, option) for option in wanted):
                    return False
            elif isinstance(wanted, dict):
                value = row.get(key)
                if ("$gte" in wanted and not value >= wanted["$gte"]) or ("$lte" in wanted and not value <= wanted["$lte"]):
                    return False
            elif row.get(key) != wanted:
                return False
        return True

    def find(self, query=None, projection=None):
        self.log.append(query)
        return Cursor([dict(r) for r in self if self._match(r, query or {})])


class Cursor(list):
    def sort(self, keys, direction=None):
        for key, way in reversed(keys if isinstance(keys, list) else [(keys, direction)]):
            super().sort(key=lambda row: row.get(key), reverse=way < 0)
        return self

    def limit(self, n):
        return Cursor(self[:n]) if n else self


class ReadTest(unittest.TestCase):
    def database(self, days):
        self.log = []
        block = self.habits = HabitTest().build()["a"]
        rows = [{"team_key": t, "league_key": "l", "match_type": side, "profile_date": day, "generated_at": START, "meta": {"lagnamn": t}, "specials": {"habits": block}}
                for t, day in days for side in ("home", "away")]
        return {"teamprofiles": Rows(rows, self.log), "support_leagues": Rows([{"league_key": "l", "league_name": "Ligan"}], []),
                "support_teams": Rows([{"team_key": "a", "team_name": "Lag A"}], [])}

    def test_statistics_page_reads_the_newest_day_once_per_team(self) -> None:
        payload = read_habits(self.database([("a", "2026-10-01"), ("a", "2026-10-02"), ("b", "2026-10-02"), ("a", "current")]))
        self.assertEqual([(t["teamKey"], t["teamName"], t["profileDate"]) for t in payload["teams"]], [("a", "Lag A", "2026-10-02"), ("b", "b", "2026-10-02")])
        self.assertEqual([(x["leagueKey"], x["leagueName"]) for x in payload["leagues"]], [("l", "Ligan")])
        # The numbers of the league sit with every team in the database but are sent once.
        self.assertEqual(payload["leagues"][0]["numbers"]["matches"], self.habits["league"]["matches"])
        self.assertNotIn("league", payload["teams"][0]["habits"])
        self.assertIn("league", self.habits)

    def test_latest_profile_is_found_in_the_last_weeks_and_otherwise_in_all(self) -> None:
        database = self.database([("a", "2026-06-01"), ("b", "2026-10-02")])
        query = lambda *teams: {"$or": [{"team_key": t, "match_type": "home"} for t in teams]}
        self.assertEqual([r["profile_date"] for r in service._latest_profiles(database, query("b"), cutoff="2026-10-03")], ["2026-10-02"])
        self.assertEqual(len(self.log), 2)
        found = service._latest_profiles(database, query("a", "b"), cutoff="2026-10-03")
        self.assertEqual({r["team_key"]: r["profile_date"] for r in found}, {"a": "2026-06-01", "b": "2026-10-02"})


if __name__ == "__main__":
    unittest.main()
