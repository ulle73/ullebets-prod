"""Does a team's record against Unibet's line say anything about its next match? Read-only.

Line: the last price before kickoff, nearest an even chance, for one team over the full match.
Result: over (1) or under (0) minus the chance in the price without margin. Unibet has no under
price for shots, shots on goal and offsides: there one margin per statistic makes price and result equal on average. A team's record is the mean of its
earlier results, for its own count and for what its opponents did against it.
Gate, set before the first run: z >= 3 and the same sign in both halves of the period.
"""
from __future__ import annotations

from collections import defaultdict
from math import sqrt

from ullebets_v2.config import V2Config
from ullebets_v2.storage.mongo import get_database

STATS = ("totalShots", "shotsOnGoal", "cornerKicks", "offsides", "yellowCards")
LEAST = 5  # earlier matches before a record counts
WEIGHT = 10  # matches of "no difference" mixed into every record


def load(database) -> list[dict]:
    lines: dict[tuple, dict] = {}
    query = {"stat_key": {"$in": list(STATS)}, "period": "ALL", "scope": {"$in": ["home", "away"]}, "invalid_for_model": False,
             "over_odds": {"$gt": 1}}
    fields = {"_id": 0, "match_key": 1, "stat_key": 1, "scope": 1, "line": 1, "over_odds": 1, "under_odds": 1,
              "snapshot_time": 1, "match_start_time": 1}
    for row in database.market_snapshots.find(query, fields):
        if row["snapshot_time"] >= row["match_start_time"] or row["line"] % 1 != 0.5:
            continue
        both = (row["under_odds"] or 0) > 1
        if row["stat_key"] in ("cornerKicks", "yellowCards") and not both:
            continue
        over = 1 / row["over_odds"] / (1 / row["over_odds"] + 1 / row["under_odds"] if both else 1.08)
        key = row["match_key"], row["stat_key"], row["scope"]
        rank = row["snapshot_time"], -abs(over - 0.5)
        if key not in lines or rank > lines[key]["rank"]:
            lines[key] = {"rank": rank, "over": over, "line": row["line"], "start": row["match_start_time"],
                          "odds": (row["over_odds"], row["under_odds"] if both else None)}
    rows = []
    for row in database.match_stats_canonical.find(
            {"match_key": {"$in": list({key[0] for key in lines})}, "stat_key": {"$in": list(STATS)}, "period": "ALL"},
            {"_id": 0, "match_key": 1, "stat_key": 1, "scope": 1, "actual_value": 1, "home_team_key": 1, "away_team_key": 1}):
        line = lines.pop((row["match_key"], row["stat_key"], row["scope"]), None)
        if line is None or row["actual_value"] is None:
            continue
        own, other = ("home", "away") if row["scope"] == "home" else ("away", "home")
        rows.append({"match": row["match_key"], "stat": row["stat_key"], "start": line["start"], "team": row[f"{own}_team_key"],
                     "opponent": row[f"{other}_team_key"], "hit": row["actual_value"] > line["line"], "over": line["over"],
                     "actual": row["actual_value"], "odds": line["odds"], "line": line["line"]})
    return sorted(rows, key=lambda row: (row["start"], row["match"]))


def slope(pairs: list[tuple[str, float, float]]) -> tuple[float, float]:
    """Slope through zero and its z, with both teams of a match counted as one observation."""
    square = sum(x * x for _, x, _ in pairs)
    if not square:
        return 0.0, 0.0
    b = sum(x * y for _, x, y in pairs) / square
    match: dict[str, float] = defaultdict(float)
    for key, x, y in pairs:
        match[key] += x * (y - b * x)
    return b, b * square / sqrt(sum(value * value for value in match.values()))


def main() -> None:
    rows = load(get_database(V2Config.from_env()))
    print(f"{len({row['match'] for row in rows})} matches, {len(rows)} lines, from {rows[0]['start']:%Y-%m-%d} to {rows[-1]['start']:%Y-%m-%d}")
    for stat in STATS:
        chosen = [row for row in rows if row["stat"] == stat]
        if stat not in ("cornerKicks", "yellowCards"):
            margin = sum(row["hit"] for row in chosen) / sum(row["over"] for row in chosen)
            chosen = [{**row, "over": row["over"] * margin} for row in chosen]
        hits, expected = sum(row["hit"] for row in chosen), sum(row["over"] for row in chosen)
        print(f"\n{stat}: {len(chosen)} lines, over {hits / len(chosen):.1%}, priced {expected / len(chosen):.1%}")
        for name, side in (("own record", "team"), ("record against", "opponent")):
            history: dict[str, list[float]] = defaultdict(list)
            pairs: list[tuple[str, float, float]] = []
            waiting: list[tuple[str, float]] = []
            day = None
            for row in chosen:
                if row["start"] != day:
                    for team, value in waiting:
                        history[team].append(value)
                    waiting, day = [], row["start"]
                past, result = history[row[side]], row["hit"] - row["over"]
                if len(past) >= LEAST:
                    pairs.append((row["match"], sum(past) / (len(past) + WEIGHT), result))
                waiting.append((row[side], result))
            half = len(pairs) // 2
            (b, z), (_, first), (_, second) = slope(pairs), slope(pairs[:half]), slope(pairs[half:])
            up, down = [y for _, x, y in pairs if x > 0.05], [y for _, x, y in pairs if x < -0.05]
            print(f"  {name}: n {len(pairs)}, slope {b:+.2f}, z {z:+.2f} (halves {first:+.2f} {second:+.2f}) | after good record "
                  f"{len(up)}: {100 * sum(up) / max(1, len(up)):+.1f} points, after poor {len(down)}: {100 * sum(down) / max(1, len(down)):+.1f} | "
                  f"{'PASSED' if abs(z) >= 3 and first * second > 0 else 'failed'}")


if __name__ == "__main__":
    main()
