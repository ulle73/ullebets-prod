"""Team habits that were shown to last from match to match, read from shot maps, goals and match statistics.

Every habit here passed scripts/offline_v2/test_team_habits.py or test_more_team_habits.py (gate set before the look:
earlier matches foretell the next with z >= 3, or 4 in the second, and the same sign in both halves). A habit is measured against the league at
the same venue, over home and away matches together, and weighed by how many matches it took to trust it.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta
from math import exp, log1p, sqrt
from typing import Any, Callable

from ullebets_v2.teamprofiles.leagues import league_numbers
from ullebets_v2.teamprofiles.places import places

HABITS_VERSION = "habits_v1"
SET_PIECES = frozenset({"corner", "set-piece", "throw-in-set-piece", "free-kick"})
ON_TARGET = frozenset({"save", "goal", "blocked-off-line"})  # as in the official count: 50 of 372 differed without the last
MIN_MATCH_SHOTS = 8  # both teams together; fewer means a broken shot map
MIN_MATCHES = 5
ACTIVE_DAYS = 45
FORM_MATCHES = 5
SHOOTER_MATCHES = 10
MOST_MAPS = 0.8  # share of the last matches that need a shot map before a shooter gets a chance
FORM_STATS = ("totalShots", "shotsOnGoal", "cornerKicks")
OPPONENT_TRUST = 6
# Chance of a shot in the next team match: start, share of the last ten with one, log(1 + mean per match) of it,
# share of the last three with any shot, and for shots on target also log(1 + mean shots). A missed match counts as none.
NEXT_SHOT = (-1.556, -1.01, 1.999, 1.181)
NEXT_ON_TARGET = (-2.54, -1.409, 1.921, 0.913, 1.056)
# Share of matches with a card per position, and the matches needed before the player's own share weighs as much.
# From scripts/offline_v2/test_player_cards.py. It ranks players well but reads too low, so it is never shown as a chance.
CARD_SHARE = {"G": .025, "D": .101, "M": .087, "F": .060}
CARD_TRUST, CARD_MATCHES, LEAST_CARDS = 38.5, 20, 2
TAKER_KICKS, LEAST_KICKS, TAKER_PENALTIES = 10, 3, 5
OFTEN_BOOKED = .108  # where the top fifth of the test starts; only that group was shown to be booked more often


def _in_box(shot: dict[str, Any]) -> bool:
    spot = shot.get("playerCoordinates") or {}
    x, y = spot.get("x"), spot.get("y")
    return isinstance(x, (int, float)) and isinstance(y, (int, float)) and x <= 15.8 and 21 <= y <= 79


# key -> (whose shots, matches needed before the team weighs as much as the league, share of shots, counted shot)
HABITS: dict[str, tuple[str, int, bool, Callable[[dict[str, Any]], bool]]] = {
    "setPieceShare": ("for", 14, True, lambda s: s.get("situation") in SET_PIECES),
    "headerShare": ("for", 14, True, lambda s: s.get("bodyPart") == "head"),
    "counters": ("for", 20, False, lambda s: s.get("situation") == "fast-break"),
    # scripts/offline_v2/test_squad_habits.py
    "throwInShots": ("for", 10, False, lambda s: s.get("situation") == "throw-in-set-piece"),
    "earlyShots": ("for", 20, False, lambda s: (s.get("time") or 0) <= 15),
    "earlyShotsAgainst": ("against", 30, False, lambda s: (s.get("time") or 0) <= 15),
    "boxShareAgainst": ("against", 30, True, _in_box),
}
FIRST_GOAL_TRUST = 20
NEW_STARTERS_TRUST = 7  # scripts/offline_v2/test_squad_habits.py
# statistic -> matches needed before a team's own count, and what it draws from opponents, weigh as much as the league
ZERO_WHEN_MISSING = ("yellowCards", "offsides")
NEXT_COUNTS = {"fouls": (7, 14), "offsides": (45, 10), "yellowCards": (30, 20),
               "totalTackle": (14, 7), "throwIns": (45, 10), "goalKicks": (30, 30)}
# Too far off in these leagues (scripts/offline_v2/test_added_league_counts.py), where the other eight counts held.
NOT_SHOWN = {("championship", "goalKicks"), ("eredivisie", "goalKicks")}
# xG weighs four times as much as goals, and six matches as much as the league (scripts/offline_v2/test_live_goals.py)
GOALS_FROM_XG, GOAL_TRUST = .8, 6
LUCK_MATCHES = 10  # as in scripts/offline_v2/test_goal_luck.py, where goals beyond xG did not last
# key -> (statistic, whose count, matches needed before the team weighs as much as the league)
# The first ten need no shot map; their numbers of matches come from scripts/offline_v2/fit_team_habit_trust.py.
STAT_HABITS: dict[str, tuple[str, str, int]] = {
    "shots": ("totalShots", "for", 5),
    "shotsAgainst": ("totalShots", "against", 14),
    "onTarget": ("shotsOnGoal", "for", 5),
    "onTargetAgainst": ("shotsOnGoal", "against", 20),
    "xg": ("expectedGoals", "for", 5),
    "xgAgainst": ("expectedGoals", "against", 30),
    "bigChances": ("bigChanceCreated", "for", 7),
    "corners": ("cornerKicks", "for", 20),
    "cornersAgainst": ("cornerKicks", "against", 45),
    "possession": ("ballPossession", "for", 3),
    "fouls": ("fouls", "for", 7),
    "foulsAgainst": ("fouls", "against", 14),
    "yellowCardsAgainst": ("yellowCards", "against", 20),
    "offsidesAgainst": ("offsides", "against", 10),
}


def _first_goal_side(incidents: list[dict[str, Any]]) -> bool | None:
    goals = [i for i in incidents if i.get("incidentType") == "goal" and isinstance(i.get("time"), (int, float))
             and isinstance(i.get("isHome"), bool)]
    return min(goals, key=lambda g: (g["time"], g.get("addedTime") or 0))["isHome"] if goals else None


def _active_teams(results: list[dict[str, Any]]) -> set[str]:
    """Teams still in the league, so that relegated ones are measured but not ranked."""
    days = [str(r.get("source_date") or "") for r in results]
    newest = max(days, default="")
    if not newest:
        return set()
    start = (date.fromisoformat(newest[:10]) - timedelta(days=ACTIVE_DAYS)).isoformat()
    return {str(r.get(f"{side}_team_key")) for r, day in zip(results, days) if day >= start for side in ("home", "away")}


def _summary(rows: list[tuple[float, float, str]], league: dict[str, float], trust: int) -> dict[str, Any] | None:
    """rows: counted, out of, venue. The gap to the league is taken at the same venue, so the schedule evens out."""
    rows = [r for r in rows if r[1] > 0]
    if len(rows) < MIN_MATCHES:
        return None
    base = sum(r[1] for r in rows)
    gaps = [r[0] - r[1] * league[r[2]] for r in rows]
    gap = sum(gaps) / base
    noise = sqrt(sum((g - gap * r[1]) ** 2 for g, r in zip(gaps, rows))) / base
    average = (league["home"] + league["away"]) / 2
    return {
        "value": average + gap,
        "leagueAverage": average,
        "expected": average + gap * len(rows) / (len(rows) + trust),
        "matches": len(rows),
        "clear": noise > 0 and abs(gap) >= 2 * noise,
    }


def _rank(teams: dict[str, dict[str, Any]], key: str, active: set[str]) -> None:
    values = {team: teams[team][key]["value"] for team in active if teams.get(team, {}).get(key)}
    # Counted from both ends: two teams that share the last place both have the least in the league.
    from_the_bottom = places(values, lowest_first=True)
    for team, place in places(values).items():
        teams[team][key].update(rank=place, rankLow=from_the_bottom[team], teams=len(values))


def _next_counts(results: list[dict[str, Any]], stats: dict[tuple[str, str, str, str], float]) -> dict[str, dict[str, Any]]:
    """Parts of the count to expect next match: league mean at the venue + own gap + the gap the opponent draws.

    Tested as team counts in scripts/offline_v2/test_match_counts.py and test_more_match_counts.py. The over chances of the
    first three failed, so only the count is given. Saves failed as a count too.
    """
    out: dict[str, dict[str, Any]] = defaultdict(dict)
    league_key = str(results[0].get("league_key") or "") if results else ""
    for stat, (own_trust, drawn_trust) in NEXT_COUNTS.items():
        if (league_key, stat) in NOT_SHOWN:
            continue
        own, drawn = (_stat_rows(results, stats, stat, whose) for whose in ("for", "against"))
        league = {side: [x[0] for rows in own.values() for x in rows if x[2] == side] for side in ("home", "away")}
        if not all(league.values()):
            continue
        mean = {side: sum(values) / len(values) for side, values in league.items()}
        other = {"home": mean["away"], "away": mean["home"]}
        for team, rows in own.items():
            if len(rows) >= MIN_MATCHES:
                out[team][stat] = {**mean, "own": sum(x[0] - mean[x[2]] for x in rows) / (len(rows) + own_trust),
                                   "drawn": sum(x[0] - other[x[2]] for x in drawn[team]) / (len(drawn[team]) + drawn_trust)}
    return out


def goal_rates(results: list[dict[str, Any]], shots_by_match: dict[str, list[dict[str, Any]]],
               stats: dict[tuple[str, str, str, str], float] | None = None) -> dict[str, dict[str, float]]:
    """Goals to expect next match: league mean at the venue * the team's scoring * what the opponent gives away.

    Same steps as in scripts/offline_v2/test_live_goals.py, where the 1X2 chances built on it held on later matches. Without a shot
    map the xG of the whole match is used: goals alone were too far off in Championship and Eredivisie (test_goals_from_match_xg.py).
    """
    level = [1.5 * 20, 1.2 * 20, 20.0]
    scored: dict[str, list[float]] = defaultdict(lambda: [0.0, 0])
    given: dict[str, list[float]] = defaultdict(lambda: [0.0, 0])
    for r in results:
        real, teams = (r.get("home_score"), r.get("away_score")), (r.get("home_team_key"), r.get("away_team_key"))
        if None in real or not all(teams):
            continue
        shots = [s for s in shots_by_match.get(str(r.get("match_key"))) or [] if s.get("xg") is not None]
        xg = [(stats or {}).get((str(r.get("match_key")), "expectedGoals", "ALL", side)) for side in ("home", "away")]
        if len(shots) >= MIN_MATCH_SHOTS:
            xg = [sum(s["xg"] for s in shots if s.get("isHome") is home) for home in (True, False)]
        mean = (level[0] / level[2], level[1] / level[2])
        for i in (0, 1):
            value = float(real[i])
            if None not in xg:
                value = (1 - GOALS_FROM_XG) * value + GOALS_FROM_XG * float(xg[i])
            for past, team in ((scored, teams[i]), (given, teams[1 - i])):
                past[str(team)][0] += value / mean[i]
                past[str(team)][1] += 1
            level[i] += float(real[i])
        level[2] += 1
    ratio = lambda past: round((past[0] + GOAL_TRUST) / (past[1] + GOAL_TRUST), 4)  # noqa: E731
    return {team: {"home": round(level[0] / level[2], 4), "away": round(level[1] / level[2], 4), "scored": ratio(scored[team]), "given": ratio(given[team])}
            for team in scored if scored[team][1] >= MIN_MATCHES}


def _goal_luck(results: list[dict[str, Any]], shots_by_match: dict[str, list[dict[str, Any]]]) -> dict[str, dict[str, float]]:
    """Goals beside the chances (xG) over the last matches with a shot map, for the team and against it."""
    past: dict[str, list[tuple[float, float, float, float]]] = defaultdict(list)
    for r in results:
        shots = shots_by_match.get(str(r.get("match_key"))) or []
        valued = [s for s in shots if s.get("xg") is not None]
        real = (r.get("home_score"), r.get("away_score"))
        if None in real or len(valued) < MIN_MATCH_SHOTS or len(valued) < 0.9 * len(shots):
            continue
        xg = [sum(s["xg"] for s in valued if s.get("isHome") is home) for home in (True, False)]
        for i, side in enumerate(("home", "away")):
            past[str(r.get(f"{side}_team_key") or "")].append((real[i], xg[i], real[1 - i], xg[1 - i]))
    return {team: dict(zip(("goals", "xg", "against", "xgAgainst"), (round(sum(c), 2) for c in zip(*rows[-LUCK_MATCHES:]))), matches=LUCK_MATCHES)
            for team, rows in past.items() if len(rows) >= LUCK_MATCHES}


def _add_trait(teams: dict[str, dict[str, Any]], key: str, rows: dict[str, list[tuple[float, float, str]]],
               trust: int, active: set[str]) -> None:
    league = {}
    for side in ("home", "away"):
        chosen = [x for played in rows.values() for x in played if x[2] == side]
        base = sum(x[1] for x in chosen)
        league[side] = sum(x[0] for x in chosen) / base if base else 0.0
    for team, played in rows.items():
        teams[team][key] = _summary(played, league, trust)
    _rank(teams, key, active)


def with_zeros(results: list[dict[str, Any]], stats: dict[tuple[str, str, str, str], float]) -> dict[tuple[str, str, str, str], float]:
    """The source leaves out yellow cards and offsides when neither team had any. Without the zeros every mean is too high."""
    out = dict(stats)
    for r in results:
        key = str(r.get("match_key") or "")
        if (key, "cornerKicks", "ALL", "home") not in stats:
            continue  # no statistics at all
        for stat in ZERO_WHEN_MISSING:
            sides = [(key, stat, "ALL", side) for side in ("home", "away")]
            if not any(side in stats for side in sides):
                out.update(dict.fromkeys(sides, 0.0))
    return out


def _stat_rows(results: list[dict[str, Any]], stats: dict[tuple[str, str, str, str], float], stat: str,
               whose: str) -> dict[str, list[tuple[float, float, str]]]:
    """Counted per match for each team, from its own count or from its opponents'."""
    rows: dict[str, list[tuple[float, float, str]]] = defaultdict(list)
    for r in results:
        for side, other in (("home", "away"), ("away", "home")):
            value = stats.get((str(r.get("match_key")), stat, "ALL", side if whose == "for" else other))
            if value is not None and r.get(f"{side}_team_key"):
                rows[str(r[f"{side}_team_key"])].append((float(value), 1.0, side))
    return rows


def _chance(rule: tuple[float, ...], *signs: float) -> float:
    return round(1 / (1 + exp(-rule[0] - sum(weight * sign for weight, sign in zip(rule[1:], signs, strict=True)))), 3)


def _changes(incidents: list[dict[str, Any]], home: bool) -> dict[str, dict[Any, int]] | None:
    """The minute each player came on and went off. None when the match has no substitutions at all: then the events are missing."""
    subs = [i for i in incidents if i.get("incidentType") == "substitution" and i.get("time")]
    if not subs:
        return None
    return {key: {i[role]["id"]: i["time"] for i in subs if i.get("isHome") is home and (i.get(role) or {}).get("id") is not None}
            for key, role in (("on", "playerIn"), ("off", "playerOut"))}


def _shooters(matches: list[dict[str, Any]], current: bool) -> list[dict[str, Any]]:
    """No chance is given when `current` is false: the shot maps are then older than the matches the chance was tested on."""
    recent = matches[-SHOOTER_MATCHES:]
    if len(recent) < MIN_MATCHES:
        return []
    names: dict[Any, dict[str, Any]] = {}
    changes = [match.get("changes") for match in recent]
    shots = [Counter() for _ in recent]
    target = [Counter() for _ in recent]
    for index, match in enumerate(recent):
        for shot in match["own"]:
            player = shot.get("player") or {}
            if player.get("id") is None:
                continue
            names[player["id"]] = player
            shots[index][player["id"]] += 1
            target[index][player["id"]] += shot.get("shotType") in ON_TARGET
    rows = []
    for pid, player in names.items():
        if not any(counts[pid] for counts in shots[-3:]):
            continue  # injured, benched or sold
        hit, hit_target = (sum(1 for counts in side if counts[pid]) for side in (shots, target))
        volume, volume_target = (log1p(sum(counts[pid] for counts in side) / len(recent)) for side in (shots, target))
        fresh = sum(1 for counts in shots[-3:] if counts[pid]) / 3
        rows.append({
            "playerId": pid, "name": player.get("shortName") or player.get("name"), "position": player.get("position"),
            "matches": len(recent), "shots": sum(c[pid] for c in shots), "onTarget": sum(c[pid] for c in target),
            "matchesWithShot": hit, "matchesOnTarget": hit_target, "last": [c[pid] for c in shots],
            "lastOnTarget": [c[pid] for c in target],
            # What has happened, never a forecast: scripts/offline_v2/test_playing_time.py. Zero is no change, or a match without events.
            "cameOn": [(c or {}).get("on", {}).get(pid, 0) for c in changes], "wentOff": [(c or {}).get("off", {}).get(pid, 0) for c in changes],
            "changesKnown": sum(c is not None for c in changes),
            "nextShot": _chance(NEXT_SHOT, hit / len(recent), volume, fresh) if current else None,
            "nextOnTarget": _chance(NEXT_ON_TARGET, hit_target / len(recent), volume_target, fresh, volume) if current else None,
        })
    rows.sort(key=lambda r: (-r["shots"], -r["onTarget"], str(r["name"])))
    return rows[:8]


def _takers(matches: list[dict[str, Any]], current: bool) -> dict[str, Any] | None:
    """Who takes the shots straight from a free kick, and who took the last penalties, among players with a shot in the last three matches.

    scripts/offline_v2/test_set_takers.py: the player with most of the last ten free kicks took 48 % of the next ones. The last penalty taker took
    46 % of the next, too few to say who comes next, so penalties are only what has happened."""
    if not current:
        return None
    here = {(s.get("player") or {}).get("id") for m in matches[-3:] for s in m["own"]} - {None}
    taken: dict[str, list[dict[str, Any]]] = {"free-kick": [], "penalty": []}
    for match in matches:
        for shot in sorted(match["own"], key=lambda s: (s.get("time") or 0, s.get("addedTime") or 0)):
            if shot.get("situation") in taken and (shot.get("player") or {}).get("id") is not None:
                taken[shot["situation"]].append(shot)
    name = lambda shot: shot["player"].get("shortName") or shot["player"].get("name")
    last = taken["free-kick"][-TAKER_KICKS:]
    first = Counter(s["player"]["id"] for s in reversed(last)).most_common(1)
    kicks = None
    if first and first[0][1] >= LEAST_KICKS and first[0][0] in here:
        kicks = {"playerId": first[0][0], "name": name(next(s for s in reversed(last) if s["player"]["id"] == first[0][0])), "taken": first[0][1], "of": len(last)}
    penalties: dict[Any, dict[str, Any]] = {}
    for shot in reversed(taken["penalty"][-TAKER_PENALTIES:]):
        if (pid := shot["player"]["id"]) in here:
            row = penalties.setdefault(pid, {"playerId": pid, "name": name(shot), "taken": 0, "scored": 0})
            row["taken"] += 1
            row["scored"] += shot.get("shotType") == "goal"
    return {"freeKicks": kicks, "penalties": list(penalties.values())} if kicks or penalties else None


def _card_matches(results: list[dict[str, Any]], stats: dict[tuple[str, str, str, str], float],
                  shots_by_match: dict[str, list[dict[str, Any]]],
                  incidents_by_match: dict[str, list[dict[str, Any]]]) -> dict[str, list[tuple[dict[Any, dict[str, Any]], set[Any]]]]:
    """Per team and match: the players seen, and those booked. Matches whose cards lack names are left out."""
    out: dict[str, list[tuple[dict[Any, dict[str, Any]], set[Any]]]] = defaultdict(list)
    for r in results:
        key = str(r.get("match_key") or "")
        events = incidents_by_match.get(key) or []
        cards = [i for i in events if i.get("incidentType") == "card" and not i.get("rescinded")
                 and (i.get("player") or {}).get("id") is not None]
        yellow = sum(stats.get((key, "yellowCards", "ALL", side)) or 0 for side in ("home", "away"))
        if yellow and not cards or not any(i.get("incidentType") == "substitution" for i in events):
            continue
        for side, home in (("home", True), ("away", False)):
            seen = {person["id"]: person for event in [*(shots_by_match.get(key) or []), *events] if event.get("isHome") is home
                    for person in (event.get(role) or {} for role in ("player", "playerIn", "playerOut")) if person.get("id") is not None}
            out[str(r.get(f"{side}_team_key") or "")].append((seen, {i["player"]["id"] for i in cards if i.get("isHome") is home}))
    return out


def _booked(matches: list[tuple[dict[Any, dict[str, Any]], set[Any]]]) -> list[dict[str, Any]]:
    """Players who get a card more often than others, among those seen in one of the last three matches."""
    recent = matches[-CARD_MATCHES:]
    if len(recent) < MIN_MATCHES:
        return []
    people = {pid: person for seen, _ in recent for pid, person in seen.items()}
    rows = []
    for pid in {pid for seen, _ in recent[-3:] for pid in seen}:
        last = [int(pid in booked) for _, booked in recent]
        person = people[pid]
        usual = CARD_SHARE.get(person.get("position"), CARD_SHARE["M"])
        order = (sum(last) + CARD_TRUST * usual) / (len(recent) + CARD_TRUST)
        if sum(last) < LEAST_CARDS or order < OFTEN_BOOKED:
            continue
        rows.append({"playerId": pid, "name": person.get("shortName") or person.get("name"), "position": person.get("position"),
                     "matches": len(recent), "cards": sum(last), "last": last,
                     "order": round(order, 4)})
    rows.sort(key=lambda r: (-r["order"], str(r["name"])))
    return rows[:8]


def _form(results: list[dict[str, Any]], stats: dict[tuple[str, str, str, str], float]) -> dict[str, dict[str, Any]]:
    """The last matches beside what an average team gets from the same opponents at the same venues."""
    out: dict[str, dict[str, Any]] = defaultdict(dict)
    for stat in FORM_STATS:
        rows = []
        for r in results:
            home, away = (stats.get((str(r["match_key"]), stat, "ALL", side)) for side in ("home", "away"))
            if home is not None and away is not None:
                rows.append((r, home, away))
        if not rows:
            continue
        league = {"home": sum(x[1] for x in rows) / len(rows), "away": sum(x[2] for x in rows) / len(rows)}
        own: dict[str, list[dict[str, Any]]] = defaultdict(list)
        allowed: dict[str, list[tuple[str, float]]] = defaultdict(list)
        for r, home, away in rows:
            for side, other, value in (("home", "away", home), ("away", "home", away)):
                own[str(r[f"{side}_team_key"])].append({"key": str(r["match_key"]), "side": side, "value": value,
                                                        "opponent": str(r[f"{other}_team_key"])})
                allowed[str(r[f"{other}_team_key"])].append((str(r["match_key"]), value - league[side]))
        for team, matches in own.items():
            last = matches[-FORM_MATCHES:]
            if len(last) < FORM_MATCHES:
                continue
            against = 0.0
            for m in last:
                others = [gap for key, gap in allowed[m["opponent"]] if key != m["key"]]
                against += league[m["side"]] + sum(others) / (len(others) + OPPONENT_TRUST)
            out[team][stat] = {"matches": len(last), "average": sum(m["value"] for m in last) / len(last),
                               "opponentNormal": against / len(last)}
    return out


def add_new_starters(habits: dict[str, dict[str, Any]], results: list[dict[str, Any]], rows: dict[str, list[tuple[float, float, str]]]) -> None:
    """How many of the starting eleven did not start the match before. Needs the players of each match, which the other habits do not."""
    found: dict[str, dict[str, Any]] = {team: {} for team in rows}
    _add_trait(found, "newStarters", rows, NEW_STARTERS_TRUST, _active_teams(results))
    for team, trait in found.items():
        if team in habits and trait["newStarters"]:
            habits[team]["traits"]["newStarters"] = trait["newStarters"]


def build_team_habits(
    *,
    results: list[dict[str, Any]],
    stats: dict[tuple[str, str, str, str], float],
    shots_by_match: dict[str, list[dict[str, Any]]],
    incidents_by_match: dict[str, list[dict[str, Any]]],
) -> dict[str, dict[str, Any]]:
    """results: finished matches of one league, oldest first. Returns one block for each team."""
    stats = with_zeros(results, stats)
    # The map holds own goals as goals of the team that gained from them, by a player of the other team. They are no shots.
    shots_by_match = {key: [s for s in shots or [] if s.get("goalType") != "own"] for key, shots in shots_by_match.items()}
    matches: dict[str, list[dict[str, Any]]] = defaultdict(list)
    mapped: dict[str, list[bool]] = defaultdict(list)
    for r in results:
        key = str(r.get("match_key") or "")
        shots = shots_by_match.get(key) or []
        for side in ("home", "away"):
            mapped[str(r.get(f"{side}_team_key") or "")].append(len(shots) >= MIN_MATCH_SHOTS)
        if len(shots) < MIN_MATCH_SHOTS:
            continue
        first = _first_goal_side(incidents_by_match.get(key) or [])
        for side, home in (("home", True), ("away", False)):
            own = [s for s in shots if s.get("isHome") is home]
            open_play = [s for s in shots if s.get("situation") != "penalty"]
            matches[str(r.get(f"{side}_team_key") or "")].append({
                "side": side, "own": own, "first": None if first is None else first is home,
                "changes": _changes(incidents_by_match.get(key) or [], home),
                "for": [s for s in open_play if s.get("isHome") is home],
                "against": [s for s in open_play if s.get("isHome") is not home],
            })
    matches.pop("", None)
    counts = {key: _stat_rows(results, stats, stat, whose) for key, (stat, whose, _) in STAT_HABITS.items()}
    form = _form(results, stats)
    next_counts = _next_counts(results, stats)
    goals = goal_rates(results, shots_by_match, stats)
    luck = _goal_luck(results, shots_by_match)
    card_matches = _card_matches(results, stats, shots_by_match, incidents_by_match)
    active = _active_teams(results)
    league = league_numbers(results, stats)
    teams: dict[str, dict[str, Any]] = {team: {} for team in {*matches, *form, *(t for rows in counts.values() for t in rows)}}

    for key, (whose, trust, share, counted) in HABITS.items():
        _add_trait(teams, key, {
            team: [(float(sum(1 for s in m[whose] if counted(s))), float(len(m[whose]) if share else 1), m["side"]) for m in played]
            for team, played in matches.items()}, trust, active)
    _add_trait(teams, "firstGoal", {
        team: [(float(m["first"]), 1.0, m["side"]) for m in played if m["first"] is not None]
        for team, played in matches.items()}, FIRST_GOAL_TRUST, active)
    for key, (_, _, trust) in STAT_HABITS.items():
        _add_trait(teams, key, counts[key], trust, active)

    recent = {team: played[-SHOOTER_MATCHES:] for team, played in mapped.items()}
    fresh = {team: sum(maps) >= MOST_MAPS * len(maps) for team, maps in recent.items()}
    return {
        team: {
            "version": HABITS_VERSION,
            "matches": len(matches.get(team, [])),
            "traits": {key: value for key, value in traits.items() if value},
            "form": dict(form.get(team, {})),
            "nextCounts": dict(next_counts.get(team, {})),
            "goals": goals.get(team),
            "league": league,
            "luck": luck.get(team) if team in active and sum(recent.get(team, [])) >= MOST_MAPS * len(recent.get(team, [])) else None,
            "shotMaps": {"have": sum(recent.get(team, [])), "of": len(recent.get(team, []))},
            "booked": _booked(card_matches.get(team, [])),
            "shooters": _shooters(matches.get(team, []), fresh.get(team, True)),
            "takers": _takers(matches.get(team, []), fresh.get(team, True)),
        }
        for team, traits in teams.items()
    }
