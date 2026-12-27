"""Fetch who refereed the finished matches that lack a referee. Writes only with --write."""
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
from ullebets_v2.enrichment.live import EnrichmentSourceConfig, HttpJsonResponse, default_transport
from ullebets_v2.lineups import LineupSource
from ullebets_v2.match_referees import capture_match_referees
from ullebets_v2.player_stats import keep_quota
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=60, help="most matches in one run")
    parser.add_argument("--days", type=int, default=0, help="only matches this recent; 0 is all of them")
    parser.add_argument("--reserve", type=int, default=150, help="requests to leave on every key")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="writes nothing, also with --write")
    args = parser.parse_args()
    write = args.write and not args.dry_run
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    # GitHub passes unset variables as empty strings, which must not hide defaults.
    source = LineupSource(EnrichmentSourceConfig.from_env({
        **load_dotenv_map(config.env_file), **{key: value for key, value in os.environ.items() if value},
    }), transport=keep_quota(default_transport, args.reserve, lambda: HttpJsonResponse(status=429, headers={}, data=None)))
    source.detail_urls = source.detail_urls[:1]  # the second provider's quota belongs to the statistics import
    summary = capture_match_referees(get_database(config), source=source, now=datetime.now(UTC), limit=args.limit,
                                     write=write, days=args.days or None, pause=lambda: time.sleep(0.3))
    print(json.dumps({"write": write, **summary}, ensure_ascii=False))
    return 1 if summary["stopped"] and not summary["named"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
