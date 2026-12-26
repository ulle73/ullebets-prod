"""Does a player's share of matches with a card foretell a card in the team's next match? Read-only.

A player counts as present when seen in one of the team's last three matches (shot, card, goal or substitution).
Forecast = (cards + k * base) / (matches + k) over the team's last 20 matches, where base is the card share of the
player's position. base and k are fitted before 2026-09-15 and checked on later matches only.
Gate, set before the first run, on the later matches: lower log loss than the position's share with z >= 3 (per match),
the forecast at most 3 points off in every fifth, and the top fifth booked at least 1.5 times as often as the rest.
"""
from __future__ import annotations

from collections import Counter, defaultdict, deque
from datetime import UTC, datetime
from typing import Any

import numpy as np
from scipy.optimize import minimize_scalar

from ullebets_v2.config import V2Config
from ullebets_v2.storage.mongo import get_database

SPLIT = datetime(2026, 9, 15, tzinfo=UTC)
WINDOW, LEAST, FRESH = 20, 5, 3


def listed(payload: Any, key: str) -> list[dict[str, Any]]:
    rows = payload.get(key) if isinstance(payload, dict) else payload
    return [r for r in rows or [] if isinstance(r, dict)]


def loss(p: np.ndarray, hit: np.ndarray) -> np.ndarray:
    return -np.where(hit == 1, np.log(p), np.log(1 - p))


def main() -> None:
    database = get_database(V2Config.from_env())
    incidents = {r["match_key"]: listed(r["payload"], "incidents") for r in database.raw_incidents.find({}, {"_id": 0, "match_key": 1, "payload": 1})}
    shots = {r["match_key"]: listed(r["payload"], "shotmap") for r in database.raw_shotmaps.find({}, {"_id": 0, "match_key": 1, "payload": 1})}
    yellow = Counter()
    for r in database.match_stats_canonical.find({"stat_key": "yellowCards", "period": "ALL", "scope": {"$in": ["home", "away"]}},
                                                 {"_id": 0, "match_key": 1, "actual_value": 1}):
        yellow[r["match_key"]] += r["actual_value"] or 0
    matches = sorted((r for r in database.match_results_canonical.find({}, {"_id": 0, "match_key": 1, "league_key": 1, "home_team_key": 1, "away_team_key": 1, "start_time": 1})
                      if r.get("start_time") and r.get("home_team_key") and r["match_key"] in incidents), key=lambda r: r["start_time"].replace(tzinfo=UTC))
    history: dict[str, deque] = defaultdict(lambda: deque(maxlen=WINDOW))
    place, name = {}, {}
    rows, used, thrown, gap = [], 0, 0, Counter()
    for number, m in enumerate(matches):
        key, late = m["match_key"], m["start_time"].replace(tzinfo=UTC) >= SPLIT
        cards = [i for i in incidents[key] if i.get("incidentType") == "card" and not i.get("rescinded")]
        named = [i for i in cards if (i.get("player") or {}).get("id")]
        gap[min(3, abs(sum(i.get("incidentClass") in ("yellow", "yellowRed") for i in cards) - yellow[key]))] += 1
        if yellow[key] and not named or not any(i.get("incidentType") == "substitution" for i in incidents[key]):
            thrown += 1
            continue
        used += 1
        for side, home in (("home", True), ("away", False)):
            seen, booked = set(), set()
            for i in incidents[key]:
                if i.get("isHome") is home:
                    for role in ("player", "playerIn", "playerOut"):
                        person = i.get(role) or {}
                        if person.get("id"):
                            seen.add(person["id"])
                            place[person["id"]] = person.get("position") or place.get(person["id"])
                            name[person["id"]] = person.get("shortName") or person.get("name")
            for s in shots.get(key, []):
                person = s.get("player") or {}
                if s.get("isHome") is home and person.get("id"):
                    seen.add(person["id"])
                    place[person["id"]] = person.get("position") or place.get(person["id"])
            booked = {i["player"]["id"] for i in named if i.get("isHome") is home}
            past = history[m[f"{side}_team_key"]]
            if len(past) >= LEAST:
                for pid in set().union(*(x[0] for x in list(past)[-FRESH:])):
                    rows.append((number, late, "GDMF".find(place.get(pid) or "?"), sum(pid in x[1] for x in past), len(past), pid in booked, pid))
            past.append((seen, booked))
    data = np.array([r[:6] for r in rows], float)
    late, spot, count, played, hit = data[:, 1] == 1, data[:, 2].astype(int), data[:, 3], data[:, 4], data[:, 5]
    print(f"{used} matches used, {thrown} thrown away, card count against the statistic (0, 1, 2, 3+ apart): {[gap[i] for i in range(4)]}")
    print(f"{(~late).sum()} player rows to fit, {late.sum()} to check, booked {100 * hit[~late].mean():.1f} % and {100 * hit[late].mean():.1f} %")
    share = {s: hit[~late & (spot == s)].mean() for s in np.unique(spot[~late])}
    print("position share", {"GDMF?"[s]: round(100 * v, 1) for s, v in share.items()})
    base = np.clip(np.array([share.get(s, hit[~late].mean()) for s in spot]), .002, None)
    trust = minimize_scalar(lambda k: loss((count + k * base) / (played + k), hit)[~late].mean(), bounds=(1, 300), method="bounded").x
    chance = (count + trust * base) / (played + trust)
    gain = loss(base, hit) - loss(chance, hit)
    each = np.array([gain[late & (data[:, 0] == n)].sum() for n in np.unique(data[late, 0])])
    z = each.mean() / each.std(ddof=1) * np.sqrt(len(each))
    order = np.array_split(np.flatnonzero(late)[np.argsort(chance[late], kind="stable")], 5)
    off = [100 * (hit[i].mean() - chance[i].mean()) for i in order]
    top, rest = hit[order[-1]].mean(), hit[np.concatenate(order[:-1])].mean()
    print(f"k {trust:.1f}, {len(each)} later matches, z {z:+.2f}")
    print("fifths: forecast " + " ".join(f"{100 * chance[i].mean():.1f}" for i in order) + " | real " + " ".join(f"{100 * hit[i].mean():.1f}" for i in order))
    print(f"the top fifth starts at a forecast of {chance[order[-1]].min():.4f}")
    print(f"top fifth {100 * top:.1f} % against {100 * rest:.1f} %, {top / rest:.2f} times")
    print("PASSED" if z >= 3 and max(map(abs, off)) <= 3 and top >= 1.5 * rest else "failed")
    best = sorted((i for i in np.flatnonzero(late)), key=lambda i: -chance[i])[:400]
    print("forecast over 25 %:", int((chance[late] > .25).sum()), "rows, booked", round(100 * hit[late & (chance > .25)].mean(), 1) if (chance[late] > .25).any() else "-")
    print("highest:", list(dict.fromkeys(name.get(rows[i][6]) for i in best))[:8])


if __name__ == "__main__":
    main()
