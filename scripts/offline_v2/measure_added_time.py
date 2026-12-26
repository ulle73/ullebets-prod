"""Added time, penalties and substitutes. Read only.

Matches whose goal events add up to the result. Added time is the length the source announces for each half. The score is the one after the
goals up to minute 90, added time not counted. Matches are drawn again as whole matches, and split at 2026-09-15.

Rules, written before the first run:
  league    a league is shown if it has 60 matches or more. Mean added time per half, and the share with a goal in added time.
  chase     "more is added when the home team chases": one goal between the teams at 90, home behind minus home ahead, in minutes, league means
            taken away. True if the 95 % interval is above 0 and both periods are above 0. False if the interval is wholly below 0.25. Else no verdict.
  close     "close matches get more": level or one goal, minus two or more. Same rule.
  forecast  added time in the second half from what happened in minutes 46-90 (goals, cards, substitution stops, substitutions for injury, VAR
            checks, two or more goals between the teams). Least squares on matches before the split, league means from before it. Used on the site
            only if the squared error on later matches beats the league mean with z >= 3 and every fifth is within 0.35 minutes.
  penalty   share scored, and penalties per match. Shown if both periods are within 5 points and 0.05 per match of each other.
  awarded   "a team that got many penalties gets more": later matches where the team has 10 or more earlier ones, top third by penalties per match
            against bottom third. True if the interval of the ratio is above 1, false if wholly below 1.25, else no verdict.
  subs      "substitutes shoot more": shots by players who came on against their share of the outfield players on the pitch, minute by minute.
            True if the interval of seen / expected is above 1 in all and above 1 in both periods. The same for goals.
Usage: python scripts/offline_v2/measure_added_time.py
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from measure_beliefs import RED  # noqa: E402
from measure_state_quality import SPLIT, ratio  # noqa: E402
from test_team_habits import goals_of, load, minute  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

FEATURES = ("goals", "cards", "stops", "injuries", "var", "decided")


def gap(one: list, two: list) -> str:
    """Difference of two means of (late, value) with a 95 % interval, and the same before and after the split."""
    rng, a, b = np.random.default_rng(1), np.array(one, float), np.array(two, float)
    draws = [a[rng.integers(0, len(a), len(a)), 1].mean() - b[rng.integers(0, len(b), len(b)), 1].mean() for _ in range(2000)]
    parts = [a[a[:, 0] == p, 1].mean() - b[b[:, 0] == p, 1].mean() for p in (0, 1)]
    low, high = np.percentile(draws, [2.5, 97.5])
    return f"{a[:, 1].mean() - b[:, 1].mean():+.2f} [{low:+.2f}, {high:+.2f}], before {parts[0]:+.2f}, after {parts[1]:+.2f}, matches {len(a)} and {len(b)}"


def seen(name: str, rows: list[tuple]) -> None:
    t = np.array(rows, float)
    r = ratio(t[:, 2], t[:, 3], np.unique(t[:, 0], return_inverse=True)[1])
    part = [t[t[:, 1] == p, 2].sum() / t[t[:, 1] == p, 3].sum() for p in (0, 1)]
    print(f"{name}: {r[0]:.3f} [{r[1]:.3f}, {r[2]:.3f}], before {part[0]:.3f}, after {part[1]:.3f}, seen {t[:, 2].sum():.0f}")


def main() -> None:
    shots, incidents, results, _ = load(get_database(V2Config.from_env(ROOT)))
    rows = []
    for key, r in sorted(results.items(), key=lambda item: str(item[1]["start_time"])):
        events = incidents.get(key, [])
        goals = goals_of(events)
        if not events or (sum(h for _, h in goals), sum(not h for _, h in goals)) != (r.get("home_score"), r.get("away_score")):
            continue
        length = {e["time"]: e["length"] for e in events if e.get("incidentType") == "injuryTime" and e.get("length")}
        extra = [e for e in events if e.get("incidentType") == "goal" and isinstance(e.get("isHome"), bool) and e.get("addedTime")]
        in_time = [h for e in events if e.get("incidentType") == "goal" and isinstance(h := e.get("isHome"), bool) and not (e["time"] >= 90 and e.get("addedTime"))]
        second = [e for e in events if 46 <= (e.get("time") or 0) <= 90 and not e.get("addedTime")]
        kinds = Counter(e.get("incidentType") for e in second)
        subs = [e for e in second if e.get("incidentType") == "substitution"]
        margin = sum(1 if h else -1 for h in in_time)
        rows.append({"key": key, "r": r, "late": str(r["start_time"])[:10] >= SPLIT, "events": events, "first": length.get(45), "second": length.get(90),
                     "goal45": any(e["time"] == 45 for e in extra), "goal90": sum(e["time"] >= 90 for e in extra), "margin": margin, "goals": len(goals),
                     "x": [kinds["goal"], kinds["card"], len({(e["time"], e.get("isHome")) for e in subs}), sum(bool(e.get("injury")) for e in subs), kinds["varDecision"], abs(margin) >= 2]})
    print(len(rows), "matches, with both added times", sum(1 for g in rows if g["first"] and g["second"]), "later", sum(g["late"] for g in rows))

    timed, leagues = [g for g in rows if g["first"] and g["second"]], defaultdict(list)
    for g in timed:
        leagues[g["r"]["league_key"]].append(g)
    leagues["all"] = timed
    mean = lambda games, name: np.mean([float(g[name]) for g in games]) if games else float("nan")
    for league, games in sorted(leagues.items()):
        early, late = [g for g in games if not g["late"]], [g for g in games if g["late"]]
        print(f"{league}: {len(games)} matches, first {mean(games, 'first'):.2f} ({mean(early, 'first'):.2f}, {mean(late, 'first'):.2f}), "
              f"second {mean(games, 'second'):.2f} ({mean(early, 'second'):.2f}, {mean(late, 'second'):.2f}), "
              f"goal after 90 in {100 * np.mean([g['goal90'] > 0 for g in games]):.1f} % ({100 * np.mean([g['goal90'] > 0 for g in early]):.1f}, {100 * np.mean([g['goal90'] > 0 for g in late]):.1f}), "
              f"in added time before the break {100 * mean(games, 'goal45'):.1f} %, second half 7 minutes or more {100 * np.mean([g['second'] >= 7 for g in games]):.0f} %")
    print("share of all goals after 90:", round(100 * sum(g["goal90"] for g in timed) / sum(g["goals"] for g in timed), 1))

    base = {league: mean(games, "second") for league, games in leagues.items()}
    value = lambda games: [(g["late"], g["second"] - base[g["r"]["league_key"]]) for g in games]
    print("chase: home one behind minus one ahead", gap(value([g for g in timed if g["margin"] == -1]), value([g for g in timed if g["margin"] == 1])))
    print("close: level or one goal minus two or more", gap(value([g for g in timed if abs(g["margin"]) < 2]), value([g for g in timed if abs(g["margin"]) >= 2])))

    train, test = [g for g in timed if not g["late"]], [g for g in timed if g["late"]]
    was = {league: mean([g for g in games if not g["late"]], "second") for league, games in leagues.items()}
    test = [g for g in test if was[g["r"]["league_key"]] == was[g["r"]["league_key"]]]
    middle = np.mean([g["x"] for g in train], axis=0)
    design = lambda games: np.array([g["x"] for g in games], float) - middle
    own = lambda games: np.array([was[g["r"]["league_key"]] for g in games])
    y = lambda games: np.array([g["second"] for g in games], float)
    weight = np.linalg.lstsq(design(train), y(train) - own(train), rcond=None)[0]
    forecast = own(test) + design(test) @ weight
    better = (y(test) - own(test)) ** 2 - (y(test) - forecast) ** 2
    print("forecast weights", dict(zip(FEATURES, weight.round(2))), "means", dict(zip(FEATURES, middle.round(2))))
    print(f"forecast: {len(test)} later matches, error {np.sqrt(np.mean((y(test) - own(test)) ** 2)):.2f} to {np.sqrt(np.mean((y(test) - forecast) ** 2)):.2f}, z {better.mean() / better.std() * len(better) ** .5:.2f}, fifths",
          [(round(float(forecast[i].mean()), 2), round(float(y(test)[i].mean()), 2)) for i in np.array_split(np.argsort(forecast), 5)])

    got = [[(e["isHome"], e.get("incidentType") == "goal") for e in g["events"] if isinstance(e.get("isHome"), bool) and (
        (e.get("incidentType") == "goal" and e.get("incidentClass") == "penalty") or (e.get("incidentType") == "inGamePenalty" and e.get("incidentClass") == "missed"))] for g in rows]
    for name, pick in (("all", (0, 1)), ("before", (0,)), ("after", (1,))):
        some = [p for g, p in zip(rows, got) if g["late"] in pick]
        flat = [s for p in some for _, s in p]
        print(f"penalties {name}: {len(flat)} in {len(some)} matches, {len(flat) / len(some):.3f} per match, scored {100 * np.mean(flat):.1f} %, a penalty in {100 * np.mean([bool(p) for p in some]):.1f} % of the matches")
    history, later = defaultdict(list), []
    for number, (g, p) in enumerate(zip(rows, got)):
        for home, team in ((True, g["r"]["home_team_key"]), (False, g["r"]["away_team_key"])):
            if g["late"] and len(history[team]) >= 10:
                later.append((np.mean(history[team]), sum(h is home for h, _ in p)))
        for home, team in ((True, g["r"]["home_team_key"]), (False, g["r"]["away_team_key"])):
            history[team].append(sum(h is home for h, _ in p))
    later.sort(key=lambda row: row[0])
    third, rng = len(later) // 3, np.random.default_rng(1)
    low, high = np.array([n for _, n in later[:third]]), np.array([n for _, n in later[-third:]])
    draws = [high[rng.integers(0, third, third)].mean() / max(low[rng.integers(0, third, third)].mean(), 1e-9) for _ in range(2000)]
    print(f"awarded: top third had {np.mean([p for p, _ in later[-third:]]):.3f} a match and got {high.mean():.3f}, bottom had {np.mean([p for p, _ in later[:third]]):.3f} and got {low.mean():.3f}, "
          f"ratio {high.mean() / low.mean():.2f} [{np.percentile(draws, 2.5):.2f}, {np.percentile(draws, 97.5):.2f}], {third} team matches each")

    shot_rows, goal_rows = [], []
    for number, g in enumerate(rows):
        events, own_shots = g["events"], [s for s in shots.get(g["key"], []) if s.get("situation") != "penalty" and (s.get("player") or {}).get("id") and isinstance(s.get("isHome"), bool)]
        if len(own_shots) < 8 or any(e.get("incidentType") == "card" and e.get("incidentClass") in RED for e in events):
            continue
        came = {(e["playerIn"]["id"], e["isHome"]): e["time"] for e in events if e.get("incidentType") == "substitution" and (e.get("playerIn") or {}).get("id") and isinstance(e.get("isHome"), bool)}
        gone = [(e["playerOut"]["id"], e["isHome"], e["time"]) for e in events if e.get("incidentType") == "substitution" and (e.get("playerOut") or {}).get("id")]
        count = [0, 0.0, 0, 0.0]
        for s in own_shots:
            at, home = minute(s), s["isHome"]
            on = sum(1 for (player, side), t in came.items() if side is home and t < at and not any(p == player and out < at for p, _, out in gone))
            mine = came.get((s["player"]["id"], home), 999) <= at
            count[0] += mine
            count[1] += min(on, 10) / 10
            if s.get("shotType") == "goal":
                count[2] += mine
                count[3] += min(on, 10) / 10
        shot_rows.append((number, g["late"], count[0], count[1]))
        goal_rows.append((number, g["late"], count[2], count[3]))
    print(len(shot_rows), "matches with shot maps and no red card")
    seen("substitutes' shots", shot_rows)
    seen("substitutes' goals", goal_rows)
    print("share of all goals by substitutes", round(100 * sum(r[2] for r in goal_rows) / sum(sum(s.get("shotType") == "goal" and s.get("situation") != "penalty" for s in shots[g["key"]]) for i, g in enumerate(rows) if i in {int(r[0]) for r in goal_rows}), 1), "%")


if __name__ == "__main__":
    main()
