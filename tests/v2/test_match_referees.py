from tests.v2.test_lineups import Collection
from tests.v2.test_player_stats import NOW, match
from ullebets_v2.match_referees import capture_match_referees


class Source:
    """Answers with the referee of the match asked for, unless told otherwise."""

    def __init__(self, state="named", **changes):
        self.state, self.changes, self.asked = state, changes, []

    def fetch_details(self, match_id):
        self.asked.append(match_id)
        referee = {"id": 7, "name": "D. Omare", "country": {"name": "England"}, "games": 300, "yellowCards": 900}
        payload = {"event": {"id": int(match_id), "referee": referee, **self.changes}} if self.state == "named" else None
        return self.state, payload, "sport-api-real-time"


def database(*matches):
    return {"match_results_canonical": Collection(matches), "match_referees": Collection(), "raw_match_details": Collection()}


def run(db, source, **options):
    return capture_match_referees(db, source=source, now=NOW, **{"limit": 10, "write": True, **options})


def test_writes_nothing_unless_asked():
    db = database(match(1, 30))
    assert run(db, Source(), write=False)["named"] == 1
    assert db["match_referees"].rows == []


def test_stores_who_it_was_once_but_never_the_career_counts():
    db, source = database(match(1, 50), match(2, 30), match(3, 3)), Source()
    assert run(db, source)["stored"] == 2
    assert source.asked == ["2", "1"]
    assert run(db, source)["asked"] == 0
    row = db["match_referees"].rows[0]
    assert (row["match_key"], row["referee_id"], row["name"], row["country"]) == ("sofascore:2", 7, "D. Omare", "England")
    assert not {"games", "yellowCards", "referee", "payload"} & set(row)
    assert db["raw_match_details"].rows == []  # that one means "as it stood before kickoff"


def test_leaves_out_another_match_and_a_referee_without_an_id():
    for changes in ({"id": 99}, {"referee": {"name": "D. Omare"}}, {"referee": None}):
        db = database(match(1, 30))
        assert run(db, Source(**changes))["unnamed"] == ["sofascore:1"]
        assert db["match_referees"].rows == []


def test_a_match_without_a_name_is_no_error_but_a_dead_source_stops_the_run():
    db = database(*(match(n, 30 + n) for n in range(6)))
    assert run(db, Source("missing"))["asked"] == 6
    source = Source("error")
    assert run(db, source)["stopped"] is True
    assert len(source.asked) == 3


def test_the_nightly_job_only_looks_at_the_last_days():
    db = database(match(1, 30), match(2, 24 * 20))
    assert run(db, Source(), days=14, write=False)["asked"] == 1


def test_does_not_ask_for_a_referee_saved_before_kickoff():
    db, source = database(match(1, 30), match(2, 40)), Source()
    db["raw_match_details"].rows = [{"match_key": "sofascore:1", "referee": {"id": 3, "name": "F. Ore", "games": 90}}]
    result = run(db, source)
    assert (result["known"], result["asked"], result["stored"]) == (1, 1, 2)
    assert source.asked == ["2"]
    assert db["match_referees"].rows[0]["referee_id"] == 3 and "games" not in db["match_referees"].rows[0]
