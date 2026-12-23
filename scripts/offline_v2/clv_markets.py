"""Cross-market stress test on the five common frozen models."""
import argparse
import os
import random
from collections import Counter
from collections import defaultdict
from statistics import mean

from clv_pilot import CACHE, MODELS, dt, freeze, json, prepare, select, sha256

PANEL = MODELS[:5]
DATES = ("2026-12-20", "2026-12-21", "2026-12-22")
STATS = ("cornerKicks", "shotsOnGoal", "totalShots")


def load():
    return {stat: freeze(CACHE, DATES, stat, PANEL) for stat in STATS}


OFFICIAL = CACHE / "official.json"
DIGEST = "bc2e5d3ec96396855be8fbbfbc41a598180a478246ef1f253f8a25986667bbb8"


def closing_prices():
    content = OFFICIAL.read_bytes()
    if sha256(content).hexdigest() != DIGEST:
        raise ValueError("Closing evidence changed")
    return {tuple(key): (dt(t), odds) for *key, t, odds in json.loads(content)}


def clv(prices, mid, stat, key, ready, price, kickoff):
    closed, last = prices[mid, stat, *key]
    if not (ready < closed < dt(kickoff) and last > 1 and price > 1):
        raise ValueError("Invalid close")
    return 100 * (price / last - 1)


def decisions(data, stats):
    results = defaultdict(dict)
    counts = defaultdict(int)
    for mid in sorted(data[stats[0]]):
        choices = {}
        for stat in stats:
            ko, rows = data[stat][mid]
            if dt(ko) != dt(data[stats[0]][mid][0]):
                raise ValueError("Mismatched fixture")
            blind = [r[:-1] + [None] for r in rows if r[0] != "T_MINUS_10M"]
            current, _ = prepare(mid, ko, blind, stat, PANEL)
            for key, (scores, price, ready) in current.items():
                scores["key_order"] = 0
                choices[(stat, *key)] = (scores, price, ready)
                counts[stat] += 1
        if len({k[:-1] for k in choices}) < 2:
            continue
        ready = max(c[2] for c in choices.values())
        for rule in next(iter(choices.values()))[0]:
            values = []
            for pick in select(choices, rule):
                stat, key = pick[0], pick[1:]
                scores, price, _ = choices[pick]
                values.append((stat, key, ready, price, ko))
            results[rule][mid] = values
    return counts, results


def evaluate(data, stats, prices):
    counts, records = decisions(data, stats)
    return counts, {rule: {mid: [clv(prices, mid, *pick) for pick in pair]
                           for mid, pair in group.items()} for rule, group in records.items()}


def contrast(results, rule, control):
    g = results[rule]
    diff = [mean(g[i]) - mean(results[control][i]) for i in sorted(g)]
    rng = random.Random(2312)
    draws = sorted(mean(rng.choices(diff, k=len(diff))) for _ in range(5000))
    return [round(x, 4) for x in (mean(diff), draws[125], draws[4874])]


def report(data):
    for stats in (STATS, STATS[:1], STATS[1:], (STATS[1],), (STATS[2],)):
        counts, results = evaluate(data, stats, closing_prices())
        print(dict(counts), "joint", len(results["reversal"]))
        for rule, g in results.items():
            closed = [v for pair in g.values() for v in pair]
            print(rule, len(closed), round(mean(closed), 4))
        if stats in (STATS[:1], STATS[1:]):
            rule = "key_order" if stats == STATS[:1] else "longshot"
            g = results[rule]
            print(rule, "signs", Counter((x > 0) - (x < 0) for z in g.values() for x in z))
            print("worst delete-one", min(mean(mean(v) for j, v in g.items() if j != i) for i in g))
            for control in ("V6", "momentum", "random"):
                print(rule, "minus", control, contrast(results, rule, control))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit", action="store_true")
    args = parser.parse_args()
    data = load()
    digest = sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if digest != "7fcaeaf82129db02c147c9d6c22ffe51dd34d425410f4f20312bca1cbefcc1e1":
        raise ValueError("Market input changed")
    if args.audit:
        from pymongo import MongoClient
        from audit_clv_pilot import audit
        with MongoClient(os.environ["MONGODB_URI"], tz_aware=True) as client:
            verified = {}
            for stat in STATS:
                verified.update(audit(client.ullebets_v2, stat, data[stat], PANEL))
            rows = sorted([*k, t.isoformat(), o] for k, (t, o) in verified.items())
            content = json.dumps(rows, separators=(",", ":")).encode()
            if sha256(content).hexdigest() != DIGEST:
                raise ValueError("Raw replay changed")
            if not OFFICIAL.exists():
                with OFFICIAL.open("xb") as out:
                    out.write(content)
    report(data)
