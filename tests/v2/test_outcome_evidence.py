from copy import deepcopy

from ullebets_v2.ev_model.outcome_evidence import STATS, verify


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
