"""Does the half-time score say how much each team does after the break? Read-only.

Second-half count = the league's mean at the venue x what the team does x what the opponent allows, from earlier matches only.
Then the same times one number per half-time lead (two up, one up, level, one down, two down), learned before 2026-09-15.
Gate per statistic, set before the first run, on matches from 2026-09-15: lower Poisson loss with the half-time score than
without, z >= 3 by match, at least 300 matches. Eight statistics are tried. Matches with a red card in either half are left
out, which is known only afterwards, so what is shown must say that it does not hold after a red card.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import UTC
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_team_habits import GATE_Z, SPLIT  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

STATS = ("cornerKicks", "totalShots", "shotsOnGoal", "fouls", "yellowCards", "offsides", "goalKicks", "throwIns")
LEADS = (2, 1, 0, -1, -2)
LEAST, TRUST = 300, 10


def half_time(database) -> dict[str, tuple[int, int]]:
    """Half-time score from the incidents, otherwise from the stored result when its halves add up to the final score."""
    found = {}
    for row in database.raw_incidents.find({}, {"_id": 0, "match_key": 1, "payload": 1}, batch_size=100):
        payload = row.get("payload")
        for i in (payload.get("incidents") or [] if isinstance(payload, dict) else payload or []):
            if i.get("incidentType") == "period" and i.get("text") == "HT" and None not in (i.get("homeScore"), i.get("awayScore")):
                found[row["match_key"]] = (i["homeScore"], i["awayScore"])
    for row in database.raw_results.find({}, {"_id": 0, "match_key": 1, "payload": 1}, batch_size=100):
        event = row.get("payload") or {}
        event = event.get("event", event)
        home, away = event.get("homeScore") or {}, event.get("awayScore") or {}
        if row["match_key"] in found or not isinstance(home, dict) or not isinstance(away, dict):
            continue
        halves = [home.get("period1"), home.get("period2"), away.get("period1"), away.get("period2")]
        if None not in halves and halves[0] + halves[1] == home.get("normaltime", home.get("current")) and halves[2] + halves[3] == away.get("normaltime", away.get("current")):
            found[row["match_key"]] = (halves[0], halves[2])
    return found


def load(database) -> list[dict]:
    results = {r["match_key"]: r for r in database.match_results_canonical.find({}, {"_id": 0}) if r.get("home_team_key") and r.get("start_time")}
    counts: dict = defaultdict(dict)
    for r in database.match_stats_canonical.find({"scope": {"$in": ["home", "away"]}, "period": {"$in": ["1ST", "2ND"]}, "stat_key": {"$in": [*STATS, "redCards"]}},
                                                 {"_id": 0, "match_key": 1, "stat_key": 1, "period": 1, "scope": 1, "actual_value": 1}):
        if r["actual_value"] is not None:
            counts[r["match_key"]][r["stat_key"], r["period"], r["scope"]] = float(r["actual_value"])
    score = half_time(database)
    out = []
    for key, r in results.items():
        if key in score and key in counts and not any(k[0] == "redCards" and v for k, v in counts[key].items()):
            start = r["start_time"] if r["start_time"].tzinfo else r["start_time"].replace(tzinfo=UTC)
            out.append({"key": key, "league": r["league_key"], "start": start, "teams": (r["home_team_key"], r["away_team_key"]),
                        "lead": score[key][0] - score[key][1], "counts": counts[key]})
    return sorted(out, key=lambda m: m["start"])


def rows_of(matches: list[dict], stat: str) -> list[tuple]:
    """(match, late, lead, expected without the score, real) for each team with enough earlier matches."""
    mean, does, allows = defaultdict(lambda: [0.0, 0]), defaultdict(lambda: [0.0, 0.0]), defaultdict(lambda: [0.0, 0.0])
    out = []
    for m in matches:
        values = [m["counts"].get((stat, "2ND", side)) for side in ("home", "away")]
        # The source leaves out offsides and cards when neither team had any.
        if values == [None, None] and stat in ("yellowCards", "offsides") and ("fouls", "2ND", "home") in m["counts"]:
            values = [0.0, 0.0]
        if None in values:
            continue
        for i, real in enumerate(values):
            own, other, level = m["teams"][i], m["teams"][1 - i], mean[m["league"], i]
            usual = level[0] / level[1] if level[1] else 0.0
            if level[1] >= 20 and usual and does[own][1] >= 5 * usual * .5 and allows[other][1] >= 5 * usual * .5:
                pull = lambda t: (t[0] + TRUST * usual) / (t[1] + TRUST * usual)
                out.append((m["key"], m["start"] >= SPLIT, float(np.clip(m["lead"] * (1 if i == 0 else -1), -2, 2)), usual * pull(does[own]) * pull(allows[other]), real))
            if usual:
                for total in (does[own], allows[other]):
                    total[0] += real
                    total[1] += usual
        for i, real in enumerate(values):
            mean[m["league"], i][0] += real
            mean[m["league"], i][1] += 1
    return out


def factors(rows: list[tuple]) -> dict[int, float]:
    return {lead: sum(r[4] for r in rows if r[2] == lead) / sum(r[3] for r in rows if r[2] == lead) for lead in LEADS}


def main() -> None:
    matches = load(get_database(V2Config.from_env(ROOT)))
    print(len(matches), "matches without a red card and with a half-time score")
    for stat in STATS:
        rows = rows_of(matches, stat)
        early, late = [r for r in rows if not r[1]], [r for r in rows if r[1]]
        learned = factors(early)
        # The plain forecast gets the overall level right too, so that only the score is tested.
        level = sum(r[4] for r in early) / sum(r[3] for r in early)
        gain: dict = defaultdict(float)
        for key, _, lead, expected, real in late:
            with_score, without = expected * learned[lead], expected * level
            gain[key] += real * np.log(with_score / without) - (with_score - without)
        g = np.array(list(gain.values()))
        z = g.mean() / g.std() * np.sqrt(len(g))
        show = lambda f: " ".join(f"{f[lead]:.2f}" for lead in LEADS)
        pairs = np.array(sorted((r[3] * learned[r[2]], r[4]) for r in late))
        print(f"{'PASS' if z >= GATE_Z and len(g) >= LEAST else 'fail'} {stat:12} z {z:+.2f}, {len(g)} later matches | leads by 2, 1, 0, -1, -2: before {show(learned)}, after {show(factors(late))}, all {show(factors(rows))}")
        print("     forecast / real, fifths: " + ", ".join(f"{p[:, 0].mean():.2f} / {p[:, 1].mean():.2f}" for p in np.array_split(pairs, 5)))


if __name__ == "__main__":
    main()
