"""137. Compare opening forecast gaps without fitting or selecting."""
from hashlib import sha256
import json

import pandas as pd

from recover_archive_prices import ROOT, SNAPSHOTS
from ullebets_v2.ev_model.opening_gap import openings, report

FOLDER = ROOT / "data/v2/research_137"
NAMES = {"LaLiga": "la-liga", "A-League": "a-league-men", "Brasileirão Betano": "brasileirao",
         "Brasileirão Série A": "brasileirao"}


def pinned(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Unexpected input: {path.name}")
    return path


def league_lookup(supported):
    path = FOLDER / "fixture_leagues.json"
    if not path.exists():
        from ullebets_v2.config import V2Config
        from ullebets_v2.safety import ensure_v2_database
        from ullebets_v2.storage.mongo import get_database

        config = V2Config.from_env(ROOT)
        ensure_v2_database(config)
        db = get_database(config)
        try:
            starts = supported[["match_key", "start"]].drop_duplicates().set_index("match_key", verify_integrity=True)
            query = {"match_key": {"$in": sorted(starts.index)}}
            fields = {"match_key": 1, "start_time": 1, "league_key": 1}
            mapping = {}
            for r in db.fixtures_canonical.find(query, fields):
                key = r["match_key"]
                if key in mapping or starts.at[key, "start"] != r["start_time"].timestamp():
                    raise ValueError("Mismatched fixture")
                mapping[key] = r["league_key"]
        finally:
            db.client.close()
        payload = json.dumps(mapping, sort_keys=True).encode()
    else:
        payload = path.read_bytes()
    if sha256(payload).hexdigest() != "f317fbd66d3d9d42e8de0d510cef1a31cc5accbb693fef761f72331d854abd62":
        raise ValueError("League coverage changed")
    if not path.exists():
        path.write_bytes(payload)
    return json.loads(payload)


def samples():
    FOLDER.mkdir(exist_ok=True)
    root = ROOT / "data/v2"
    earlier = pd.read_parquet(pinned(root / "research_136/totalShots_ALL_predictions.parquet",
                                     "c58c0e14e6370baea55a801ebdf74fbf2a9bf5681a632131ec90e866891a8d76"))
    v2 = pd.read_parquet(pinned(root / "research_134/totalShots_ALL_predictions.parquet",
                                "eb65da56f7e307c69c58c93bbf1f58c4b549fa8b351f1cdd1f3c69628206383b"))
    supported = pd.read_parquet(pinned(root / "research_134/totalShots_ALL_supported.parquet",
                                       "4957ce39e44d4e2aaa77317ca9dcbcbdf18a5420b6778e83bc12f536b3781381"))
    file = ROOT / "data/derived/offline_v1/normalized/market_snapshots.parquet"
    league = pd.read_parquet(pinned(file, SNAPSHOTS), columns=["match_id", "league_name"]).drop_duplicates()
    league["name"] = league.league_name.map(lambda n: NAMES.get(n, n.lower().replace(" ", "-")))
    old = league.groupby("match_id").name.agg(lambda names: names.iloc[0] if names.nunique() == 1 else "unknown")
    old.index = "sofascore:" + old.index
    if earlier.duplicated(["match_key", "scope"]).any() or set(earlier.match_key) & set(supported.match_key):
        raise ValueError("Overlapping samples")
    recent = league_lookup(supported)
    first, count = openings(v2, supported)
    return earlier, first, v2, old, recent, count


def main():
    earlier, first, v2, old, recent, count = samples()
    result = dict(earlier=report(earlier, old), first_supported=count,
                  first=report(first, recent), all_v2=report(v2, recent))
    output = json.dumps(result, indent=2, allow_nan=False)
    (FOLDER / "report.json").write_text(output, encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
