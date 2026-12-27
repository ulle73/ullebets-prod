"""Does the opponent say anything about a player, or about which positions get the shots? Read only.

Written before the only run. The site shows what a player usually does. It has nothing on whether tonight's opponent changes it.
  Halves   fitted on matches before 2026-09-15, every number under TEST comes from matches after it. History is the last ten matches, at least five.
  League   every team number is set against the league's mean over its latest 100 team matches, so a league with many fouls is not taken for a team.
  Test 1   POSITION: the shots a team gives away to defenders, midfielders and forwards. A Poisson rule on what the opponent's own defenders (and so on)
           usually shoot and on how many shots the team gives away in all, against the same rule with what the team gives away to that very position.
  Test 2   PLAYER, over 0.5 and 1.5: the rule that passed in test_player_fouls.py (position, minutes, own count) against the same rule with the opponent:
             fouls    how often the opponent is fouled        fouled   how much the opponent fouls
             tackles  how often the opponent is tackled       shots    how many shots the opponent gives away
           Lines between 3 and 97 % only.
  Gate     z >= 3 with the match as the unit, the sign the football says (more gives more), and for test 2 at most 3 points off in every fifth.
  Size     what the change is worth for a player who meets the top fifth of opponents against the bottom fifth. Shown only for what passes.
  Test 3   added after the lines above had been seen, before its own run: the two lines that passed (fouls and fouled over 1.5) with the opponent as the
           match page has it, that is nextCounts in teamprofiles/habits.py: the season's gap to the league at the venue, pulled toward the league.
           Same rule, halves and gate. The weights printed are the ones the page may use, and only for a line that passes.
  Test 4   added when a player with 36 minutes a match got 25 % on the page, before its own run: the same chances by the mean of the last ten matches'
           minutes. A group more than 3 points off gets no chance on the page.
  Test 5   added when the statistics page got a list with the highest chances first, before its own run: the later matches in blocks of 63 in time order,
           about a week, and the 40 highest chances in each, which is what the first page of the list shows. The list keeps the chance if the forecast is
           at most 4 points above what happened (600 rows give 2 points of chance). The ten highest are printed but decide nothing: too few.
Usage: python scripts/offline_v2/test_player_meeting.py
"""
from __future__ import annotations

import sys
from collections import defaultdict, deque
from datetime import UTC
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_match_counts import rows_for  # noqa: E402
from test_player_fouls import by_match, fifths, loss, rule  # noqa: E402
from test_team_habits import SPLIT, logistic  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

FIELDS = {"fouls": ("fouls",), "fouled": ("wasFouled",), "tackles": ("totalTackle",), "shots": ("onTargetScoringAttempt", "shotOffTarget", "blockedScoringAttempt")}
# What a player does -> what the opponent's OPPONENTS usually do, which is what the opponent lets happen.
COUNTS = tuple(FIELDS)
POSITIONS = ("D", "M", "F")


def poisson(x: np.ndarray, y: np.ndarray):
    """Poisson regression by Newton steps."""
    x1 = np.column_stack([np.ones(len(x)), x])
    w = np.r_[np.log(y.mean()), np.zeros(x.shape[1])]
    for _ in range(50):
        mu = np.exp(x1 @ w)
        step = np.linalg.solve((x1 * mu[:, None]).T @ x1 + 1e-9 * np.eye(len(w)), x1.T @ (y - mu))
        w = w + step
        if np.abs(step).max() < 1e-10:
            break
    return w, lambda q: np.exp(w[0] + q @ w[1:])


def page_ease(database) -> dict:
    """(match, side) -> log of what the page expects over the league: fouls a player's team makes against this opponent, and fouls the opponent makes."""
    counts: dict = defaultdict(dict)
    for r in database.match_stats_canonical.find({"stat_key": "fouls", "period": "ALL", "scope": {"$in": ["home", "away"]}}, {"_id": 0, "match_key": 1, "scope": 1, "actual_value": 1}):
        if r["actual_value"] is not None:
            counts[r["match_key"]]["fouls", r["scope"]] = float(r["actual_value"])
    matches = sorted(({"key": r["match_key"], "league": r["league_key"], "home": r["home_team_key"], "away": r["away_team_key"],
                       "start": r["start_time"].replace(tzinfo=r["start_time"].tzinfo or UTC), **counts[r["match_key"]]}
                      for r in database.match_results_canonical.find({}, {"_id": 0, "match_key": 1, "league_key": 1, "home_team_key": 1, "away_team_key": 1, "start_time": 1})
                      if r.get("start_time") and r.get("home_team_key") and len(counts.get(r["match_key"], {})) == 2), key=lambda m: m["start"])
    out = {}
    both = rows_for(matches, "fouls").reshape(-1, 2, 6)
    for pair in both:
        for i, side in enumerate(("home", "away")):
            (_, _, mean, _, drawn, _), (_, _, theirs, own, _, _) = pair[i], pair[1 - i]
            out[matches[int(pair[0][0])]["key"], side] = (np.log(max(0.2, mean + drawn) / mean), np.log(max(0.2, theirs + own) / theirs))
    return out


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    wanted = ("player_id", "position", "statistics.minutesPlayed", *(f"statistics.{f}" for fs in FIELDS.values() for f in fs))
    documents = sorted(database.raw_player_stats.find({}, {"_id": 0, "match_key": 1, "start_time": 1, "league_key": 1, "home_team_key": 1, "away_team_key": 1,
                                                           **{f"{s}.{f}": 1 for s in ("home", "away") for f in wanted}}), key=lambda r: (r["start_time"], r["match_key"]))
    given: dict = defaultdict(lambda: deque(maxlen=10))  # team -> what its opponents did against it: four counts, then shots by position
    own: dict = defaultdict(lambda: deque(maxlen=10))  # team -> its own shots by position
    league: dict = defaultdict(lambda: deque(maxlen=100))
    players: dict = defaultdict(list)
    teams, rows, where = [], [], []
    for match, r in enumerate(documents):
        late, after = r["start_time"] >= SPLIT, []
        for side, other in (("home", "away"), ("away", "home")):
            team, opponent = r[f"{side}_team_key"], r[f"{other}_team_key"]
            did = np.zeros(7)
            usual, let = np.array(own[team], float), np.array(given[opponent], float)
            known = len(let) >= 5 and len(league[r["league_key"]]) >= 40
            mean = np.array(league[r["league_key"]], float).mean(0) if known else None
            ease = np.log((let.mean(0) + 1e-3) / (mean + 1e-3)) if known else None
            for p in r.get(side) or []:
                s = p.get("statistics") or {}
                if not (minutes := int(s.get("minutesPlayed") or 0)):
                    continue
                now = [sum(int(s.get(f) or 0) for f in fields) for fields in FIELDS.values()]
                did[:4] += now
                if p.get("position") in POSITIONS:
                    did[4 + POSITIONS.index(p["position"])] += now[3]
                past = players[team, p["player_id"]]
                if len(past) >= 5 and known:
                    where.append((r["match_key"], side))
                    ten = np.array(past[-10:], float)
                    rows.append((match, late, *(p.get("position") == q for q in POSITIONS), np.log1p(ten[:, 0].mean()), (ten[-3:, 0] >= 60).mean(),
                                 *np.log1p(ten[:, 1:].mean(0)), *ease[:4], *now))
                past.append((minutes, *now))
            if known and len(usual) >= 5:
                teams.append((match, late, *np.log(usual.mean(0) + 0.1), ease[3], *np.log((let.mean(0)[4:] + 0.1) / (mean[4:] + 0.1)), *did[4:]))
            after.append((team, opponent, did))
        for team, opponent, did in after:
            own[team].append(did[4:])
            given[opponent].append(did)
            league[r["league_key"]].append(did)
    t, late = np.array(teams, float), np.array(teams, float)[:, 1] > 0
    print("matches", len(documents), "| teams in a match", len(t), "| fitted on", int((~late).sum()), "| checked on", int(late.sum()))
    print("\nTEST 1 shots given away to | per match | weight | z | verdict")
    for i, name in enumerate(POSITIONS):
        y = t[:, 9 + i]
        plain, full = [2 + i, 5], [2 + i, 5, 6 + i]
        (_, a), (w, b) = poisson(t[~late][:, plain], y[~late]), poisson(t[~late][:, full], y[~late])
        m0, m1 = a(t[late][:, plain]), b(t[late][:, full])
        z = by_match((m0 - y[late] * np.log(m0)) - (m1 - y[late] * np.log(m1)), t[late, 0])
        print(name, "|", round(y[late].mean(), 2), "|", round(w[3], 3), "|", round(z, 2), "|", "PASSED" if z >= 3 and w[3] > 0 else "FAILED")
    t = np.array(rows, float)
    late = t[:, 1] > 0
    print("\nplayers in a match", len(t), "| fitted on", int((~late).sum()), "| checked on", int(late.sum()), "in", len(np.unique(t[late, 0])), "matches")
    print("TEST 2 count over | share | weight | z | fifths forecast/real | worst | verdict | hard fifth, easy fifth: real, own rule alone, with the opponent")
    for i, name in enumerate(COUNTS):
        for line in (0.5, 1.5):
            y = (t[:, 15 + i] > line).astype(float)
            if not 0.03 <= y[late].mean() <= 0.97:
                continue
            plain, full = [2, 3, 4, 5, 6, 7 + i], [2, 3, 4, 5, 6, 7 + i, 11 + i]
            w = logistic(t[~late][:, full], y[~late])
            p0, p1 = (rule(t[~late][:, use], y[~late])(t[:, use]) for use in (plain, full))
            z = by_match(loss(p0[late], y[late]) - loss(p1[late], y[late]), t[late, 0])
            text, worst = fifths(p1[late], y[late])
            order = np.array_split(np.flatnonzero(late)[np.argsort(t[late, 11 + i])], 5)
            size = " ; ".join(f"{100 * y[k].mean():.1f}, {100 * p0[k].mean():.1f}, {100 * p1[k].mean():.1f}" for k in (order[0], order[-1]))
            print(name, line, "|", round(100 * y[late].mean()), "% |", round(w[-1], 3), "|", round(z, 2), "|", text, "|", round(worst, 1), "|",
                  "PASSED" if z >= 3 and w[-1] > 0 and worst <= 3 else "FAILED", "|", size)
    ease = page_ease(database)
    pages = np.array([ease.get(key, (np.nan, np.nan)) for key in where])
    print("\nTEST 3 with the page's numbers | weights: start, defender, midfielder, forward, minutes, full matches, own count, opponent")
    for i, name in enumerate(COUNTS[:2]):
        have = ~np.isnan(pages[:, i])
        x = np.column_stack([t[:, [2, 3, 4, 5, 6, 7 + i]], pages[:, i]])[have]
        y, after, match = (t[have, 15 + i] > 1.5).astype(float), late[have], t[have, 0]
        w = logistic(x[~after], y[~after])
        p0, p1 = (rule(x[~after][:, :n], y[~after])(x[:, :n])[after] for n in (6, 7))
        z = by_match(loss(p0, y[after]) - loss(p1, y[after]), match[after])
        text, worst = fifths(p1, y[after])
        order = np.array_split(np.argsort(x[after, 6]), 5)
        size = " ; ".join(f"{100 * y[after][k].mean():.1f}, {100 * p0[k].mean():.1f}, {100 * p1[k].mean():.1f}" for k in (order[0], order[-1]))
        print(name, "1.5 | fitted on", int((~after).sum()), "| checked on", int(after.sum()), "in", len(np.unique(match[after])), "matches |", np.round(w, 4).tolist(), "| z", round(z, 2), "|", text,
              "| top twentieth", round(100 * np.sort(p1)[-len(p1) // 20:].mean(), 1), round(100 * y[after][np.argsort(p1)[-len(p1) // 20:]].mean(), 1), "|", round(worst, 1), "|",
              "PASSED" if z >= 3 and w[-1] > 0 and worst <= 3 else "FAILED", "|", size)
        minutes = np.expm1(x[after, 3])
        for low, high in ((0, 30), (30, 45), (45, 60), (60, 75), (75, 91)):
            k = (minutes >= low) & (minutes < high)
            off = 100 * (p1[k].mean() - y[after][k].mean())
            print(f"  TEST 4 {low}-{high} minutes | {k.sum()} | forecast {100 * p1[k].mean():.1f} real {100 * y[after][k].mean():.1f} |", "ok" if abs(off) <= 3 else "NO CHANCE SHOWN")
        played, y1 = match[after], y[after]
        shown = minutes >= (30 if name == "fouls" else 0)
        weeks = np.unique(played, return_inverse=True)[1] // 63
        for most in (40, 10):
            top = np.concatenate([k[np.argsort(-p1[k])[:most]] for k in (np.flatnonzero((weeks == week) & shown) for week in np.unique(weeks))])
            print(f"  TEST 5 the {most} highest a week | {len(top)} in {weeks.max() + 1} weeks | forecast {100 * p1[top].mean():.1f} real {100 * y1[top].mean():.1f} |",
                  "" if most == 10 else "ok" if 100 * (p1[top].mean() - y1[top].mean()) <= 4 else "NOT IN THE LIST")


if __name__ == "__main__":
    main()
