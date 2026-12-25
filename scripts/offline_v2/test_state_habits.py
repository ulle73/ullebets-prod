"""Does a team react to the score in its own way: more or fewer shots than its own level and the league's reaction say?

Read-only. A sharper version of the pace test in test_team_habits.py: there each state was compared with the team's pace in
the same match, here with its level in earlier matches times the league's reaction, by minute. Matches with a red card or
goals that do not add up to the result are left out.
Gate, set before the first run: a team's earlier deviation in a state must foretell its next one with z >= 3 and the same sign
before and after 2026-09-15. The first run asked for five earlier matches at the same venue, which left 56 to 228 rows, so
home and away were joined and the level is now the league's mean at the venue plus the team's gap. Gate unchanged. Also reported: how wide the raw team numbers spread, and how much of that chance alone gives.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import UTC
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_team_habits import GATE_Z, MIN_MATCH_SHOTS, SPLIT, goals_of, load, minute, slope  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

STATES = {"leading": lambda lead: lead > 0, "level": lambda lead: lead == 0, "trailing": lambda lead: lead < 0}
LEAST_MINUTES = 90  # earlier minutes in the state before a team is judged


def main() -> None:
    shots, incidents, results, _ = load(get_database(V2Config.from_env(ROOT)))
    rows, pace = [], np.zeros(96)
    for key, r in results.items():
        if len(shots.get(key, [])) < MIN_MATCH_SHOTS or key not in incidents:
            continue
        goals = goals_of(incidents[key])
        if any(i.get("incidentClass") in ("red", "yellowRed") for i in incidents[key]) or len(goals) != (r["home_score"] or 0) + (r["away_score"] or 0):
            continue
        start = r["start_time"] if r["start_time"].tzinfo else r["start_time"].replace(tzinfo=UTC)
        for home in (True, False):
            counts = np.bincount([minute(s) for s in shots[key] if s["isHome"] is home and s["situation"] != "penalty"], minlength=96)[:96]
            lead = np.array([sum(1 if h is home else -1 for t, h in goals if t < m) for m in range(96)])
            rows.append((r["league_key"], start, home, r["home_team_key" if home else "away_team_key"], r["away_team_key" if home else "home_team_key"], counts, lead))
            pace += counts
    pace /= pace.sum()
    rows.sort(key=lambda row: row[1])
    print(len(rows) // 2, "matches")
    for whose in ("for", "against"):
        league, gaps = defaultdict(lambda: [0.0, 0]), defaultdict(list)
        seen = {state: [] for state in STATES}
        for place, start, home, team, other, counts, lead in rows:
            name = team if whose == "for" else other
            usual = league[place, home]
            if len(gaps[name]) >= 5 and usual[1] >= 40:
                mean = usual[0] / usual[1] + sum(gaps[name]) / (len(gaps[name]) + (5 if whose == "for" else 14))
                # Against: the lead is still that of the shooting team, so the state is turned below.
                for state, test in STATES.items():
                    window = test(lead if whose == "for" else -lead)
                    if window.any():
                        seen[state].append((name, start, counts[window].sum(), mean * pace[window].sum(), window.sum()))
            if usual[1]:
                gaps[name].append(counts.sum() - usual[0] / usual[1])
            usual[0] += counts.sum()
            usual[1] += 1
        for state, data in seen.items():
            early = [d for d in data if d[1] < SPLIT]
            factor = sum(d[2] for d in early) / sum(d[3] for d in early)
            past, pairs = defaultdict(lambda: [0.0, 0.0, 0]), []
            for name, start, real, expected, minutes in data:
                p = past[name]
                if p[2] >= LEAST_MINUTES:
                    pairs.append((p[0] / p[1], (real - factor * expected) / expected, expected, start >= SPLIT))
                p[0] += real - factor * expected
                p[1] += expected
                p[2] += minutes
            x, y, w, late = (np.array(c, float) for c in zip(*pairs))
            late = late > 0
            b, z = slope(x, y, w)
            before, after = (slope(x[i], y[i], w[i])[0] for i in (~late, late))
            ratio = np.array([p[0] / p[1] for p in past.values() if p[2] >= LEAST_MINUTES])
            # Counts of shots vary at least as much as Poisson, so this is the least that luck alone gives.
            luck = np.sqrt(np.mean([factor / p[1] for p in past.values() if p[2] >= LEAST_MINUTES]))
            print(f"{'PASS' if z >= GATE_Z and before > 0 and after > 0 else 'fail'} {whose:7} {state:8} league {factor:.2f} | n {len(pairs)}, slope {b:+.3f}, z {z:+.2f}, before {before:+.3f}, after {after:+.3f}"
                  f" | teams spread {ratio.std():.3f}, luck alone gives at least {luck:.3f}")
    compare(rows)


def compare(rows: list[tuple]) -> None:
    """What to show for a team in a state: its own shots per minute there, or its level times the league's pace there.

    All from earlier matches. Gate, set before the first run, on matches from 2026-09-15: the product must have a lower
    Poisson loss than both the team's own number and the league's pace, with z >= 3 against each.
    """
    totals = lambda: defaultdict(lambda: [0.0, 0.0])
    league, own, usual, gaps = totals(), totals(), totals(), defaultdict(list)
    loss = {"own": [], "league": []}
    fifths = []
    for place, start, home, team, _, counts, lead in rows:
        level = usual[place, home]
        ready = len(gaps[team]) >= 5 and level[1] >= 40
        strength = 1 + sum(gaps[team]) / (len(gaps[team]) + 5) / (level[0] / level[1]) if ready else None
        gain = {"own": 0.0, "league": 0.0}
        judged = False
        for state, test in STATES.items():
            window = test(lead)
            shots, minutes = float(counts[window].sum()), float(window.sum())
            if not minutes:
                continue
            everyone, mine = league[place, home, state], own[team, home, state]
            if ready and start >= SPLIT and everyone[1] >= 500 and mine[1] >= 30:
                pace = everyone[0] / everyone[1]
                real = lambda rate: shots * np.log(max(rate, .02) * minutes) - max(rate, .02) * minutes
                best = real(pace * strength)
                gain["own"] += best - real(mine[0] / mine[1])
                gain["league"] += best - real(pace)
                fifths.append((pace * strength * minutes, shots))
                judged = True
            for total in (everyone, mine):
                total[0] += shots
                total[1] += minutes
        if judged:
            for name, value in gain.items():
                loss[name].append(value)
        if level[1]:
            gaps[team].append(counts.sum() - level[0] / level[1])
        level[0] += counts.sum()
        level[1] += 1
    scores = {name: np.mean(x) / np.std(x) * np.sqrt(len(x)) for name, x in loss.items()}
    print(f"{'PASS' if min(scores.values()) >= GATE_Z else 'fail'} level times league pace: {len(loss['own'])} later team matches, z {scores['own']:.2f} against the team's own number, {scores['league']:.2f} against the league")
    table = np.array(sorted(fifths))
    print("  forecast / real shots in a state, fifths: " + ", ".join(f"{part[:, 0].mean():.2f} / {part[:, 1].mean():.2f}" for part in np.array_split(table, 5)))
    print(compare_opponent(rows))


def compare_opponent(rows: list[tuple]) -> str:
    """Does the opponent's habit of allowing shots add to the team's level times the league's pace?

    Gate, set before the first run, on matches from 2026-09-15: lower Poisson loss than without the opponent, z >= 3.
    """
    league, usual = defaultdict(lambda: [0.0, 0.0]), defaultdict(lambda: [0.0, 0.0])
    gaps, allowed, gains, pairs = defaultdict(list), defaultdict(list), [], []
    pull = lambda values, trust: sum(values) / (len(values) + trust)
    for place, start, home, team, other, counts, lead in rows:
        level = usual[place, home]
        mean = level[0] / level[1] if level[1] else 0.0
        ready = len(gaps[team]) >= 5 and len(allowed[other]) >= 5 and level[1] >= 40 and start >= SPLIT
        gain, judged = 0.0, False
        for state, test in STATES.items():
            window = test(lead)
            shots, minutes = float(counts[window].sum()), float(window.sum())
            everyone = league[place, home, state]
            if minutes and ready and everyone[1] >= 500:
                alone = everyone[0] / everyone[1] * minutes * max(.2, 1 + pull(gaps[team], 5) / mean)
                both = alone * max(.2, 1 + pull(allowed[other], 14) / mean)
                gain += shots * np.log(both / alone) - (both - alone)
                pairs.append((both, shots))
                judged = True
            everyone[0] += shots
            everyone[1] += minutes
        if judged:
            gains.append(gain)
        if level[1]:
            gaps[team].append(counts.sum() - mean)
            allowed[other].append(counts.sum() - mean)
        level[0] += counts.sum()
        level[1] += 1
    z = np.mean(gains) / np.std(gains) * np.sqrt(len(gains))
    table = np.array(sorted(pairs))
    return (f"{'PASS' if z >= GATE_Z else 'fail'} with the opponent: {len(gains)} later team matches, z {z:.2f} against without; forecast / real, fifths: "
            + ", ".join(f"{part[:, 0].mean():.2f} / {part[:, 1].mean():.2f}" for part in np.array_split(table, 5)))


if __name__ == "__main__":
    main()
