"""Do our chances of a player shot find good prices at Unibet, on matches the rule was not fitted on?

Read only. Gate, set before the first look, for matches from 2026-09-15 on, line 0.5, last price before kickoff:
picks are players where our chance x odds > 1.05. At least 300 picks per market, return above 0 when every player who
is not seen in the match counts as a loss, and z >= 2 with the match as the unit. Unibet gives the money back when a
player does not take part and line-ups are not stored, so the truth lies between "strict" and "kind".
"kind" drops players who are not seen in shots, substitutions or cards, and is too good.
Usage: python scripts/offline_v2/test_shooter_prices.py --output report.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "offline_v2")]

from test_team_habits import SPLIT, load, logistic  # noqa: E402
from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402
from ullebets_v2.teamprofiles.habits import MIN_MATCH_SHOTS, ON_TARGET  # noqa: E402

MARKETS = {"shot": 1004544421, "onTarget": 1002035662}
EDGES = (1.0, 1.05, 1.2)


def words(name: str) -> frozenset:
    plain = unicodedata.normalize("NFKD", name.translate(str.maketrans("øØıłđ", "oOild"))).encode("ascii", "ignore").decode().lower()
    return frozenset(w for w in re.split(r"[^a-z]+", plain) if len(w) > 1)


def link(name: str, people: dict) -> object | None:
    """The one player whose name fits. Two that fit give none."""
    w = words(name)
    for fits in (lambda v: v == w, lambda v: min(len(v), len(w)) > 1 and (v <= w or w <= v), lambda v: len(v) == 1 and v <= w or len(w) == 1 and w <= v):
        hits = [pid for pid, v in people.items() if v and fits(v)]
        if hits:
            return hits[0] if len(hits) == 1 else None
    return None


def last_prices(database) -> dict:
    """match -> market -> participant -> over 0.5 in the last capture before kickoff."""
    out: dict = {}
    pipe = [{"$match": {"payload_kind": "event_odds"}}, {"$project": {"_id": 0, "match_key": 1, "fetched_at": 1, "match_start_time": 1, "offers": {"$map": {
        "input": {"$filter": {"input": "$payload.betOffers", "as": "o", "cond": {"$in": ["$$o.criterion.id", list(MARKETS.values())]}}},
        "as": "o", "in": {"id": "$$o.criterion.id", "outcomes": "$$o.outcomes"}}}}}]
    for row in database["raw_odds_kambi"].aggregate(pipe):
        if not row.get("match_start_time") or row["fetched_at"] >= row["match_start_time"]:
            continue
        for market, criterion in MARKETS.items():
            prices = {x["participant"]: x["odds"] / 1000 for o in row["offers"] or [] if o["id"] == criterion for x in o.get("outcomes") or []
                      if x.get("line") == 500 and x.get("odds") and x.get("participant") and x.get("type") == "OT_OVER" and x.get("status") in (None, "OPEN")}
            key = (row["match_key"], market)
            if prices and (key not in out or out[key][0] < row["fetched_at"]):
                out[key] = (row["fetched_at"], prices)
    return out


def chances(shots: dict, results: dict, market: str) -> dict:
    """(match, player) -> chance and result after the split, with the rule fitted before it."""
    teams = defaultdict(list)
    for key, r in results.items():
        if len(shots.get(key, [])) >= MIN_MATCH_SHOTS:
            for home in (True, False):
                teams[r["home_team_key" if home else "away_team_key"]].append((r["start_time"], key, home))
    data, ids = [], []
    for matches in teams.values():
        history, taken = defaultdict(list), defaultdict(list)
        for i, (start, key, home) in enumerate(sorted(matches)):
            own = [s for s in shots[key] if s["isHome"] is home and (s.get("player") or {}).get("id")]
            shot = Counter(s["player"]["id"] for s in own)
            hit = shot if market == "shot" else Counter(s["player"]["id"] for s in own if s["shotType"] in ON_TARGET)
            for player in {*history, *shot}:
                if i >= 10 and any(taken[player][-3:]):
                    missing = [0] * max(0, 10 - len(history[player]))
                    past, tries = missing + history[player][-10:], missing + taken[player][-10:]
                    data.append((sum(v > 0 for v in past) / 10, np.log1p(np.mean(past)), sum(v > 0 for v in tries[-3:]) / 3, np.log1p(np.mean(tries)),
                                 hit[player] > 0, start >= SPLIT))
                    ids.append((key, player))
            for player in {*history, *shot}:
                history[player].append(hit[player])
                taken[player].append(shot[player])
    table = np.array(data, float)
    use = [0, 1, 2] if market == "shot" else [0, 1, 2, 3]
    late = table[:, 5] > 0
    w = logistic(table[~late][:, use], table[~late][:, 4])
    p = 1 / (1 + np.exp(-(w[0] + table[:, use] @ w[1:])))
    return {ids[i]: (float(p[i]), bool(table[i, 4])) for i in np.flatnonzero(late)}


def score(rows: list[tuple]) -> dict:
    """Return per unit staked, with the match as the unit for the error."""
    if not rows:
        return {"bets": 0}
    by = defaultdict(list)
    for match, _, odds, hit, _ in rows:
        by[match].append(odds * hit - 1)
    n = len(rows)
    mean = sum(map(sum, by.values())) / n
    spread = sum((sum(v) - mean * len(v)) ** 2 for v in by.values()) ** 0.5 / n
    return {"bets": n, "matches": len(by), "hits": round(sum(r[3] for r in rows) / n, 3), "ourChance": round(sum(r[1] for r in rows) / n, 3),
            "return": round(mean, 3), "z": round(mean / spread, 2) if spread else None}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    database = get_database(V2Config.from_env(ROOT))
    shots, incidents, results, _ = load(database)
    people: dict = defaultdict(dict)
    seen: dict = defaultdict(set)
    for source in (shots, incidents):
        for key, items in source.items():
            r = results.get(key)
            for item in items if r else ():
                for field in ("player", "playerIn", "playerOut"):
                    player = item.get(field) or {}
                    if player.get("id") and player.get("name") and item.get("isHome") is not None:
                        people[r["home_team_key" if item["isHome"] else "away_team_key"]][player["id"]] = words(player["name"])
                        seen[key].add(player["id"])
    prices = last_prices(database)
    report = {}
    for market in MARKETS:
        ours, rows, quoted, linked = chances(shots, results, market), [], 0, 0
        for (key, name), (_, quotes) in prices.items():
            r = results.get(key)
            if name != market or not r or r["start_time"] < SPLIT or len(shots.get(key, [])) < MIN_MATCH_SHOTS:
                continue
            squad = {**people[r["home_team_key"]], **people[r["away_team_key"]]}
            for participant, odds in quotes.items():
                quoted += 1
                player = link(participant, squad)
                linked += player is not None
                if (key, player) in ours:
                    p, hit = ours[key, player]
                    rows.append((key, p, odds, hit, player in seen[key]))
        kind = [r for r in rows if r[4]]
        out = {"quoted": quoted, "linked": linked, "withOurChance": len(rows), "everyone": {"strict": score(rows), "kind": score(kind)}, "picks": {}}
        for edge in EDGES:
            out["picks"][f"over {edge}"] = {"strict": score([r for r in rows if r[1] * r[2] > edge]), "kind": score([r for r in kind if r[1] * r[2] > edge])}
        gate = out["picks"]["over 1.05"]["strict"]
        out["passed"] = gate["bets"] >= 300 and gate["return"] > 0 and (gate["z"] or 0) >= 2
        # Does our chance add anything to the price? Fitted on the first half of the matches, checked on the second.
        order = sorted({r[0] for r in rows}, key=lambda k: results[k]["start_time"])
        first = set(order[: len(order) // 2])
        for label, use in (("strict", rows), ("kind", kind)):
            x = np.array([(np.log(1 / r[2] / (1 - 1 / r[2])), np.log(r[1] / (1 - r[1]))) for r in use])
            y, train = np.array([r[3] for r in use], float), np.array([r[0] in first for r in use])
            loss = {}
            for rule, cols in (("price", [0]), ("ours", [1]), ("both", [0, 1])):
                w = logistic(x[train][:, cols], y[train])
                q = 1 / (1 + np.exp(-(w[0] + x[~train][:, cols] @ w[1:])))
                loss[rule] = -np.where(y[~train] > 0, np.log(q), np.log(1 - q))
            gain = loss["price"] - loss["both"]
            out[f"besidePrice_{label}"] = {**{k: round(float(v.mean()), 4) for k, v in loss.items()}, "z": round(float(gain.mean() / gain.std() * len(gain) ** 0.5), 2)}
        report[market] = out
    text = json.dumps(report, indent=1, ensure_ascii=False)
    print(text)
    if args.output:
        args.output.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
