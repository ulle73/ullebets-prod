"""Which team habits last from match to match, how the score changes the pace, and how far a scoring streak carries.

Read only. Gate, set before the first look: a team's earlier matches must foretell its next one against the league
at the same venue with z >= 3, with the right sign both before and after 2026-09-15. Only habits that pass are shown.
Usage: python scripts/offline_v2/test_team_habits.py --output report.json
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import MIN_MATCH_SHOTS, ON_TARGET, SET_PIECES, _in_box  # noqa: E402

SPLIT = datetime(2026, 9, 15, tzinfo=UTC)
GATE_Z = 3.0


def load(database) -> tuple[dict, dict, dict, dict]:
    def biggest(name: str) -> dict:
        out: dict = {}
        for row in database[name].find({}, {"_id": 0, "match_key": 1, "payload": 1}, batch_size=50):
            payload = row.get("payload")
            if isinstance(payload, dict):
                payload = payload.get("shotmap") or payload.get("incidents") or []
            if isinstance(payload, list) and len(payload) > len(out.get(row["match_key"], [])):
                out[row["match_key"]] = payload
        return out

    results = {r["match_key"]: r for r in database.match_results_canonical.find({}, {"_id": 0}) if r.get("home_team_key") and r.get("start_time")}
    stats: dict = defaultdict(dict)
    for r in database.match_stats_canonical.find(
        {"scope": {"$in": ["home", "away"]}, "stat_key": {"$in": ["cornerKicks", "fouls", "offsides", "yellowCards"]}},
        {"_id": 0, "match_key": 1, "stat_key": 1, "period": 1, "scope": 1, "actual_value": 1}):
        stats[r["match_key"]][r["stat_key"], r["period"], r["scope"]] = r["actual_value"]
    return biggest("raw_shotmaps"), biggest("raw_incidents"), results, stats


def minute(shot: dict) -> int:
    seconds = shot.get("timeSeconds")
    return min(int(seconds / 60 if seconds is not None else shot["time"]), 95)


def goals_of(incidents: list[dict]) -> list[tuple[int, bool]]:
    return sorted((g["time"], g["isHome"]) for g in incidents if g.get("incidentType") == "goal" and isinstance(g.get("isHome"), bool))


def candidates(shots: list[dict], home: bool, goals: list[tuple[int, bool]], has_goals: bool, stat: dict) -> dict[str, tuple[float, float]]:
    side = "home" if home else "away"
    own = [s for s in shots if s.get("isHome") is home and s.get("situation") != "penalty"]
    n, minutes = len(own), [minute(s) for s in own]
    xg = [s["xg"] for s in own if s.get("xg") is not None]
    count = lambda test: float(sum(bool(test(s)) for s in own))
    corners, fouls = stat.get(("cornerKicks", "ALL", side)), stat.get(("fouls", "ALL", side))
    out = {
        "shots": (n, 1), "setPieces": (count(lambda s: s["situation"] in SET_PIECES), 1),
        "setPieceShare": (count(lambda s: s["situation"] in SET_PIECES), n), "headerShare": (count(lambda s: s["bodyPart"] == "head"), n),
        "counters": (count(lambda s: s["situation"] == "fast-break"), 1), "boxShare": (count(_in_box), n),
        "blockedShare": (count(lambda s: s["shotType"] == "block"), n), "onTargetShare": (count(lambda s: s["shotType"] in ON_TARGET), n),
        "firstHalfShare": (count(lambda s: s["time"] <= 45), n), "earlyShots": (count(lambda s: s["time"] <= 15), 1),
        "lateShots": (count(lambda s: s["time"] >= 76), 1),
    }
    for name in ("fouls", "yellowCards", "offsides"):
        if (value := stat.get((name, "ALL", side))) is not None:
            out[name] = (value, 1)
    if n and len(xg) >= 0.8 * n:
        out["xgPerShot"] = (sum(xg), len(xg))
        out["goalsMinusXg"] = (count(lambda s: s["shotType"] == "goal") - sum(xg), 1)
    if n >= 4:
        out["topShooterShare"] = (max(Counter(s["player"]["id"] for s in own).values()), n)
    if corners:
        out["cornerShotsPerCorner"] = (count(lambda s: s["situation"] == "corner"), corners)
        if (first := stat.get(("cornerKicks", "1ST", side))) is not None:
            out["firstHalfCornerShare"] = (first, corners)
    if corners is not None and n:
        out["cornersPerShot"] = (corners, n)
    if fouls:
        out["yellowsPerFoul"] = (stat.get(("yellowCards", "ALL", side)) or 0, fouls)
    if has_goals:
        lead = np.array([sum(1 if h is home else -1 for t, h in goals if t < m) for m in range(96)])
        windows = {"paceLeading": lead > 0, "paceLevel": lead == 0, "paceTrailing": lead < 0}
        for name, scorer in (("paceAfterConceding", not home), ("paceAfterScoring", home)):
            window = np.zeros(96, bool)
            for t, h in goals:
                if h is scorer:
                    window[t + 1:t + 16] = True
            windows[name] = window
        for name, window in windows.items():
            if 10 <= window.sum() <= (96 if name.startswith("paceLe") or name == "paceTrailing" else 80):
                out[name] = (sum(window[m] for m in minutes) / window.sum() - n / 96, 1)
        if goals:
            out["firstGoal"] = (float(goals[0][1] is home), 1)
    return {k: v for k, v in out.items() if v[1]}


def slope(p: np.ndarray, y: np.ndarray, w: np.ndarray) -> tuple[float, float]:
    p, y = p - np.average(p, weights=w), y - np.average(y, weights=w)
    b = (w * p * y).sum() / (w * p * p).sum()
    return float(b), float(b * ((w * p) @ p) / np.sqrt(((w * p * (y - b * p)) ** 2).sum()))


def lasting(rows: list[tuple]) -> dict | None:
    """rows: league, team, kickoff, counted, out of, at home. Every forecast uses earlier matches only."""
    league, team, data = defaultdict(lambda: [0.0, 0.0]), defaultdict(lambda: [0.0, 0.0, 0]), []
    for key, name, start, counted, base, home in sorted(rows, key=lambda r: r[2]):
        level, past = league[key, home], team[name]
        if level[1] > 40 * (1 if base == 1 else 5) and past[2] >= 5:
            data.append((past[0] / past[1], counted / base - level[0] / level[1], base, start >= SPLIT))
        if level[1]:
            past[0] += counted - base * level[0] / level[1]
            past[1] += base
            past[2] += 1
        level[0] += counted
        level[1] += base
    if len(data) < 300:
        return {"matches": len(data), "passed": False, "reason": "too few matches"}
    p, y, w, late = (np.array(x) for x in zip(*data))
    late = late.astype(bool)
    b, z = slope(p, y, w.astype(float))
    before, after = (slope(p[i], y[i], w[i].astype(float))[0] for i in (~late, late))
    return {"matches": len(data), "slope": round(b, 3), "z": round(z, 2), "before": round(before, 3), "after": round(after, 3),
            "passed": bool(z >= GATE_Z and before > 0 and after > 0)}


def state_pace(shots: dict, incidents: dict, results: dict) -> dict:
    """Real shots in each state against the team's own mean in the same minutes. Matches with a red card are left out."""
    own, pace = defaultdict(list), np.zeros(96)
    for key, r in results.items():
        for home in (True, False) if len(shots.get(key, [])) >= MIN_MATCH_SHOTS else ():
            mine = [minute(s) for s in shots[key] if s["isHome"] is home and s["situation"] != "penalty"]
            own[r["home_team_key" if home else "away_team_key"], home].append(len(mine))
            pace += np.bincount(mine, minlength=96)
    pace /= pace.sum()
    seen = defaultdict(lambda: ([], []))
    for key, r in results.items():
        if len(shots.get(key, [])) < MIN_MATCH_SHOTS or key not in incidents:
            continue
        goals = goals_of(incidents[key])
        if any(i.get("incidentClass") in ("red", "yellowRed") for i in incidents[key]) or len(goals) != (r["home_score"] or 0) + (r["away_score"] or 0):
            continue
        for home in (True, False):
            past = own[r["home_team_key" if home else "away_team_key"], home]
            if len(past) < 5:
                continue
            mine = np.bincount([minute(s) for s in shots[key] if s["isHome"] is home and s["situation"] != "penalty"], minlength=96)
            lead = np.array([sum(1 if h is home else -1 for t, h in goals if t < m) for m in range(96)])
            for name, window in (("leading2", lead >= 2), ("leading", lead == 1), ("level", lead == 0), ("trailing", lead == -1), ("trailing2", lead <= -2)):
                if window.any():
                    seen[name][0].append(mine[window].sum())
                    seen[name][1].append(pace[window].sum() * np.mean(past))
    out = {}
    for name, (real, expected) in seen.items():
        real, expected = np.array(real), np.array(expected)
        ratio = real.sum() / expected.sum()
        out[name] = {"ratio": round(float(ratio), 3), "error": round(float(np.sqrt(((real - ratio * expected) ** 2).sum()) / expected.sum()), 3), "matches": len(real)}
    return out


def logistic(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    x, w = np.column_stack([np.ones(len(x)), x]), np.zeros(x.shape[1] + 1)
    for _ in range(30):
        p = 1 / (1 + np.exp(-x @ w))
        w += np.linalg.solve(x.T @ (x * (p * (1 - p))[:, None]) + 1e-6 * np.eye(len(w)), x.T @ (y - p))
    return w


def streaks(shots: dict, results: dict) -> dict:
    """Chance of a shot in the next team match, a missed match counts as none. Fitted before the split, checked after.

    Gate for using more than the share of matches: lower log loss after the split with z >= 3.
    """
    teams = defaultdict(list)
    for key, r in results.items():
        for home in (True, False) if len(shots.get(key, [])) >= MIN_MATCH_SHOTS else ():
            teams[r["home_team_key" if home else "away_team_key"]].append((r["start_time"], key, home))
    out = {}
    for name, keep in (("shot", lambda s: True), ("onTarget", lambda s: s["shotType"] in ON_TARGET)):
        data = []
        for matches in teams.values():
            history, taken = defaultdict(list), defaultdict(list)
            for i, (start, key, home) in enumerate(sorted(matches)):
                own = [s for s in shots[key] if s["isHome"] is home and (s.get("player") or {}).get("id")]
                hit, shot = Counter(s["player"]["id"] for s in own if keep(s)), Counter(s["player"]["id"] for s in own)
                for player in {*history, *shot}:
                    if i >= 10 and any(taken[player][-3:]):
                        missing = [0] * max(0, 10 - len(history[player]))
                        past, tries = missing + history[player][-10:], missing + taken[player][-10:]
                        data.append((sum(v > 0 for v in past) / 10, np.log1p(np.mean(past)), sum(v > 0 for v in tries[-3:]) / 3, np.log1p(np.mean(tries)),
                                     hit[player] > 0, start >= SPLIT))
                for player in {*history, *shot}:
                    history[player].append(hit[player])
                    taken[player].append(shot[player])
        table = np.array(data, float)
        x, y, late = table[:, :4], table[:, 4], table[:, 5] > 0
        columns = {"share": [0], "shareAndVolume": [0, 1, 2] if name == "shot" else [0, 1, 2, 3]}
        chance, losses = {}, {}
        for rule, use in columns.items():
            w = logistic(x[~late][:, use], y[~late])
            chance[rule] = 1 / (1 + np.exp(-(w[0] + x[late][:, use] @ w[1:])))
            losses[rule] = -np.where(y[late] > 0, np.log(chance[rule]), np.log(1 - chance[rule]))
        gain, best = losses["share"] - losses["shareAndVolume"], chance["shareAndVolume"]
        bands = [{"forecast": round(float(best[i].mean()), 3), "real": round(float(y[late][i].mean()), 3), "players": int(i.sum())}
                 for low in np.arange(0, 1, 0.1) for i in [(best >= low) & (best < low + 0.1)] if i.sum() >= 40]
        out[name] = {"fitted": int((~late).sum()), "tested": int(late.sum()), "logLoss": {k: round(float(v.mean()), 4) for k, v in losses.items()},
                     "z": round(float(gain.mean() / gain.std() * np.sqrt(len(gain))), 2), "checked": bands,
                     "allMatches": [round(float(v), 3) for v in logistic(x[:, columns["shareAndVolume"]], y)]}
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    shots, incidents, results, stats = load(get_database(V2Config.from_env(ROOT)))
    for r in results.values():
        r["start_time"] = r["start_time"].replace(tzinfo=UTC) if r["start_time"].tzinfo is None else r["start_time"]
    rows = defaultdict(list)
    for key, r in results.items():
        if len(shots.get(key, [])) < MIN_MATCH_SHOTS:
            continue
        goals = goals_of(incidents.get(key, []))
        for home in (True, False):
            for name, (counted, base) in candidates(shots[key], home, goals, key in incidents, stats[key]).items():
                for whose, team in (("for", home), ("against", not home)):
                    rows[f"{name}:{whose}"].append((r["league_key"], r["home_team_key" if team else "away_team_key"], r["start_time"], float(counted), float(base), home))
    habits = {name: lasting(data) for name, data in rows.items()}
    report = {"matches": sum(len(shots.get(k, [])) >= MIN_MATCH_SHOTS for k in results),
              "habits": dict(sorted(habits.items(), key=lambda x: -x[1].get("z", -9))),
              "statePace": state_pace(shots, incidents, results), "streaks": streaks(shots, results)}
    text = json.dumps(report, indent=1, ensure_ascii=False)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    print("\n".join(f"{'PASS' if v['passed'] else 'fail'} {k:32} {v}" for k, v in report["habits"].items()))
    print(json.dumps({"statePace": report["statePace"], "streaks": report["streaks"]}, indent=1))


if __name__ == "__main__":
    main()
