"""Fetch goals, cards and shot maps for finished matches that lack them. Writes only with --write."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from ullebets_v2.config import V2Config, load_dotenv_map
from ullebets_v2.enrichment.events import fill_events, sparing
from ullebets_v2.enrichment.live import EnrichmentSourceConfig, default_transport
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=60, help="most matches in one run, newest first")
    parser.add_argument("--reserve", type=int, default=150, help="requests to leave on every key")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    # GitHub passes unset variables as empty strings, which must not hide defaults.
    source = EnrichmentSourceConfig.from_env({
        **load_dotenv_map(config.env_file), **{key: value for key, value in os.environ.items() if value}})
    summary = fill_events(get_database(config), source=source, transport=sparing(default_transport, args.reserve),
                          now=datetime.now(UTC), limit=args.limit, write=args.write, pause=lambda: time.sleep(0.3))
    print(json.dumps({"write": args.write, **summary}, ensure_ascii=False))
    return 1 if summary["stopped"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
