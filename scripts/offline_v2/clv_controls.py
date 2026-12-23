"""Additional historical controls. No training, outcome filters or database writes."""
import argparse
import os
from collections import defaultdict
from statistics import mean

from clv_pilot import (CACHE, DECISION, PIN, ROOT, dt, json, paired,
                       prepare, select, sha256)

from clv_markets import closing_prices, clv

JS = CACHE / "js.json"
DIGEST = "080d9e6c2b5a09e27bb62fbae68a6459a5e9dbf79298875fe8bf07eb97ca945c"
REGISTRY = json.loads((ROOT / "models/ev/shadow_formula_registry_v1.json").read_bytes())
FORMULAS = {"js:" + k for k in REGISTRY["js_formulas"]}


def snapshot(mid, key):
    scope, period, line, _ = key
    return f"{mid}|{mid}|cornerKicks|{scope}|{period}|{line}|{DECISION}"


def capture(db, data, target):
    if db.name != "ullebets_v2":
        raise ValueError("Unexpected database")
    keys = {snapshot(mid, key) for mid, (ko, rows) in data.items()
            for key in prepare(mid, ko, rows)[0]}
    query = {"match_key": {"$in": list(data)}, "snapshot_key": {"$in": sorted(keys)},
             "source_type": "js_formula", "domain_status": "formula_emitted",
             "valid_for_comparison": True}
    fields = ("formula_id direction snapshot_key journaled_at match_start_time "
              "odds_snapshot_time prediction_created_at expected_roi_units offered_odds "
              "observation_fingerprint_sha256").split()
    out = []
    for r in db.formula_observations.find(query, dict.fromkeys(fields, 1)):
        out.append([r[k].isoformat() if hasattr(r[k], "isoformat") else r[k] for k in fields])
    content = json.dumps(sorted(out), separators=(",", ":")).encode()
    if sha256(content).hexdigest() != DIGEST:
        raise ValueError("JS history changed")
    with target.open("xb") as f:
        f.write(content)


def compare(data, rows, prices):
    index = defaultdict(dict)
    for model, side, snap, written, ko, observed, predicted, score, odds, fingerprint in rows:
        group = index[snap, side]
        if model in group or not fingerprint or model not in FORMULAS:
            raise ValueError("Duplicate or unknown formula")
        if not (dt(observed) <= dt(predicted) <= dt(written)
                and (dt(ko)-dt(written)).total_seconds() >= 1200):
            raise ValueError("Formula unavailable at T-20")
        group[model] = (score, dt(ko), dt(observed), odds, dt(written))
    results = defaultdict(dict)
    for mid, (ko, quotes) in sorted(data.items()):
        choices, by = prepare(mid, ko, [r[:-1] + [None] for r in quotes if r[0] != "T_MINUS_10M"])
        if not choices:
            continue
        ready = max(c[2] for c in choices.values())
        for key, (scores, price, _) in choices.items():
            group = index.pop((snapshot(mid, key), key[-1]))
            if set(group) != FORMULAS:
                raise ValueError("Incomplete panel")
            for model, (score, start, obs, odds, written) in group.items():
                if (start, obs, odds) != (dt(ko), dt(by[DECISION, key]["V6"][0]), price):
                    raise ValueError("Wrong offer or time")
                scores[model] = score
                ready = max(ready, written)
        for key, (scores, price, _) in choices.items():
            choices[key] = (scores, price, ready)
            scores["key_order"] = 0
        for rule in next(iter(choices.values()))[0]:
            picks = select(choices, rule)
            if len(picks) != 2:
                raise ValueError("Volume mismatch")
            results[rule][mid] = [clv(prices, mid, "cornerKicks", k, ready, choices[k][1], ko) for k in picks]
    if index:
        raise ValueError("Unmatched JS projections")
    return results


def report(results):
    common = [mid for mid in results["reversal"]
              if all(None not in group[mid] for group in results.values())]
    print("Joint fixtures", len(common))
    for rule, group in results.items():
        values = [v for pair in group.values() for v in pair if v is not None]
        print(rule, len(values), round(mean(values), 4), round(mean(mean(group[m]) for m in common), 4))
    paired(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    content = PIN.read_bytes()
    if sha256(content).hexdigest() != "4efbf0a487aaaaac35a3041d5e89e7abc30bfa7ea84d3a2b77cafbb21eaff159":
        raise ValueError("Pilot history changed")
    data = json.loads(content)
    if args.capture:
        from pymongo import MongoClient
        with MongoClient(os.environ["MONGODB_URI"], tz_aware=True) as client:
            capture(client.ullebets_v2, data, JS)
    raw = JS.read_bytes()
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("JS history changed")
    rows = json.loads(raw)
    print("Constant formulas", sorted(m for m in FORMULAS if len({r[7] for r in rows if r[0] == m}) == 1))
    report(compare(data, rows, closing_prices()))
