from __future__ import annotations

import unittest
from datetime import UTC, datetime

from ullebets_v2.enrichment.events import agrees, fill_events, sparing
from ullebets_v2.enrichment.live import EnrichmentSourceConfig, HttpJsonResponse

NOW = datetime(2026, 12, 25, 12, tzinfo=UTC)
SOURCE = EnrichmentSourceConfig.from_env({"RAPIDAPI_KEY": "one", "RAPIDAPI_KEY_2": "two"})
MATCH = {"match_key": "sofascore:7", "source_date": "2026-11-08", "start_time": datetime(2026, 11, 8, 15, tzinfo=UTC),
         "home_score": 1, "away_score": 0, "status": "finished"}
GOAL = [{"incidentType": "goal", "isHome": True, "time": 10}, {"incidentType": "card", "isHome": False, "time": 30}]
SHOTS = [{"isHome": side} for side in (True, False) for _ in range(9)]


class Rows:
    def __init__(self, rows):
        self.rows, self.writes = rows, []

    def find(self, query=None, projection=None):
        return [dict(row) for row in self.rows]

    def distinct(self, field):
        return [row[field] for row in self.rows]

    def bulk_write(self, batch, ordered):
        self.writes += batch
        return type("Result", (), {"upserted_count": len(batch)})()


def database(**extra):
    stats = [{"match_key": "sofascore:7", "scope": side, "actual_value": 9} for side in ("home", "away")]
    return {"match_results_canonical": Rows([MATCH]), "match_stats_canonical": Rows(stats), "raw_incidents": Rows([]), "raw_shotmaps": Rows([]), **extra}


def answer(data, status=200, left="400"):
    return HttpJsonResponse(status=status, headers={"X-RateLimit-Requests-Remaining": left} if left else {}, data=data)


def source(url, headers, timeout):
    return answer({"incidents": GOAL} if "incidents" in url else {"shotmap": SHOTS})


class FillEventsTest(unittest.TestCase):
    def run_it(self, transport, write=False, db=None):
        db = db or database()
        return db, fill_events(db, source=SOURCE, transport=sparing(transport, 150), now=NOW, limit=9, write=write)

    def test_nothing_is_written_without_the_flag(self) -> None:
        db, summary = self.run_it(source)
        self.assertEqual((summary["incidents"]["usable"], summary["shotmap"]["usable"]), (1, 1))
        self.assertEqual((db["raw_incidents"].writes, db["raw_shotmaps"].writes), ([], []))

    def test_only_what_is_missing_is_fetched_and_rows_are_only_added(self) -> None:
        db, summary = self.run_it(source, True, database(raw_incidents=Rows([{"match_key": "sofascore:7"}])))
        self.assertEqual((summary["asked"], db["raw_incidents"].writes), (1, []))
        write, = db["raw_shotmaps"].writes
        self.assertEqual(list(write._doc), ["$setOnInsert"])
        saved = write._doc["$setOnInsert"]
        self.assertEqual((saved["match_key"], saved["source_date"], saved["fetched_at"], len(saved["payload"])), ("sofascore:7", "2026-11-08", NOW, 18))

    def test_an_answer_that_contradicts_the_result_is_not_used(self) -> None:
        self.assertTrue(agrees("incidents", GOAL, MATCH, {}))
        self.assertFalse(agrees("incidents", GOAL, {**MATCH, "away_score": 2}, {}))
        self.assertFalse(agrees("shotmap", SHOTS, MATCH, {"home": 9.0, "away": 14.0}))
        self.assertFalse(agrees("shotmap", SHOTS, MATCH, {}))
        self.assertFalse(agrees("incidents", {"error": "x"}, MATCH, {}))

    def test_an_empty_answer_is_asked_for_once(self) -> None:
        calls = []

        def empty(url, headers, timeout):
            calls.append(url)
            return answer({})

        _, summary = self.run_it(empty)
        self.assertEqual(len(calls), len(set(calls)))
        self.assertEqual((summary["incidents"]["absent"], summary["stopped"]), (["sofascore:7"], False))

    def test_a_key_near_its_limit_is_left_alone(self) -> None:
        for left in ("150", None):
            used = []

            def low(url, headers, timeout, left=left, used=used):
                used.append(headers["x-rapidapi-key"])
                return answer({"shotmap": SHOTS}, left=left)

            fetch = sparing(low, 150)
            for number in range(3):
                fetch(f"https://x/{number}", {"x-rapidapi-host": "x", "x-rapidapi-key": "one"}, 5)
            self.assertEqual(used, ["one"])
        self.assertEqual(sparing(source, 150)("https://public", {}, 5).status, 429)

    def test_it_stops_when_the_source_is_down(self) -> None:
        many = Rows([{**MATCH, "match_key": f"sofascore:{n}"} for n in range(9)])
        _, summary = self.run_it(lambda *a: answer(None, 500), db=database(match_results_canonical=many))
        self.assertTrue(summary["stopped"])
        self.assertEqual(summary["asked"], 3)


if __name__ == "__main__":
    unittest.main()
