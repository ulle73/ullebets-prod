"""Fetch the league tables, one request for each league."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from ullebets_v2.config import V2Config, load_dotenv_map
from ullebets_v2.enrichment.events import sparing
from ullebets_v2.enrichment.live import EnrichmentSourceConfig, default_transport
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database
from ullebets_v2.support.tables import refresh_league_tables


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reserve", type=int, default=50, help="requests to leave on every key")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--out", type=Path, help="also save the tables here")
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    # GitHub passes unset variables as empty strings, which must not hide defaults.
    source = EnrichmentSourceConfig.from_env({
        **load_dotenv_map(config.env_file), **{key: value for key, value in os.environ.items() if value}})
    done = refresh_league_tables(get_database(config), source=source, transport=sparing(default_transport, args.reserve), write=not args.dry_run)
    if args.out:
        args.out.write_text(json.dumps(done["tables"], default=str), encoding="utf-8")
    print(json.dumps({"write": not args.dry_run, "tables": {t["league_key"]: len(t["rows"]) for t in done["tables"]}, "failed": done["failed"]}))
    return 1 if done["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
