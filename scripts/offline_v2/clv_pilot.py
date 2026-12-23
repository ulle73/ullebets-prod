"""Offline CLV pilot. Freeze the public API projection or replay the pinned input."""
import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from ullebets_v2.odds.market_evidence import excluded_snapshot_keys

CACHE = ROOT / "data/v2/clv"
PIN = CACHE / "pilot.json"
MODELS = ("V2", "V3", "V4", "V5", "V6", "078")
EARLY, DECISION, CLOSE = "T_MINUS_2H", "T_MINUS_30M", "T_MINUS_10M"
dt = datetime.fromisoformat


def fetch(cache, dates):
    from urllib.request import urlopen
    from urllib.parse import quote

    def get(resource, path):
        if not path.exists():
            with urlopen("https://ullebets-prod-preview.vercel.app/api/v1/" + resource, timeout=90) as response:
                body = response.read()
            json.loads(body)
            with path.open("xb") as out:
                out.write(body)
        return json.loads(path.read_bytes())

    cache.mkdir(parents=True, exist_ok=True)
    for date in dates:
        if dt(date).date().isoformat() != date:
            raise ValueError(date)
        board = get("dashboard?date=" + date, cache / f"d{date}.json")
        for game in board["matches"]:
            get("matches/" + quote(game["matchKey"], safe=""), cache / f"m{int(game['sourceMatchId'])}.json")


def freeze(cache, dates, stat="cornerKicks", panel=MODELS):
    # Source: /api/v1/dashboard?date=... and /api/v1/matches/sofascore%3A...
    data = {}
    for date in dates:
        board = json.loads((cache / f"d{date}.json").read_bytes())
        if board["selectedDate"] != date:
            raise ValueError("Wrong day")
        for game in board["matches"]:
            mid = game["matchKey"]
            detail = json.loads((cache / f"m{game['sourceMatchId']}.json").read_bytes())
            if mid in data or any(game[k] != detail["match"][k] for k in ("matchKey", "startTime")):
                raise ValueError(mid)
            rows = []
            for r in detail["forecastHistory"]:
                cp = r["checkpoint"]
                if r["statKey"] != stat or cp not in (EARLY, DECISION, CLOSE):
                    continue
                model = "078" if r["modelId"] == "adaptive:corner_market_calibration_078_v1" else r["modelLabel"].split()[0]
                if model not in panel or (cp != DECISION and model != "V6"):
                    continue
                rows.append([cp, r["scope"], r["period"], r["line"], r["direction"],
                             model, r["capturedAt"], r["predictedAt"], r["odds"],
                             r["probability"], r["closingOdds"] if cp == DECISION else None])
            data[mid] = [game["startTime"], sorted(rows)]
    return data


def prepare(mid, kickoff, rows, stat="cornerKicks", panel=MODELS):
    by = defaultdict(dict)
    for cp, scope, period, line, side, model, observed, predicted, odds, p, close in rows:
        key = (scope, period, line, side)
        snapshot = f"{mid}|{mid}|{stat}|{scope}|{period}|{line}|{cp}"
        if snapshot in excluded_snapshot_keys():
            continue
        if not (dt(observed) <= dt(predicted) < dt(kickoff) and odds > 1 and 0 <= p <= 1):
            raise ValueError(snapshot)
        if model in by[cp, key]:
            raise ValueError("Duplicate quote")
        by[cp, key][model] = (observed, predicted, odds, p, close)
    choices = {}
    for (cp, key), models in list(by.items()):
        if cp != DECISION or set(models) != set(panel):
            continue
        obs, _, odds, _, _ = models["V6"]
        if len({(v[0], v[2]) for v in models.values()}) != 1:
            raise ValueError("Mismatched model inputs")
        decision = max(dt(v[1]) for v in models.values())
        if (dt(kickoff) - decision).total_seconds() < 1200:
            continue
        prior = by.get((EARLY, key), {}).get("V6")
        move = prior[2]/odds-1 if prior and dt(prior[0]) < dt(obs) else 0
        scores = {m: v[3]*odds-1 for m, v in models.items()}
        scores.update(consensus=median(scores[m] for m in ("V2", "V4", "V6", "078") if m in panel),
                      momentum=move, reversal=-move, favorite=-odds, longshot=odds,
                      random=int(sha256(str((mid, key)).encode()).hexdigest(), 16))
        choices[key] = (scores, odds, decision)
    return choices, by


def select(choices, rule):
    selected = []
    for key in sorted(choices, key=lambda k: (-choices[k][0][rule], k)):
        if not selected or selected[0][:-1] != key[:-1]:
            selected.append(key)
        if len(selected) == 2:
            break
    return selected


def grade(key, choices, by):
    _, odds, decision = choices[key]
    official = {v[4] for v in by[DECISION, key].values()}
    last = by.get((CLOSE, key), {}).get("V6")
    if not last or official != {last[2]} or dt(last[0]) <= decision:
        return None
    return 100 * (odds / last[2] - 1)


def paired(results):
    candidate = results["reversal"]
    values = [v for pair in candidate.values() for v in pair if v is not None]
    print("reversal signs", Counter((x > 0) - (x < 0) for x in values))
    if len(candidate) > 1 and len(values) == 2*len(candidate):
        print("worst delete-one mean", min(mean(mean(v) for i, v in candidate.items() if i != m)
                                            for m in candidate))
    print("paired differences: matches, mean pp, descriptive 95% interval")
    for rule, group in results.items():
        diff = [mean(candidate[i])-mean(v) for i, v in group.items()
                if None not in v and None not in candidate[i]]
        if not diff or rule == "reversal":
            continue
        rng = random.Random(2312)
        boot = sorted(mean(rng.choices(diff, k=len(diff))) for _ in range(5000))
        print("reversal minus", rule, len(diff), mean(diff), boot[125], boot[4874])


def lock(data, path):
    """Write all pre-close decisions without scores, results or later prices."""
    record = {}
    for mid, (ko, rows) in sorted(data.items()):
        blind = [r[:-1] + [None] for r in rows if r[0] != CLOSE]
        choices, _ = prepare(mid, ko, blind)
        if not choices or len({k[:-1] for k in choices}) < 2:
            record[mid] = []
            continue
        record[mid] = {rule: [[*k, choices[k][1], choices[k][2].isoformat()]
                              for k in select(choices, rule)]
                       for rule in next(iter(choices.values()))[0]}
    with path.open("x", encoding="utf8") as out:
        json.dump(record, out, sort_keys=True)


def run(data):
    results = defaultdict(dict)
    total = 0
    for mid, (ko, rows) in sorted(data.items()):
        choices, by = prepare(mid, ko, rows)
        total += len(choices)
        if not choices:
            continue
        for rule in next(iter(choices.values()))[0]:
            picks = select(choices, rule)
            if len(picks) == 2:
                results[rule][mid] = [grade(k, choices, by) for k in picks]
    complete = sorted(mid for mid in results["consensus"]
                      if all(None not in group[mid] for group in results.values()))
    print("fixtures, eligible sides, complete fixtures:", len(data), total, len(complete))
    print("rule picks matched mean% common%")
    for rule, group in results.items():
        values = [v for pair in group.values() for v in pair if v is not None]
        common = [mean(group[i]) for i in complete]
        print(rule, 2*len(group), len(values), round(mean(values), 4) if values else "-",
              round(mean(common), 4) if common else "-")
    paired(results)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", type=Path, help="new file from cached API responses")
    parser.add_argument("--dates", nargs="+", default=["2026-12-20", "2026-12-21", "2026-12-22"])
    parser.add_argument("--input", type=Path, default=PIN)
    parser.add_argument("--fetch", action="store_true", help="cache missing public responses")
    parser.add_argument("--lock", type=Path, help="write decisions only, without grading")
    args = parser.parse_args()
    if args.fetch:
        fetch(CACHE, args.dates)
    if args.freeze:
        content = json.dumps(freeze(CACHE, args.dates), sort_keys=True, separators=(",", ":")).encode()
        with args.freeze.open("xb") as out:
            out.write(content)
    path = args.freeze or args.input
    content = path.read_bytes()
    if path == PIN and sha256(content).hexdigest() != "4efbf0a487aaaaac35a3041d5e89e7abc30bfa7ea84d3a2b77cafbb21eaff159":
        raise ValueError("Pinned pilot changed")
    if args.lock:
        lock(json.loads(content), args.lock)
    else:
        run(json.loads(content))
