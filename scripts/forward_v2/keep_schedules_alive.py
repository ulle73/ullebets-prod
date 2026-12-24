"""Prevent GitHub from disabling cron jobs after 60 days without repository activity.

Adds one commit with an unchanged tree to main, only when main has been quiet
for QUIET_DAYS. No file changes and never a forced update.
"""
from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta
import json
import subprocess

REPO = "ulle73/ullebets-prod"
# GitHub stops at 60. Weekly checks leave two more attempts after the first.
QUIET_DAYS = 40
MESSAGE = "Keep scheduled data collection active (no file changes)"


def keep_alive(gh, *, now, apply):
    head = gh("api", f"repos/{REPO}/git/ref/heads/main")["object"]["sha"]
    commit = gh("api", f"repos/{REPO}/git/commits/{head}")
    quiet = now - datetime.fromisoformat(commit["committer"]["date"])
    report = {"head": head, "quiet_days": quiet.days, "action": "none"}
    if quiet < timedelta(days=QUIET_DAYS):
        return report
    report["action"] = "commit"
    if apply:
        created = gh("api", f"repos/{REPO}/git/commits", "-f", f"message={MESSAGE}",
                     "-f", f"tree={commit['tree']['sha']}", "-f", f"parents[]={head}")
        # A concurrent push makes this fail instead of overwriting newer work.
        gh("api", "--method", "PATCH", f"repos/{REPO}/git/refs/heads/main",
           "-f", f"sha={created['sha']}", "-F", "force=false")
        report["created"] = created["sha"]
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    def gh(*command):
        return json.loads(subprocess.run(["gh", *command], capture_output=True, check=True,
                                         timeout=30, encoding="utf-8").stdout)

    print(json.dumps(keep_alive(gh, now=datetime.now(UTC), apply=args.apply)))


if __name__ == "__main__":
    main()
