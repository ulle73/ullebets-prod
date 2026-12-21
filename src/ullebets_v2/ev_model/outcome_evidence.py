"""091. Read-only release checks for training labels from the live archive."""
from ullebets_v2.ev_model.archive_integrity import PERIODS, _read_copy
from ullebets_v2.ev_model.team_strength import STATS
from ullebets_v2.settlement.common import normalize_scope


def _score(row):
    def number(x):
        return x.get("current") if isinstance(x, dict) else x

    return [number(row.get(k)) for k in ("homeScore", "awayScore")]


def _final(result, periods, record, key):
    state = result.get("status")
    if isinstance(state, dict):
        if str(state.get("description", "")).upper() in {"AET", "AP", "AFTER EXTRA TIME", "AFTER PENALTIES"}:
            return False
        state = state.get("type")
    if state and state != "finished":
        return False
    if any(v is None or type(v) is not int or v < 0 for v in record["score"]):
        return False
    if _score(result) != record["score"]:
        return False
    for field, expected in (("id", key.split(":")[1]), ("home", record["home"]), ("away", record["away"])):
        if result.get(field) is not None and str(result[field]) != str(expected):
            return False
    if result.get("startTimestamp") is not None and result["startTimestamp"] != record["start"]:
        return False
    if any(p.get("text") in {"AET", "AP"} or (p.get("time") or 0) > 90 for p in periods):
        return False
    full = [p for p in periods if p.get("text") == "FT"]
    if full:
        return (len(full) == 1 and full[0].get("time") == 90 and full[0].get("isLive") is False
                and _score(full[0]) == record["score"])
    return state == "finished"


def verify(key, labels, record):
    if not record:
        return "missing_result"
    if (len(labels) != len(STATS) or {r["stat"] for r in labels} != set(STATS)
            or any(r["match_key"] != key or any(r[k] != record[k] for k in ("home", "away", "start"))
                   for r in labels)):
        return "identity"
    if (record["fetched"] < record["start"] + 90 * 60
            or any(r["available"] != max(record["start"] + 10800, record["fetched"]) for r in labels)):
        return "release"
    evidence = record["evidence"]
    results, stats, incidents = (evidence[k] for k in ("raw_results", "raw_match_statistics", "raw_incidents"))
    if not results or not stats:
        return "missing_receipt"
    if len(results) != 1 or len(stats) != 1 or len(incidents) > 1:
        return "ambiguous_receipt"
    if any("sofascore:" + item["id"] != key or not item["valid"] for item in results + stats + incidents):
        return "source_integrity"
    if not _final(results[0]["data"], incidents[0]["data"] if incidents else [], record, key):
        return "unconfirmed_final"
    shown, clean = _read_copy(stats[0]["data"])
    if not shown or clean != set(STATS):
        return "incomplete_or_conflicting"
    for r in labels:
        stat = r["stat"]
        if shown[stat, "ALL"] != (r["h"], r["a"]):
            return "canonical_mismatch"
        if any(shown[stat, "1ST"][i] + shown[stat, "2ND"][i] != shown[stat, "ALL"][i] for i in (0, 1)):
            return "half_sum"
    if any(shown["shotsOnGoal", p][i] > shown["totalShots", p][i] for p in PERIODS for i in (0, 1)):
        return "impossible_attempts"
    return "verified"


def verify_training_match(key, labels, record, samples, evidence):
    """Require the actual used by every frozen sample to agree with its own period and side."""
    status = verify(key, labels, record)
    if status != "verified":
        return status
    counts, _ = _read_copy(record["evidence"]["raw_match_statistics"][0]["data"])
    if not samples:
        raise ValueError("Missing training samples")
    for row, _, start in samples:
        if row["match_key"] != key or start.timestamp() != record["start"]:
            return "training_identity"
        pair = counts.get((row["stat_key"], row["period"]))
        if pair is None or not row.get("scope"):
            return "training_market"
        h, a = pair
        actual = {"all": h + a, "home": h, "away": a}.get(normalize_scope(row["scope"]))
        if actual is None or evidence[row["score_key"]][1] != actual:
            return "training_actual"
    return "verified"
