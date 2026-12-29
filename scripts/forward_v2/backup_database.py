"""Copy the database to this computer, check a copy, or add what a copy has and the database lacks.

    python scripts/forward_v2/backup_database.py save  C:/dev/ullebets-prod/data/v2/backup
    python scripts/forward_v2/backup_database.py check C:/dev/ullebets-prod/data/v2/backup/2026-12-29
    python scripts/forward_v2/backup_database.py restore C:/dev/ullebets-prod/data/v2/backup/2026-12-29 --only bet365_tips [--write]
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage import backup  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

AT_ONCE = 3  # so that the jobs that read odds are not slowed down


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=("save", "check", "restore"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--only", nargs="*", default=None)
    parser.add_argument("--write", action="store_true", help="restore: add the missing documents. Without it they are only counted")
    args = parser.parse_args(argv)
    if args.what == "check":
        wrong = backup.check(args.folder)
        print(json.dumps(dict(collections=len(backup.read_list(args.folder)), wrong=wrong)))
        return 1 if wrong else 0
    database = get_database(V2Config.from_env(ROOT))
    if args.what == "restore":
        if wrong := backup.check(args.folder):
            print(json.dumps(dict(error="the copy is damaged", wrong=wrong)))
            return 1
        for name in args.only or sorted(backup.read_list(args.folder)):
            print(json.dumps({name: backup.restore(database[name], backup.documents(args.folder, name), args.write)}), flush=True)
        return 0
    now = datetime.now(UTC)
    folder = args.folder / now.date().isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / backup.LIST).unlink(missing_ok=True)  # one from earlier today is replaced
    names = args.only or backup.chosen(database.list_collection_names())
    with ThreadPoolExecutor(AT_ONCE) as pool:
        files = dict(zip(names, pool.map(lambda n: backup.save(database[n], folder / f"{n}.bson.gz"), names)))
    backup.finish(folder, files, now)
    wrong = backup.check(folder)
    print(json.dumps(dict(folder=str(folder), collections=len(files), documents=sum(f["count"] for f in files.values()), megabytes=round(sum(f["bytes"] for f in files.values()) / 1e6, 1), wrong=wrong)))
    return 1 if wrong else 0


if __name__ == "__main__":
    raise SystemExit(main())
