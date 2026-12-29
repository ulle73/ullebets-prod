"""The copy of the database: complete, noticed when damaged, and never writing over anything."""
from datetime import UTC, datetime

import pytest

from ullebets_v2.storage import backup

NOW = datetime(2026, 12, 29, 21, tzinfo=UTC)


class Cursor(list):
    def sort(self, field, _):
        return Cursor(sorted(self, key=lambda d: d[field]))

    def batch_size(self, _):
        return self


class Collection:
    def __init__(self, rows=()):
        self.rows = {r["_id"]: r for r in rows}

    def find(self, query, projection=None):
        wanted = query.get("_id", {}).get("$in")
        return Cursor(r for k, r in self.rows.items() if wanted is None or k in wanted)

    def bulk_write(self, operations, ordered):
        for op in operations:
            self.rows.setdefault(op._filter["_id"], op._doc["$setOnInsert"])


ROWS = [dict(_id=f"{i:04}", odds=1.5 + i / 100, at=datetime(2026, 12, 29, tzinfo=UTC), raw=b"\x00\x01", none=None) for i in range(1100)][::-1]


def copy(folder):
    files = {"tips": backup.save(Collection(ROWS), folder / "tips.bson.gz")}
    backup.finish(folder, files, NOW)
    return files


def test_a_new_collection_is_included_and_rebuilt_ones_are_not():
    assert backup.chosen(["tips", "formula_results", "system.views", "a_new_one", "raw_odds_kambi"]) == ["a_new_one", "raw_odds_kambi", "tips"]


def test_the_copy_is_exact_and_checks_itself(tmp_path):
    files = copy(tmp_path)
    assert files["tips"]["count"] == 1100 and backup.check(tmp_path) == []
    first = next(backup.documents(tmp_path, "tips"))
    assert (first["_id"], first["odds"], first["raw"], first["none"]) == ("0000", 1.5, b"\x00\x01", None)
    path = tmp_path / "tips.bson.gz"
    path.write_bytes(path.read_bytes()[:-20])
    assert backup.check(tmp_path) == ["tips"]
    path.unlink()
    assert backup.check(tmp_path) == ["tips"]


def test_the_way_back_adds_and_never_changes(tmp_path):
    copy(tmp_path)
    kept = dict(_id="0000", odds=99., at=None)
    database = Collection([kept])
    assert backup.restore(database, backup.documents(tmp_path, "tips"), write=False) == dict(read=1100, missing=1099) and len(database.rows) == 1
    assert backup.restore(database, backup.documents(tmp_path, "tips"), write=True)["missing"] == 1099
    assert len(database.rows) == 1100 and database.rows["0000"] == kept and database.rows["0007"]["odds"] == 1.57
    assert backup.restore(database, backup.documents(tmp_path, "tips"), write=True)["missing"] == 0


def test_the_weekly_run_keeps_the_latest_copies(tmp_path):
    def made(day, rows=ROWS):
        folder = tmp_path / f"2027-01-{day:02}"
        folder.mkdir()
        backup.finish(folder, {"tips": backup.save(Collection(rows), folder / "tips.bson.gz")}, NOW)
        return folder
    for day in (1, 8, 15):
        assert backup.remove_old(tmp_path, made(day)) == []
    (tmp_path / "2026-12-01").mkdir()  # an interrupted one is not a copy, and other folders are not touched
    (tmp_path / "eget").mkdir()
    made(22)
    assert backup.remove_old(tmp_path, made(29)) == ["2027-01-01"]
    assert backup.remove_old(tmp_path, made(30, ROWS[:500])) == []  # half the database is gone: every copy stays
    assert [p.name for p in backup.copies(tmp_path)] == [f"2027-01-{d:02}" for d in (8, 15, 22, 29, 30)]
    assert (tmp_path / "2026-12-01").exists() and (tmp_path / "eget").exists()


def test_a_weekly_run_that_fails_says_so_without_the_address(tmp_path, monkeypatch):
    from scripts.forward_v2 import backup_database as job
    saved = []
    monkeypatch.setattr(job, "ensure_v2_database", lambda config: None)
    monkeypatch.setattr(job, "get_database", lambda config: {"job_runs": type("Runs", (), {"insert_one": lambda self, row: saved.append(row)})()})
    def broken(*_):
        raise RuntimeError("mongodb://secret")
    monkeypatch.setattr(job, "save", broken)
    assert job.main(["weekly", str(tmp_path)]) == 1 and not saved
    monkeypatch.setattr(job, "save", lambda *_: dict(folder=str(tmp_path / "2027-01-01"), collections=1, documents=5, megabytes=.1, wrong=[]))
    monkeypatch.setattr(job.backup, "remove_old", lambda *_: [])
    assert job.main(["weekly", str(tmp_path)]) == 0 and saved[0]["job_name"] == "backup_database" and saved[0]["status"] == "succeeded"
    log = (tmp_path / "log.txt").read_text(encoding="utf-8")
    assert log.count("\n") == 2 and "RuntimeError" in log and "secret" not in log


def test_a_run_that_stops_halfway_leaves_the_copy_from_earlier_the_same_day(tmp_path, monkeypatch):
    from scripts.forward_v2 import backup_database as job

    class Database(dict):
        def list_collection_names(self):
            return list(self)
    folder = tmp_path / datetime.now(UTC).date().isoformat()
    assert job.save(Database(tips=Collection(ROWS)), tmp_path)["wrong"] == [] and backup.check(folder) == []

    class Stops:
        def find(self, _):
            raise ConnectionError
    with pytest.raises(ConnectionError):
        job.save(Database(tips=Collection(ROWS[:3]), z=Stops()), tmp_path)
    assert backup.read_list(folder)["tips"]["count"] == len(ROWS) and backup.check(folder) == [] and backup.copies(tmp_path) == [folder]
    # One that is damaged when it is read back does not take the place either, and one of a few collections never replaces a whole one.
    with monkeypatch.context() as m:
        m.setattr(job.backup, "check", lambda _: ["tips"])
        assert job.save(Database(tips=Collection(ROWS[:3])), tmp_path)["wrong"] == ["tips"]
    job.save(Database(tips=Collection(ROWS[:3])), tmp_path, ["tips"])
    assert backup.read_list(folder)["tips"]["count"] == len(ROWS) and backup.copies(tmp_path) == [folder]
    job.save(Database(tips=Collection(ROWS[:7])), tmp_path)
    assert backup.read_list(folder)["tips"]["count"] == 7 and not list(tmp_path.glob("*.part"))
