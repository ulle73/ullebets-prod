from datetime import UTC, datetime, timedelta

from scripts.forward_v2.guard_schedules import check, overdue


def test_skip_active_recent_and_explicitly_disabled():
    now = datetime.now(UTC)
    row = {"created_at": (now - timedelta(hours=5)).isoformat(), "head_branch": "main",
           "event": "schedule", "status": "in_progress"}
    assert not overdue([row], now=now, minutes=20)
    assert not overdue([{**row, "created_at": now.isoformat(), "status": "completed"}], now=now, minutes=20)
    assert overdue([{**row, "status": "completed"}], now=now, minutes=20)
    changes = []

    def gh(*command):
        if command[0] != "api":
            changes.append(command[:3])
        elif "/runs?" in command[1]:
            return {"workflow_runs": []}
        else:
            return {"workflows": [
                {"path": "v2-odds-scheduler.yml", "state": "disabled_inactivity"},
                {"path": "run-unibet-closing.yml", "state": "disabled_manually"},
                {"path": "unrelated.yml", "state": "disabled_inactivity"},
            ]}

    check(gh, now=now, apply=False)
    assert not changes
    check(gh, now=now, apply=True)
    assert changes == [("workflow", "enable", "v2-odds-scheduler.yml"),
                       ("workflow", "run", "v2-odds-scheduler.yml")]
