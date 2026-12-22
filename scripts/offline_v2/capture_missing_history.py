"""107. Capture missing finished A-League fixtures without touching live data."""
from datetime import UTC, date, datetime, timedelta
import gzip
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from ullebets_v2.config import V2Config, load_dotenv_map
from ullebets_v2.fixtures.live import (
    FixtureSourceConfig, append_query_params, build_scheduled_match_endpoints, default_transport,
    extract_event_league_id, extract_host, join_url,
)
from ullebets_v2.fixtures.replay import canonical_json_hash
from ullebets_v2.safety import ensure_v2_database

FOLDER = ROOT / "data/v2/research_107"
DATES = [(date(2026, 12, 18) - timedelta(days=i)).isoformat() for i in range(40)]
LEAGUE = 136
TOURNAMENT = "sport-api-real-time-tournaments"
STATS = "sport-api-real-time-event-statistics"


def scheduled(day, source):
    endpoint = next(e for e in build_scheduled_match_endpoints(day, 34, source)
                    if e["name"] == TOURNAMENT)
    return append_query_params(endpoint["url"], endpoint["query"])


def statistics(match_id, source):
    url = join_url(source.rapidapi_sport_api_real_time_base_url, "/matches/statistics")
    return append_query_params(url, {"matchId": match_id})


def read(path):
    record = json.loads(gzip.decompress(path.read_bytes()))
    if record["digest"] != canonical_json_hash(record["payload"]):
        raise ValueError("Invalid history receipt")
    return record


def main():
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    source = FixtureSourceConfig.from_env({**load_dotenv_map(config.env_file), **os.environ})
    FOLDER.mkdir(parents=True, exist_ok=True)
    remaining, calls = None, 0

    def capture(name, url, field):
        nonlocal remaining, calls
        path = FOLDER / f"{name}.json.gz"
        if path.exists():
            record = read(path)
            if record["url"] != url:
                raise ValueError("Source changed")
            return record["payload"][field]
        if calls >= 85 or (calls and (remaining is None or remaining <= 300)):
            raise RuntimeError("Historical request budget unavailable")
        if calls:
            time.sleep(.65)
        headers = {"x-rapidapi-key": source.rapidapi_keys[0], "x-rapidapi-host": extract_host(url)}
        response = default_transport(url, headers, 15)
        fetched = datetime.now(UTC).isoformat(timespec="milliseconds")
        calls += 1
        if response.status != 200:
            raise RuntimeError(f"History request stopped at {name}: {response.status}")
        remaining = next((int(v) for k, v in response.headers.items()
                          if k.lower() == "x-ratelimit-requests-remaining" and str(v).isdigit()), None)
        data = response.data
        if not isinstance(data, dict) or not isinstance(data.get(field), list):
            raise ValueError(f"Invalid source at {name}")
        record = dict(url=url, fetched=fetched, payload=data, digest=canonical_json_hash(data))
        with path.open("xb") as file:
            file.write(gzip.compress(json.dumps(record, allow_nan=False).encode(), mtime=0))
        return data[field]

    games = set()
    for day in DATES:
        events = capture(day, scheduled(day, source), "events")
        for event in events:
            if extract_event_league_id(event) != LEAGUE or (event.get("status") or {}).get("type") != "finished":
                continue
            match = event["id"]
            if type(match) is not int or match <= 0:
                raise ValueError("Invalid match ID")
            capture(str(match), statistics(match, source), "statistics")
            games.add(match)
        print(day, len(games), "games,", calls, "requests, remaining", remaining, flush=True)


if __name__ == "__main__":
    main()
