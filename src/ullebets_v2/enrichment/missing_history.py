"""Build historical V2 documents from a finished schedule and its statistic receipt."""
from datetime import datetime, UTC
from pathlib import Path

from ullebets_v2.enrichment.live import FetchResult, _build_raw_source_meta
from ullebets_v2.enrichment.replay import build_match_enrichment_documents
from ullebets_v2.ev_model.archive_integrity import _read_copy
from ullebets_v2.ev_model.outcome_evidence import verify
from ullebets_v2.ev_model.training_receipts import SOURCES, extract, live_counts
from ullebets_v2.fixtures.live import build_aggregated_fixture_payload
from ullebets_v2.fixtures.replay import build_fixture_documents, canonical_json_hash
from ullebets_v2.fixtures.reports import build_source_link_documents


def final_identity(event):
    status = event["status"]
    if status["type"] != "finished" or status.get("code") != 100:
        raise ValueError("Not a regulation final")
    teams, score = [], []
    for side in ("home", "away"):
        teams.append(event[side + "Team"]["id"])
        shown = event[side + "Score"]
        goals = shown["current"]
        if (type(goals) is not int or goals < 0 or shown.get("normaltime") != goals
                or shown.get("display") != goals or shown["period1"] + shown["period2"] != goals):
            raise ValueError("Conflicting final score")
        score.append(goals)
    if teams[0] == teams[1] or not all(type(team) is int and team > 0 for team in teams):
        raise ValueError("Invalid teams")
    return event["id"], event["startTimestamp"], *teams, *score


def validate(docs):
    """Use 091 checks and reconcile every derived side and period against its raw pair."""
    result, = docs["match_results"]
    key = result["match_key"]
    fixture, = docs["fixtures_canonical"]
    if any(fixture[k] != result[k] for k in ("match_key", "home_team_key", "away_team_key", "start_time")):
        raise ValueError("Different fixture")
    evidence = {k: [] for k in SOURCES}
    for kind in ("raw_results", "raw_match_statistics"):
        raw, = docs[kind]
        if raw["fetched_at"] != result["fetched_at"] or raw["match_key"] != key:
            raise ValueError("Different receipt")
        evidence[kind].append(dict(id=str(raw["source_match_id"]), data=extract(kind, raw["payload"]),
                                   valid=canonical_json_hash(raw["payload"]) == raw["payload_hash"]))
    record = dict(home=result["home_team_key"].split(":")[-1], away=result["away_team_key"].split(":")[-1],
                  score=[result["home_score"], result["away_score"]], start=result["start_time"].timestamp(),
                  fetched=result["fetched_at"].timestamp(), evidence=evidence)
    stats = docs["match_stats_canonical"]
    labels = list(live_counts([result], [s for s in stats if s["period"] == "ALL"]))
    status = verify(key, labels, record)
    if status != "verified":
        return status
    values, _ = _read_copy(evidence["raw_match_statistics"][0]["data"])
    actual = {(s["stat_key"], s["period"], s["scope"]): s["actual_value"] for s in stats}
    for (stat, period), (h, a) in values.items():
        for scope, expected in (("home", h), ("away", a), ("all", h + a)):
            if actual.get((stat, period, scope)) != expected:
                return "canonical_mismatch"
    return "verified"


def build(event, schedule, stats, support):
    match_id, kickoff, home, away, h, a = final_identity(event)
    key = f"sofascore:{match_id}"
    event_time, stats_time = [datetime.fromisoformat(r["fetched"]) for r in (schedule, stats)]
    receipt = max(event_time, stats_time)
    if (min(event_time, stats_time).timestamp() < kickoff + 10800 or receipt > datetime.now(UTC)
            or event not in schedule["payload"]["events"]):
        raise ValueError("Invalid receipt timing or event linkage")
    day = schedule["source_date"]
    raw = dict(source_name=schedule["name"], source_provider="rapidapi", source_url=schedule["url"],
               source_date=day, events=[event], category_id=schedule["category_id"], api_key_slot=0)
    payload = build_aggregated_fixture_payload(date=day, live_batches=[raw], fetched_at=event_time)
    fixture = build_fixture_documents(payload=payload, support_docs=support,
                                      source_path=Path("history") / f"{day}-{match_id}.json")
    target, = fixture["canonical"]
    # A promoted team is missing in the support list. Its source id is still checked below.
    if (target["mapping_confidence"] not in {"exact_support_ids", "league_only"} or target["match_key"] != key
            or target["home_team_key"] != f'{target["league_key"]}:{home}'
            or target["away_team_key"] != f'{target["league_key"]}:{away}'):
        raise ValueError("Unsupported team identity")

    def meta(kind, data, source):
        fetch = FetchResult(True, data, source["name"], "rapidapi", source["url"],
                            source["name"], 0, 200, 1, False)
        return _build_raw_source_meta(artifact_type=kind, match_key=key, payload=data,
                                      fetch_result=fetch, fetched_at=receipt)

    match = dict(matchId=match_id, timestamp=kickoff, date=target["fixture_date_stockholm"],
                 savedAt=receipt.isoformat(), leagueKey=target["league_key"],
                 mappingConfidence=target["mapping_confidence"], homeTeamId=home, awayTeamId=away,
                 homeTeamKey=target["home_team_key"], awayTeamKey=target["away_team_key"],
                 homeTeamName=target["home_team_name"], awayTeamName=target["away_team_name"],
                 homeScore=h, awayScore=a, matchDetails=stats["payload"], _resultPayload=event,
                 _rawSources=dict(result=meta("result", event, schedule),
                                  matchDetails=meta("match_statistics", stats["payload"], stats)))
    source = dict(source_file=f"history:{day}:{match_id}", source_role=None, matches=[match])
    docs = build_match_enrichment_documents(source_rows=[source], support_docs=support)
    docs["fixtures_canonical"] = [target]
    docs["raw_fixtures"] = [fixture["raw"]]
    docs["fixture_source_links"] = build_source_link_documents(
        raw_fixture_docs=[dict(raw, payload_hash=fixture["raw"]["payload_hash"])],
        canonical_fixture_docs=[target])
    return docs
