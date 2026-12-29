from datetime import UTC, datetime, timedelta
from http import HTTPStatus
import json

from scripts.forward_v2 import report_data_alarm as report
from scripts.forward_v2.keep_schedules_alive import keep_alive
from ullebets_v2.read_api.http import dispatch_get
from ullebets_v2.verification import bet_alarm
from ullebets_v2.verification.data_alarm import BET365_FROM, MAX_AGE_HOURS, STATS, read_data_alarm

NOW = datetime(2026, 12, 21, 12, tzinfo=UTC)


class Collection(list):
    def find(self, query, projection=None, sort=None, limit=0):
        if sort:
            return sorted(self, key=lambda r: r["started_at"], reverse=True)[:limit]
        keys = query.get("match_key", {}).get("$in")
        window = query.get("start_time")
        return [r for r in self if (keys is None or r["match_key"] in keys)
                and (window is None or window["$gte"] <= r["start_time"] <= window["$lte"])]

    def find_one(self, query, projection=None, sort=None):
        rows = [r for r in self if all(r[k] == v for k, v in query.items())]
        return max(rows, key=lambda r: r["started_at"], default=None)


def database(*, age=1, minutes=(300, 10), start=NOW - timedelta(hours=10), stats=STATS, status="notstarted", final=True):
    return {
        "job_runs": Collection({"job_name": n, "status": "succeeded", "started_at": NOW - timedelta(hours=age)}
                               for n in MAX_AGE_HOURS),
        "fixtures_canonical": Collection([{"match_key": "m", "start_time": start, "status_type": status,
                                           "home_team_name": "A", "away_team_name": "B"}]),
        "market_snapshots": Collection({"match_key": "m", "stat_key": "shotsOnGoal",
                                        "snapshot_time": start - timedelta(minutes=m)} for m in minutes),
        "match_results_canonical": Collection([{"match_key": "m", "home_score": 1, "away_score": 0}] if final else []),
        "match_stats_canonical": Collection({"match_key": "m", "stat_key": s, "period": "ALL", "actual_value": 0}
                                            for s in stats),
        "other_book_prices": Collection(),
        **{name: Collection() for source, (target, _) in bet_alarm.TABLES.items() for name in (source, target)},
        "corner_matches": Collection(),
        "style_matches": Collection(),
        "closing_watch_sessions": Collection(),
    }


def missing(**kwargs):
    problems = read_data_alarm(database(**kwargs), now=NOW)["problems"]
    return problems[0]["missing"] if problems else []


def test_complete_match_and_fresh_jobs_are_ok():
    alarm = read_data_alarm(database(), now=NOW)
    assert (alarm["status"], alarm["matches_checked"]) == ("ok", 1)


def test_each_gap_is_reported():
    assert missing(minutes=()) == ["odds"]
    # A price after kickoff is not evidence of a pre-match price.
    assert missing(minutes=(-5,)) == ["odds"]
    assert missing(minutes=(300, 45)) == ["last_price"]
    assert missing(final=False) == ["result"]
    assert missing(stats=STATS[:2]) == ["statistics"]


def test_a_coming_match_without_odds_is_reported_while_it_can_be_saved():
    soon, later = NOW + timedelta(hours=17), NOW + timedelta(hours=19)
    assert missing(start=soon, minutes=(), stats=(), final=False) == ["odds"]
    # The last price, the reading at bet365 and the result do not exist yet.
    assert missing(start=soon, minutes=(1500,), stats=(), final=False) == missing(start=later, minutes=(), stats=(), final=False) == []


def test_a_match_never_read_at_bet365_is_reported():
    def gap(start, league="premier-league", read=False):
        db = database(start=start)
        db["fixtures_canonical"][0]["league_key"] = league
        db["other_book_prices"] += [{"match_key": "m", "book": "bet365"}] if read else []
        return [r["missing"] for r in read_data_alarm(db, now=start + timedelta(hours=1))["problems"]]
    assert gap(BET365_FROM) == [["bet365"]] and "bet365" in report.MISSING
    assert gap(BET365_FROM, read=True) == gap(BET365_FROM, league="mls") == gap(BET365_FROM - timedelta(hours=1)) == []


def test_unplayed_and_recent_matches_do_not_trigger_result_alarm():
    assert missing(status="postponed", minutes=(), final=False) == []
    assert missing(start=NOW - timedelta(hours=2), stats=(), final=False) == []


def test_stopped_or_never_run_jobs_trigger():
    assert read_data_alarm(database(age=5), now=NOW)["stopped_jobs"] == ["capture_odds_checkpoints", "place_count_bets"]
    empty = {**database(), "job_runs": Collection()}
    assert set(read_data_alarm(empty, now=NOW)["stopped_jobs"]) == set(MAX_AGE_HOURS)


def test_a_silent_closing_watch_is_reported_only_when_a_match_is_near():
    def stopped(ahead, silent, status="notstarted"):
        db = database(start=NOW + timedelta(minutes=ahead), minutes=(1500,), stats=(), final=False, status=status)
        if silent is not None:
            db["closing_watch_sessions"].append({"session_key": "closing-watch:global", "last_heartbeat_at": NOW - timedelta(minutes=silent), "started_at": NOW})
        return read_data_alarm(db, now=NOW)["stopped_jobs"]

    assert stopped(170, 46) == stopped(40, 46) == stopped(170, None) == ["closing_watch"]
    # Alive, no match near, the last readings already made, or the match called off.
    assert stopped(170, 44) == stopped(190, 600) == stopped(20, 600) == stopped(170, 600, "postponed") == []
    assert set(report.JOBS) == set(MAX_AGE_HOURS) | {"closing_watch"}


def test_endpoint_answers_503_with_report():
    db = {**database(), "job_runs": Collection()}
    status, payload = dispatch_get(db, "/api/v1/data-alarm", {})
    assert status == HTTPStatus.SERVICE_UNAVAILABLE and payload["status"] == "alarm"


def test_issue_opens_updates_and_closes_only_its_own():
    calls, rows = [], []

    def gh(*command):
        if command[0] == "api":
            return json.dumps(rows)
        calls.append(command[1])
        return ""

    alarm = read_data_alarm({**database(minutes=()), "job_runs": Collection()}, now=NOW)
    stranger = {"title": report.TITLE, "number": 1, "body": "", "user": {"login": "someone"}}
    rows.append(stranger)
    assert report.sync(gh, {"status": "ok"}) == "ok"
    assert report.sync(gh, alarm) == "opened"
    rows.append({**stranger, "number": 2, "body": report.body(alarm), "user": {"login": report.OWNER}})
    assert report.sync(gh, alarm) == "unchanged"
    assert report.sync(gh, {"status": "unreachable"}) == "updated"
    assert report.sync(gh, {"status": "ok"}) == "closed"
    assert calls == ["create", "edit", "close"]


def test_keepalive_commits_same_tree_only_after_quiet_period():
    calls = []

    def gh(*command):
        calls.append(command)
        if "ref/heads/main" in command[1]:
            return {"object": {"sha": "head"}}
        if command[1].endswith("/commits/head"):
            return {"tree": {"sha": "tree"}, "committer": {"date": "2026-12-23T00:00:00Z"}}
        return {"sha": "new"}

    start = datetime(2026, 12, 23, tzinfo=UTC)
    assert keep_alive(gh, now=start + timedelta(days=39), apply=True)["action"] == "none"
    assert keep_alive(gh, now=start + timedelta(days=40), apply=False)["action"] == "commit"
    assert len(calls) == 4
    assert keep_alive(gh, now=start + timedelta(days=40), apply=True)["created"] == "new"
    assert "tree=tree" in calls[-2] and "parents[]=head" in calls[-2] and "force=false" in calls[-1]
