from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from tests.v2.test_lineups import Collection
from ullebets_v2.enrichment.live import HttpJsonResponse
from ullebets_v2.player_stats import capture_player_stats, keep_quota, player_document

NOW = datetime(2026, 12, 26, 12, tzinfo=UTC)


def match(number: int, hours: int) -> dict:
    return {"match_key": f"sofascore:{number}", "league_key": "pl", "home_team_key": "a", "away_team_key": "b",
            "start_time": NOW - timedelta(hours=hours), "home_score": 1, "away_score": 0}


def payload(minutes: int = 90) -> dict:
    team = {"players": [{"player": {"id": n, "name": f"S{n}", "fieldTranslations": {}}, "position": "M", "substitute": n > 11,
                         "statistics": {"minutesPlayed": minutes, "fouls": 1} if n < 12 else {}} for n in range(1, 21)]}
    return {"home": team, "away": team}


def database(*matches: dict, fouls: float = 11) -> dict:
    return {"match_results_canonical": Collection(matches), "raw_player_stats": Collection(), "match_stats_canonical": Collection(
        [{"match_key": m["match_key"], "stat_key": "fouls", "period": "ALL", "scope": side, "actual_value": fouls}
         for m in matches for side in ("home", "away")])}


class Source:
    def __init__(self, *answers):
        self.answers, self.asked = list(answers), []

    def fetch(self, match_id):
        self.asked.append(match_id)
        return self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]


GOOD = ("confirmed", payload(), "sport-api-real-time")


def run(db, source, **options):
    return capture_player_stats(db, source=source, now=NOW, **{"limit": 10, "write": True, **options})


def test_writes_nothing_unless_asked():
    db = database(match(1, 30))
    assert run(db, Source(GOOD), write=False)["usable"] == 1
    assert db["raw_player_stats"].rows == []


def test_newest_first_once_and_not_right_after_the_match():
    db, source = database(match(1, 50), match(2, 30), match(3, 3)), Source(GOOD)
    assert run(db, source)["stored"] == 2
    assert source.asked == ["2", "1"]
    assert run(db, source)["asked"] == 0
    home = db["raw_player_stats"].rows[0]["home"]
    assert len(home) == 11 and home[0]["statistics"] == {"minutesPlayed": 90, "fouls": 1}


def test_rejects_a_match_that_does_not_add_up():
    db = database(match(1, 30), fouls=12)
    assert run(db, Source(GOOD))["rejected"] == ["sofascore:1"]
    assert db["raw_player_stats"].rows == []
    assert player_document(match(1, 30), payload(minutes=0), {}, "x", NOW) is None


def test_stops_when_the_source_keeps_failing():
    db, source = database(*(match(n, 30 + n) for n in range(6))), Source(("error", None, None))
    assert run(db, source)["stopped"] is True
    assert len(source.asked) == 3


def test_leaves_the_reserve_on_every_key():
    left, calls = iter(["151", "150"]), []

    def transport(url, headers, timeout):
        calls.append(headers["x-rapidapi-key"])
        return SimpleNamespace(status=200, headers={"X-RateLimit-Requests-Remaining": next(left)} if headers["x-rapidapi-key"] == "a" else {}, data={})

    fetch = keep_quota(transport, 150, lambda: HttpJsonResponse(status=429, headers={}, data=None))
    ask = lambda key: fetch("u", {"x-rapidapi-host": "h", "x-rapidapi-key": key}, 1).status
    assert [ask("a"), ask("a"), ask("a")] == [200, 200, 429]
    assert [ask("b"), ask("b")] == [200, 429]
    assert calls == ["a", "a", "b"]


def test_the_nightly_job_only_looks_at_the_last_days():
    matches = [match(1, 30), match(2, 24 * 20)]
    assert run(database(*matches), Source(GOOD), days=14, write=False)["asked"] == 1
    assert run(database(*matches), Source(GOOD), write=False)["asked"] == 2
