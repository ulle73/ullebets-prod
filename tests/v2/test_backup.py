"""The copy of the database: complete, noticed when damaged, and never writing over anything."""
from datetime import UTC, datetime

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
