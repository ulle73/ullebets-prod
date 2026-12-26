"""Can shots left in a match be foretold live from the score, the clock and the shots so far?

Read only. Gate, set before the first look: the full rule must have lower log loss than the pre-match forecast alone
(z >= 3) on matches from 2026-09-15 on, with every number fitted on earlier matches, and the chance of "over" may be
at most 3 points off in every tenth. Matches with a red card before the clock time are left out.
Usage: python scripts/offline_v2/test_live_shots.py --output report.json
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from math import lgamma, log
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_team_habits import SPLIT, goals_of, load  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import MIN_MATCH_SHOTS, ON_TARGET  # noqa: E402

CLOCKS = (15, 30, 45, 60, 70, 80)
TRUST = {"for": 7, "against": 14}
WEIGHTS = (3, 5, 8, 12, 20, 40, 1e9)


def rows_for(stat: str, shots: dict, incidents: dict, results: dict, one_red: bool = False) -> list[dict]:
    """One row per team and clock. With one_red also the clocks after a single sending-off: men is -1 for the team that is short, else 1."""
    keep = (lambda s: s["shotType"] in ON_TARGET) if stat == "shotsOnGoal" else (lambda s: True)
    venue, teams, rows = defaultdict(lambda: [0.0, 0]), defaultdict(lambda: [0.0, 0.0]), []
    for key, r in sorted(results.items(), key=lambda kv: kv[1]["start_time"]):
        found, events = shots.get(key, []), incidents.get(key, [])
        if len(found) < MIN_MATCH_SHOTS or not events:
            continue
        goals = goals_of(events)
        reds = [i["time"] for i in events if i.get("incidentType") == "card" and i.get("incidentClass") in ("red", "yellowRed")]
        off = [(i["time"], i.get("isHome")) for i in events if i.get("incidentType") == "card" and i.get("incidentClass") in ("red", "yellowRed")
               and (i.get("player") or {}).get("id") is not None]
        sides = {True: r["home_team_key"], False: r["away_team_key"]}
        counts = {home: [s["time"] for s in found if s["isHome"] is home and keep(s)] for home in sides}
        for home, team in sides.items():
            level = venue[r["league_key"], home]
            own, other = teams[team, "for"], teams[sides[not home], "against"]
            if level[1] >= 30 and own[1] >= 5 and other[1] >= 5:
                pre = level[0] / level[1]
                for (seen, n), trust in ((own, TRUST["for"]), (other, TRUST["against"])):
                    pre *= (seen + trust) / (n + trust)
                for clock in CLOCKS:
                    lead = sum(1 if h is home else -1 for t, h in goals if t <= clock)
                    gone = [h for t, h in off if t <= clock]
                    if not any(t <= clock for t in reds) or (one_red and len(gone) == 1 and isinstance(gone[0], bool)):
                        rows.append({"match": key, "men": 0 if not gone else -1 if gone[0] is home else 1, "late": r["start_time"].replace(tzinfo=SPLIT.tzinfo) >= SPLIT, "clock": clock, "pre": pre,
                                     "lead": int(np.clip(lead, -2, 2)), "sofar": sum(t <= clock for t in counts[home]), "left": sum(t > clock for t in counts[home]),
                                     "times": counts[home]})
        for home, team in sides.items():
            level = venue[r["league_key"], home]
            if level[1] >= 10:
                ratio = len(counts[home]) / (level[0] / level[1])
                for name in ((team, "for"), (sides[not home], "against")):
                    teams[name][0] += ratio
                    teams[name][1] += 1
        for home in sides:
            venue[r["league_key"], home][0] += len(counts[home])
            venue[r["league_key"], home][1] += 1
    return rows


def loss(mean: np.ndarray, seen: np.ndarray, spread: float) -> np.ndarray:
    """Negative log chance of the count, negative binomial with variance mean * spread."""
    size = mean / (spread - 1)
    fact = np.array([lgamma(k + 1) for k in range(80)])
    gamma = np.vectorize(lgamma)
    return -(gamma(seen + size) - gamma(size) - fact[seen] + size * np.log(1 / spread) + seen * log(1 - 1 / spread))


def chance_over(mean: float, spread: float, line: float) -> float:
    size, total, p = mean / (spread - 1), 0.0, (1 / spread) ** (mean / (spread - 1))
    for k in range(int(line) + 1):
        total += p
        p *= (size + k) / (k + 1) * (1 - 1 / spread)
    return 1 - total


def fit(rows: list[dict]) -> dict:
    share = {c: float(np.mean([sum(t > c for t in r["times"]) for r in rows if r["clock"] == CLOCKS[0]]) / np.mean([len(r["times"]) for r in rows if r["clock"] == CLOCKS[0]])) for c in range(0, 91)}
    level = sum(r["left"] for r in rows) / sum(r["pre"] * share[r["clock"]] for r in rows)
    best = None
    for weight in WEIGHTS:
        base = np.array([r["pre"] * share[r["clock"]] * (weight + r["sofar"]) / (weight + r["pre"] * (1 - share[r["clock"]])) for r in rows])
        left, lead = np.array([r["left"] for r in rows]), np.array([r["lead"] for r in rows])
        pace = {g: float(left[lead == g].sum() / base[lead == g].sum()) for g in range(-2, 3)}
        mean = base * np.array([pace[g] for g in lead])
        spread = max(1.01, float(np.mean((left - mean) ** 2 / mean)))
        score = loss(mean, left, spread).mean()
        if best is None or score < best[0]:
            best = (score, {"weight": weight, "pace": pace, "spread": spread})
    return {"share": share, "level": level, **best[1]}


def forecasts(rows: list[dict], f: dict) -> dict[str, np.ndarray]:
    pre = np.array([r["pre"] for r in rows])
    share = np.array([f["share"][r["clock"]] for r in rows])
    sofar, clock = np.array([r["sofar"] for r in rows]), np.array([r["clock"] for r in rows])
    pace = np.array([f["pace"][r["lead"]] for r in rows])
    learned = pre * share * (f["weight"] + sofar) / (f["weight"] + pre * (1 - share))
    return {"before kickoff": pre * share * f["level"], "score only": pre * share * pace, "shots so far only": learned, "full rule": learned * pace,
            "same pace as so far": np.maximum(sofar / clock * (96 - clock), 0.3)}


def study(stat: str, rows: list[dict]) -> dict:
    train, test = [r for r in rows if not r["late"]], [r for r in rows if r["late"]]
    f = fit(train)
    left = np.array([r["left"] for r in test])
    scores = {name: loss(mean, left, f["spread"]) for name, mean in forecasts(test, f).items()}
    out = {"trainRows": len(train), "testRows": len(test), "testMatches": len({r["match"] for r in test}), "logLoss": {k: round(float(v.mean()), 4) for k, v in scores.items()}, "z": {}}
    ids = np.unique([r["match"] for r in test], return_inverse=True)[1]
    for name, values in scores.items():
        if name != "full rule":
            by_match = np.bincount(ids, values - scores["full rule"])  # one number per match, rows in a match are not separate
            out["z"][name] = round(float(by_match.mean() / by_match.std(ddof=1) * np.sqrt(len(by_match))), 2)
    mean, pairs = forecasts(test, f)["full rule"], []
    for m, y in zip(mean, left):
        for step in (-2, -1, 0, 1, 2):
            line = np.floor(m) + 0.5 + step
            if line > 0:
                pairs.append((chance_over(m, f["spread"], line), y > line))
    p, hit = np.array(pairs, float).T
    out["calibration"] = [[f"{int(b * 10)}-{int(b * 10) + 10}", int(i.sum()), round(100 * p[i].mean(), 1), round(100 * hit[i].mean(), 1)]
                          for b in range(10) for i in [(p >= b / 10) & (p < (b + 1) / 10)] if i.sum() > 50]
    out["bias"] = round(float(left.sum() / mean.sum()), 3)
    out["passed"] = bool(out["z"]["before kickoff"] >= 3 and all(abs(c[2] - c[3]) <= 3 for c in out["calibration"]))
    final = fit(rows)
    out["useThis"] = {"weight": final["weight"], "pace": {k: round(v, 3) for k, v in final["pace"].items()}, "spread": round(final["spread"], 3),
                      "shareLeft": {c: round(final["share"][c], 3) for c in range(0, 91, 5)}}
    out["trainedOnEarlier"] = {"weight": f["weight"], "pace": {k: round(v, 3) for k, v in f["pace"].items()}, "spread": round(f["spread"], 3)}
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output")
    args = parser.parse_args()
    shots, incidents, results, _ = load(get_database(V2Config.from_env(ROOT)))
    report = {stat: study(stat, rows_for(stat, shots, incidents, results)) for stat in ("totalShots", "shotsOnGoal")}
    text = json.dumps(report, indent=1, ensure_ascii=False)
    print(text)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
