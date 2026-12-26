"""What Unibet keeps on each kind of bet, from the stored answers. Read only.

For each match the last stored answer before kickoff. Margin = sum of 1 / odds over every outcome - 1; what Unibet keeps of a krona staked
evenly over the outcomes is 1 - 1 / (1 + margin). Over and under: only the line whose two odds are closest, so that far lines do not count.
Bets with one side only (shots, shots on goal, player bets) have no measurable margin and are left out. At most PER_LEAGUE matches a league,
the latest ones, so that no league dominates.
Usage: python scripts/offline_v2/measure_unibet_margins.py
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from ullebets_v2.config import V2Config  # noqa: E402
from ullebets_v2.storage.mongo import get_database  # noqa: E402

PER_LEAGUE, DAYS = 25, 75
COMPLETE = ({"OT_OVER", "OT_UNDER"}, {"OT_ONE", "OT_CROSS", "OT_TWO"}, {"OT_YES", "OT_NO"}, {"OT_ONE", "OT_TWO"})


def margins(row: dict) -> dict[str, float]:
    """Margin per kind of bet in one stored answer; team names are taken out of the label."""
    event = (row.get("events") or [{}])[0]
    names = [n for n in (event.get("homeName"), event.get("awayName")) if n]
    best: dict[str, tuple[float, float]] = {}
    for offer in row.get("offers") or []:
        sides = offer.get("outcomes") or []
        odds = [(p.get("odds") or 0) / 1000 for p in sides]
        if {p.get("type") for p in sides} not in COMPLETE or len({p.get("type") for p in sides}) != len(sides):
            continue
        if any(p.get("status") != "OPEN" for p in sides) or min(odds) <= 1:
            continue
        label = offer["criterion"].get("englishLabel") or ""
        for name in names:
            label = re.sub(rf"\b{re.escape(name)}(?!\w)", "Team", label)
        gap = max(1 / o for o in odds) - min(1 / o for o in odds) if len(odds) == 2 else 0.0
        if label not in best or gap < best[label][0]:
            best[label] = (gap, sum(1 / o for o in odds) - 1)
    return {label: margin for label, (_, margin) in best.items()}


def main() -> None:
    database = get_database(V2Config.from_env(ROOT))
    since = datetime.now(UTC) - timedelta(days=DAYS)
    found: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    used: Counter[str] = Counter()
    fields = {"_id": 0, "match_key": 1, "league_key": 1, "start_time": 1}
    for match in sorted(database.match_results_canonical.find({"start_time": {"$gte": since}}, fields), key=lambda r: r["start_time"], reverse=True):
        if used[match["league_key"]] >= PER_LEAGUE:
            continue
        rows = list(database.raw_odds_kambi.aggregate([
            {"$match": {"match_key": match["match_key"], "payload_kind": "event_odds", "source_provider": "kambi", "fetched_at": {"$lt": match["start_time"]}}},
            {"$sort": {"fetched_at": -1}}, {"$limit": 1},
            {"$project": {"_id": 0, "offers": "$payload.betOffers", "names": "$payload.events"}},
        ], maxTimeMS=20000))
        if not rows or not rows[0].get("offers"):
            continue
        used[match["league_key"]] += 1
        for label, margin in margins({"events": rows[0].get("names"), "offers": rows[0]["offers"]}).items():
            found[label][match["league_key"]].append(margin)
    print("matches", sum(used.values()), dict(used))
    out = []
    for label, leagues in found.items():
        every = [m for values in leagues.values() for m in values]
        if len(every) >= 30:
            means = [mean(v) for v in leagues.values() if len(v) >= 5]
            out.append({"bet": label, "matches": len(every), "margin": round(100 * mean(every), 1), "keeps": round(100 * mean(1 - 1 / (1 + m) for m in every), 1),
                        "lowestLeague": round(100 * min(means), 1), "highestLeague": round(100 * max(means), 1), "leagues": len(means),
                        **({"keepsByLeague": {k: round(100 * mean(1 - 1 / (1 + m) for m in v), 1) for k, v in leagues.items()}} if label in ("Full Time", "Total Goals", "Most Shots on Target (Settled using Opta data)") else {})})
    for row in sorted(out, key=lambda r: r["margin"]):
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
