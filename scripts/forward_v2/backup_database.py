"""Copy the database to this computer, check a copy, or add what a copy has and the database lacks.

    python scripts/forward_v2/backup_database.py save  C:/dev/ullebets-prod/data/v2/backup
    python scripts/forward_v2/backup_database.py check C:/dev/ullebets-prod/data/v2/backup/2026-12-29
    python scripts/forward_v2/backup_database.py restore C:/dev/ullebets-prod/data/v2/backup/2026-12-29 --only bet365_tips [--write]
    python scripts/forward_v2/backup_database.py weekly C:/dev/ullebets-prod/data/v2/backup --settings C:/dev/ullebets-prod/.env.local

weekly is save by Windows' task scheduler: it also removes the oldest copies, writes a line in log.txt beside them, and tells the database that it
succeeded. The data alarm warns when that has not happened for ten days.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from ullebets_v2.config import V2Config, load_dotenv_map  # noqa: E402
from ullebets_v2.jobs.job_runs import build_job_run_finished_update, build_job_run_started_doc  # noqa: E402
from ullebets_v2.safety import ensure_v2_database  # noqa: E402
from ullebets_v2.storage import backup  # noqa: E402
from ullebets_v2.storage.collections import JOB_RUNS  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

AT_ONCE = 3  # so that the jobs that read odds are not slowed down


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=("save", "weekly", "check", "restore"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--only", nargs="*", default=None)
    parser.add_argument("--write", action="store_true", help="restore: add the missing documents. Without it they are only counted")
    parser.add_argument("--settings", type=Path, help="a file with the address of the database, when it is not in this folder")
    args = parser.parse_args(argv)
    if args.settings:
        os.environ.update({k: v for k, v in load_dotenv_map(args.settings).items() if k in ("MONGODB_URI", "MONGODB_DB")})
    if args.what == "weekly":
        return weekly(args.folder)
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
    said = save(database, args.folder, args.only)
    print(json.dumps(said))
    return 1 if said["wrong"] else 0


def save(database, root: Path, only: list[str] | None = None) -> dict:
    now = datetime.now(UTC)
    # Made beside the others. It takes its name, and the place of one from earlier today, when it has been checked. So a run that stops halfway spoils nothing
    folder = root / (now.date().isoformat() + ("-only" if only else ""))
    made = root / f"{folder.name}.part"
    backup.clear(made)
    made.mkdir(parents=True)
    names = only or backup.chosen(database.list_collection_names())
    with ThreadPoolExecutor(AT_ONCE) as pool:
        files = dict(zip(names, pool.map(lambda n: backup.save(database[n], made / f"{n}.bson.gz"), names)))
    backup.finish(made, files, now)
    wrong = backup.check(made)
    if not wrong:
        backup.clear(folder)
        made.rename(folder)
    return dict(folder=str(folder), collections=len(files), documents=sum(f["count"] for f in files.values()), megabytes=round(sum(f["bytes"] for f in files.values()) / 1e6, 1), wrong=wrong)


def weekly(root: Path) -> int:
    """Everything that goes wrong ends up in the log, since nobody sees the window."""
    now, said = datetime.now(UTC), {}
    try:
        config = V2Config.from_env(ROOT)
        ensure_v2_database(config)
        database = get_database(config)
        said = save(database, root)
        if not said["wrong"]:
            said["removed"] = backup.remove_old(root, Path(said["folder"]))
            run = build_job_run_started_doc(job_name="backup_database", source_workflow="local", target_window={}, now=now)
            run.update(build_job_run_finished_update(status="succeeded", metrics={k: said[k] for k in ("collections", "documents", "megabytes", "removed")})["$set"])
            database[JOB_RUNS].insert_one(run)
        failed = bool(said["wrong"])
    except Exception as error:  # the type only: a message can hold the address of the database
        failed, said = True, {**said, "error": type(error).__name__}
    root.mkdir(parents=True, exist_ok=True)
    with open(root / "log.txt", "a", encoding="utf-8") as file:
        file.write(json.dumps(dict(at=now.isoformat(), ok=not failed, **said), ensure_ascii=False) + "\n")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
