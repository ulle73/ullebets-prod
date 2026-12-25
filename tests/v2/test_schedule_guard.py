from datetime import UTC, datetime, timedelta

from scripts.forward_v2.guard_schedules import cadence, check, overdue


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
                {"path": "v2-schedule-guard.yml", "state": "disabled_inactivity"},
                {"path": "unrelated.yml", "state": "disabled_inactivity"},
            ]}

    check(gh, now=now, apply=False)
    assert not changes
    check(gh, now=now, apply=True)
    assert changes == [("workflow", "enable", "v2-odds-scheduler.yml"),
                       ("workflow", "run", "v2-odds-scheduler.yml"),
                       ("workflow", "enable", "v2-schedule-guard.yml")]


def test_daily_fallback_uses_only_stored_data_once_and_respects_disabled_jobs():
    now = datetime(2026, 12, 21, 7, 10, tzinfo=UTC)
    calls = []
    daily = ["update-teamstats-and-teamprofiles.yml", "v2-healthcheck.yml"]
    runs = []
    state = "active"

    def gh(*command):
        if command[0] != "api":
            calls.append((command[2], command[-1]))
        elif "/runs?" in command[1]:
            return {"workflow_runs": runs}
        else:
            return {"workflows": [{"path": name, "state": state} for name in daily]}

    check(gh, now=now.replace(hour=5), apply=True, hosted=True)
    check(gh, now=now.replace(hour=22), apply=True)
    check(gh, now=now, apply=False)
    assert not calls
    check(gh, now=now, apply=True, hosted=True)
    assert calls == [(daily[0], "profiles_only=true"), (daily[1], "check_connectivity=false")]
    calls.clear()
    runs.append({"created_at": now.isoformat(), "head_branch": "main", "event": "workflow_dispatch", "status": "completed"})
    check(gh, now=now + timedelta(hours=5), apply=True)
    runs[0]["status"] = "in_progress"
    check(gh, now=now + timedelta(days=1), apply=True)
    state = "disabled_manually"
    runs.clear()
    check(gh, now=now, apply=True, hosted=True)
    assert not calls


def test_hosted_handoff_never_enables_workflows_or_starts_a_second_watcher():
    now = datetime.now(UTC)
    latest = {"created_at": (now - timedelta(hours=5)).isoformat(), "head_branch": "main",
              "event": "workflow_dispatch", "status": "in_progress"}
    calls = []

    def gh(*command):
        if command[0] != "api":
            calls.append(command[:3])
        elif "/runs?" in command[1]:
            assert "run-unibet-closing.yml" in command[1]
            return {"workflow_runs": [latest]}
        else:
            return {"workflows": [
                {"path": "v2-odds-scheduler.yml", "state": "disabled_inactivity"},
                {"path": "run-unibet-closing.yml", "state": "active"},
                {"path": "ev-shadow-settlement.yml", "state": "disabled_manually"},
                {"path": "train-ml-models.yml", "state": "active"},
                {"path": "v2-schedule-guard.yml", "state": "active"},
            ]}

    report = check(gh, now=now, apply=True, hosted=True)
    assert "v2-schedule-guard.yml" not in report
    assert not calls
    latest["status"] = "completed"
    check(gh, now=now, apply=True, hosted=True)
    assert calls == [("workflow", "run", "run-unibet-closing.yml")]
    latest["created_at"] = now.isoformat()
    check(gh, now=now, apply=True, hosted=True)
    assert len(calls) == 1


def test_odds_are_read_more_often_while_the_shot_lines_open():
    thursday, name = datetime(2026, 11, 12, tzinfo=UTC), "v2-odds-scheduler.yml"
    assert cadence(name, 70, thursday.replace(hour=7)) == 35
    assert cadence(name, 70, thursday.replace(hour=11)) == 70
    assert cadence(name, 70, thursday.replace(day=13, hour=8)) == 70
    assert cadence("run-unibet-closing.yml", 20, thursday.replace(hour=8)) == 20
