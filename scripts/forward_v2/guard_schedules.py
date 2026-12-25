"""Check V2 cadence via gh on Windows or a trusted GitHub runner."""
from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import subprocess

REPO = "ulle73/ullebets-prod"
# Only backstop a delayed cron. Never override an explicit administrative stop.
CADENCE = {
    "import-fixtures-rolling.yml": 300,
    "v2-odds-scheduler.yml": 70,
    "run-unibet-closing.yml": 20,
    "ev-shadow-settlement.yml": 80,
    "import-fixtures-dplus7.yml": None,
    "update-teamstats-and-teamprofiles.yml": None,
    "update-opta.yml": None,
    "train-ml-models.yml": None,
    "train-count-model.yml": None,
    "train-average-model.yml": None,
    "v2-healthcheck.yml": None,
    # Only the independent local task can recover a disabled hosted guard.
    "v2-schedule-guard.yml": None,
}


# Give daily cron two hours of slack. Avoid duplicate provider requests
# and stay clear of the Stockholm date rollover on both CET and CEST.
DAILY = {
    "update-teamstats-and-teamprofiles.yml": (7 * 60 + 10, "profiles_only=true"),
    "train-count-model.yml": (4 * 60 + 30, "dry_run=false"),
    "train-average-model.yml": (5 * 60, "dry_run=false"),
    "v2-healthcheck.yml": (6 * 60 + 30, "check_connectivity=false"),
}


def cadence(name, minutes, now):
    """Unibet opens the shot lines Monday and Thursday 07 to 11 UTC. Half of them move within hours, so the odds are read more often then."""
    if name == "v2-odds-scheduler.yml" and now.weekday() in (0, 3) and 7 <= now.hour < 11:
        return 35
    return minutes


def overdue(runs, *, now, minutes):
    for run in runs:
        if run["head_branch"] != "main" or run["event"] not in ("schedule", "workflow_dispatch"):
            continue
        if run["status"] != "completed":
            return False
        created = datetime.fromisoformat(run["created_at"])
        if minutes is None:
            if created.astimezone(UTC).date() == now.date():
                return False
        elif now - created < timedelta(minutes=minutes):
            return False
    return True


def check(gh, *, now, apply, hosted=False):
    now = now.astimezone(UTC)
    states = {Path(w["path"]).name: w["state"] for w in
              gh("api", f"repos/{REPO}/actions/workflows?per_page=100")["workflows"]}
    report = {}
    for name, minutes in CADENCE.items():
        daily = DAILY.get(name)
        if hosted and minutes is None and not daily:
            continue
        state = states.get(name, "missing")
        actions = report[name] = [state]
        try:
            if state == "disabled_inactivity" and not hosted:
                actions.append("enable")
                if apply:
                    gh("workflow", "enable", name, "--repo", REPO)
            elif state != "active":
                continue
            if minutes is None and not (daily and daily[0] <= now.hour * 60 + now.minute < 21 * 60):
                continue
            runs = gh("api", f"repos/{REPO}/actions/workflows/{name}/runs?branch=main&per_page=10")
            if overdue(runs["workflow_runs"], now=now, minutes=cadence(name, minutes, now)):
                actions.append("dispatch")
                if apply:
                    gh("workflow", "run", name, "--repo", REPO, "--ref", "main", "-f",
                       daily[1] if daily else "dry_run=false")
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            actions.append(f"error:{type(exc).__name__}")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gh", default="gh")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--hosted", action="store_true", help="Only dispatch overdue active core jobs")
    parser.add_argument("--log", type=Path)
    args = parser.parse_args()

    def gh(*command):
        output = subprocess.run([args.gh, *command], capture_output=True, check=True,
                                timeout=30, encoding="utf-8").stdout
        return json.loads(output) if command[0] == "api" else None

    now = datetime.now(UTC)
    try:
        report = check(gh, now=now, apply=args.apply, hosted=args.hosted)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        report = {"github": [f"error:{type(exc).__name__}"]}
    line = json.dumps({"checked": now.isoformat(), "apply": args.apply, "workflows": report})
    if args.log:
        if args.log.exists() and args.log.stat().st_size >= 2_000_000:
            args.log.replace(args.log.with_suffix(".previous.log"))
        with args.log.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    else:
        print(line)
    return int(any(s.startswith("error:") or s == "missing" for row in report.values() for s in row))


if __name__ == "__main__":
    raise SystemExit(main())
