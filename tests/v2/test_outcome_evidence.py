from copy import deepcopy
from datetime import datetime, timedelta, UTC

from ullebets_v2.ev_model.outcome_evidence import STATS, verify, verify_training_match
from ullebets_v2.ev_model.forward_receipts import RecentReceipts


KEY = "sofascore:7"


def sample():
    meta = dict(home="A", away="B", start=1000)
    labels = [dict(meta, stat=s, h=6, a=4, available=11800, match_key=KEY) for s in STATS]
    items = [[s, period, str(h), str(a), h, a] for s in STATS
             for period, h, a in (("ALL", 6, 4), ("1ST", 2, 1), ("2ND", 4, 3))]
    score = {"homeScore": 2, "awayScore": 0}
    sources = {"raw_results": score, "raw_match_statistics": items,
               "raw_incidents": [dict(score, text="FT", time=90, isLive=False)]}
    evidence = {k: [dict(id="7", valid=True, data=data)] for k, data in sources.items()}
    return labels, dict(meta, fetched=8800, score=[2, 0], evidence=evidence)


def test_recent_forward_grades_require_exact_receipts_and_correct_period_side_and_direction():
    labels, record = sample()
    start = datetime.fromtimestamp(1000, UTC)
    row = dict(match_key=KEY, formula_id="test", stat_key="cornerKicks", scope="total", period="1ST",
               match_start_time=start, home_value=2, away_value=1, actual_value=3, line_value=3.5,
               direction="under", settlement_result="win", win=True)

    def report(source=record, **changes):
        audit = RecentReceipts(start + timedelta(days=14))
        audit.add(dict(row, **changes))
        return audit.report({KEY: labels}, {KEY: source})

    assert report()["matches"] == {"verified": 1}
    assert report(scope="away", actual_value=1)["status"] == "verified"
    assert report(scope="home", actual_value=2, direction="over", line_value=1.5)["status"] == "verified"
    assert report(period="2ND")["problems"][KEY] == ["count_mismatch"]
    assert report(match_start_time=start + timedelta(seconds=1))["problems"][KEY] == ["kickoff_mismatch"]
    assert report(direction="over")["problems"][KEY] == ["outcome_mismatch"]
    assert report(scope=None)["problems"][KEY] == ["invalid_market"]
    assert report(source=None)["grades"] == {"test": {"missing_result": 1}}
    assert report(match_start_time=start - timedelta(seconds=1))["status"] == "no_grades"
    record["evidence"]["raw_results"].clear()
    assert report()["problems"] == {KEY: ["missing_receipt"]}
    assert RecentReceipts(start).audit(None)["status"] == "no_grades"


def test_approved_full_time_counts_do_not_guarantee_the_training_side_and_period():
    labels, r = sample()
    start = datetime.fromtimestamp(1000, UTC)
    row = dict(match_key=KEY, stat_key="cornerKicks", scope="total", period="1ST", score_key="k")
    evidence = {"k": ("hash", 3)}

    def check():
        return verify_training_match(KEY, labels, r, [(row, 1, start)], evidence)

    assert check() == "verified"
    row["scope"] = "away"
    assert check() == "training_actual"
    row["period"] = "2ND"
    assert check() == "verified"
    row["period"] = "FT"
    assert check() == "training_market"
    row["match_key"] = "other"
    assert check() == "training_identity"
    assert verify_training_match(KEY, labels, None, [], evidence) == "missing_result"


def test_same_receipt_score_or_explicit_regulation_finish():
    labels, r = sample()
    assert verify(KEY, labels, r) == "verified"
    r["evidence"]["raw_incidents"] = []
    assert verify(KEY, labels, r) == "unconfirmed_final"
    event = r["evidence"]["raw_results"][0]["data"]
    event["status"] = {"type": "finished"}
    event["homeScore"] = {"current": 2}
    assert verify(KEY, labels, r) == "verified"
    event["home"] = "B"
    assert verify(KEY, labels, r) == "unconfirmed_final"


def test_reject_early_release_wrong_hash_duplicate_and_missing_half():
    labels, r = sample()
    early = deepcopy(labels)
    early[0]["available"] -= 1
    assert verify(KEY, early, r) == "release"
    entries = r["evidence"]["raw_match_statistics"]
    entries[0]["valid"] = False
    assert verify(KEY, labels, r) == "source_integrity"
    entries[0]["valid"] = True
    entries.append(entries[0])
    assert verify(KEY, labels, r) == "ambiguous_receipt"
    entries.pop()
    entries[0]["data"][1][2:6] = ["1", "1", 1, 1]
    assert verify(KEY, labels, r) == "half_sum"
    entries[0]["data"].pop()
    assert verify(KEY, labels, r) == "incomplete_or_conflicting"


def test_final_score_disagreement_and_nonfinal_receipts():
    for field, value in [("time", 120), ("text", "HT"), ("homeScore", 1), ("isLive", True)]:
        labels, r = sample()
        r["evidence"]["raw_incidents"][0]["data"][0][field] = value
        assert verify(KEY, labels, r) == "unconfirmed_final"
