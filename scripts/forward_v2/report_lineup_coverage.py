"""Print how often and how early confirmed lineups arrive. Read-only."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from ullebets_v2.config import V2Config
from ullebets_v2.lineups import read_lineup_coverage
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.mongo import get_database


def main() -> int:
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    print(json.dumps(read_lineup_coverage(get_database(config)), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
