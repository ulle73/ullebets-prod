"""102. Inspect original source directions and verify in-domain shot anchors."""
from collections import Counter
import gzip
import json

from capture_shot_offers import FOLDER
from run_goal_context import SOURCE, context_receipts, inputs
from ullebets_v2.ev_model.shot_offers import INTERVAL, SHOTS, audit

DIGEST = "87824562f015e4c6e63629e6c4a5d6f9d32009ca43a1a8d19a6cdee4785dad6a"


def verified_prices():
    data, _ = inputs(SOURCE)
    receipts, snapshots, _, total = context_receipts(data["prices"], FOLDER, DIGEST)
    accepted, report = audit(data["prices"], receipts, snapshots)
    report.update(digest=DIGEST, receipts=total, valid=len(receipts))
    return accepted, receipts, report


def main():
    accepted, _, report = verified_prices()
    offers = [o for path in sorted(FOLDER.glob("context-*.json.gz"))
              for r in json.loads(gzip.decompress(path.read_bytes())) for o in r["offers"]]
    report["criteria"] = len({o["criterion"] for o in offers})
    report["unmapped"] = sorted({o["criterion"] for o in offers
                                 if (not o["label"] or "shot" in o["label"].lower())
                                 and o["criterion"] not in SHOTS and o["criterion"] != INTERVAL})
    report["full_time"] = {stat: Counter(p["type"] for o in offers
                                         if SHOTS.get(o["criterion"], (None,))[0] == stat
                                         and o["lifetime"] == "FULL_TIME" for p in o["outcomes"])
                           for stat in ("totalShots", "shotsOnGoal")}
    report["interval_events"] = len({o["event_id"] for o in offers if o["criterion"] == INTERVAL})
    report["verified_fixtures"] = {stat: len({p["match_key"] for p in accepted if p["stat"] == stat})
                                   for stat in report["anchors"]}
    content = json.dumps(report, indent=2)
    (FOLDER / "report.json").write_text(content, encoding="utf-8")
    print(content)


if __name__ == "__main__":
    main()
