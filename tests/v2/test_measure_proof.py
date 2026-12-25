from __future__ import annotations

from datetime import UTC, datetime
import importlib
import sys

NOW = datetime(2026, 12, 27, 3, tzinfo=UTC)
BEGIN = datetime(2026, 12, 26, tzinfo=UTC)


def test_the_stored_numbers_are_those_of_the_research_script(monkeypatch):
    monkeypatch.setattr(sys, "path", [*sys.path])
    job = importlib.import_module("scripts.forward_v2.measure_proof")
    before = job.proof(dict(matches=0, begin=BEGIN.timestamp()), NOW)
    assert before["_id"] == "average_218:2026-12-27" and before["begin"] == BEGIN and before["limit"] == 20
    assert before["results"] == dict(matches=0, amount=1., highest=1.)
    assert before["move"] == dict(matches=0, amount=1., highest=1., towards=None, alarm=0., alarm_limit=6.)
    after = job.proof({"matches": 5, "begin": BEGIN.timestamp(), "priset": dict(amount=1.2, highest=1.3), "priset med vår nivå": dict(amount=9., highest=9.),
                       "rörelse": dict(matches=4, amount=2., highest=2.5, towards=.75, alarm=1.)}, NOW)
    assert after["results"] == dict(matches=5, amount=1.2, highest=1.3)
    assert after["move"] == dict(matches=4, amount=2., highest=2.5, towards=.75, alarm=1., alarm_limit=6.)
    # The test starts where the research froze it, and matches played before are never counted.
    assert datetime.fromtimestamp(job.forward_proof.BEGIN, UTC) == BEGIN
