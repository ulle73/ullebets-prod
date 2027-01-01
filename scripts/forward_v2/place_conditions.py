"""What 218 says when it knows the wind, the rain and a new coach, on odds other models have already been given. Safe to repeat.

    python scripts/forward_v2/place_conditions.py --dry-run    make the calls, store nothing

Runs after collect_other_books.py. The rule and the test are in conditions_model.py.
One call per match for the stadium and the coaches, from the same source as the referees. One call per run for the weather, from Open-Meteo,
which is given places and nothing else.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import sys
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from scripts.forward_v2.collect_other_books import _insert_new
from ullebets_v2.config import V2Config, load_dotenv_map
from ullebets_v2.enrichment.live import EnrichmentSourceConfig, default_transport
from ullebets_v2.ev_model import average_model, conditions_model as cm
from ullebets_v2.jobs.job_runs import build_job_run_finished_update, build_job_run_started_doc
from ullebets_v2.lineups import LineupSource
from ullebets_v2.odds.other_books import NOT_PLAYED
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.storage.collections import BEST_PRICE_TIPS, BET365_TIPS, CONDITIONS_TIPS, COUNT_MODELS, FIXTURES_CANONICAL, JOB_RUNS, MATCH_CONDITIONS
from ullebets_v2.storage.indexes import bootstrap_indexes, build_core_index_plan
from ullebets_v2.storage.mongo import get_database

WORKFLOW = "collect-other-books.yml"
FORECAST = "https://api.open-meteo.com/v1/forecast"
KNOWN = ROOT / "src/ullebets_v2/ev_model/conditions_known.json"
HOUR = 3600


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def about(payload: dict, match_key: str) -> dict | None:
    """Stadium and coaches out of one match detail. None when it is about another match or does not say where it is played."""
    event = payload.get("event", payload)
    if str(event.get("id")) != match_key.partition(":")[2]:
        return None
    for venue in (event.get("venue"), (event.get("homeTeam") or {}).get("venue")):
        spot = (venue or {}).get("venueCoordinates") or {}
        if spot.get("latitude") is not None and spot.get("longitude") is not None:
            break
    else:
        return None
    teams = {}
    for side in ("home", "away"):
        team = event.get(f"{side}Team") or {}
        coach = team.get("manager") or {}
        teams[side] = dict(team=str(team.get("id")), coach=dict(id=coach["id"], name=coach["name"]) if coach.get("id") and coach.get("name") else None)
    return dict(place=[float(spot["latitude"]), float(spot["longitude"])], stadium=(venue or {}).get("name"), teams=teams)


def read_details(db, waiting: dict, source, now: datetime, *, write: bool) -> dict:
    """match -> stadium and coaches. Asked for once per match."""
    found = {r["match_key"]: r for r in db[MATCH_CONDITIONS].find({"match_key": {"$in": sorted(waiting)}}, {"_id": 0})}
    for key in sorted(set(waiting) - set(found)):
        payload = source.fetch_venue(key.partition(":")[2])[1]
        said = about(payload, key) if payload else None
        if said:
            found[key] = dict(match_key=key, start_time=waiting[key], team_keys=[t["team"] for t in said["teams"].values()], fetched_at=now, **said)
            if write:
                _insert_new(db[MATCH_CONDITIONS], [dict(found[key], _id=key)])
    return found


def on_earth(place: list) -> list | None:
    """The place as latitude and longitude. SofaScore has the two in the wrong order for some stadiums (Wellington, 31 December 2026), and one such place makes the
    weather service refuse all the others."""
    for latitude, longitude in (place, place[::-1]):
        if abs(latitude) <= 90 and abs(longitude) <= 180:
            return [latitude, longitude]
    return None


def read_weather(places: dict, starts: dict, transport=default_transport) -> dict:
    """match -> wind and rain in the hour of kickoff and the two after it. A match without all three hours is left out."""
    keys = sorted(places)
    if not keys:
        return {}
    answer = transport(f"{FORECAST}?" + urlencode(dict(latitude=",".join(f"{places[k][0]:.3f}" for k in keys), longitude=",".join(f"{places[k][1]:.3f}" for k in keys),
                                                       hourly="wind_speed_10m,precipitation", timezone="UTC", timeformat="unixtime", forecast_days=5)), {"accept": "application/json"}, 30)
    rows = answer.data if isinstance(answer.data, list) else [answer.data]
    if answer.status != 200 or len(rows) != len(keys):
        raise RuntimeError(f"The weather could not be read: {answer.status}")
    out = {}
    for key, row in zip(keys, rows):
        hourly, first = row["hourly"], int(starts[key].timestamp() // HOUR * HOUR)
        at = {t: i for i, t in enumerate(hourly["time"])}
        hours = [at.get(first + n * HOUR) for n in range(3)]
        if None in hours:
            continue
        wind, rain = ([hourly[name][i] for i in hours] for name in ("wind_speed_10m", "precipitation"))
        if None not in wind + rain:
            out[key] = dict(wind=sum(wind) / 3, rain=sum(rain))
    return out


def coaches(detail: dict, start: datetime, seen: list[dict], known: dict, histories: dict, spread: float) -> dict:
    """What a new coach has meant for each team, or None for a team without one."""
    out = {}
    for side, t in detail["teams"].items():
        earlier = [dict(at=_utc(s["start_time"]).timestamp(), coach=x["coach"]["id"]) for s in seen for x in s["teams"].values()
                   if x["team"] == t["team"] and x["coach"] and _utc(s["start_time"]) < start]
        since = cm.coach_since(t["coach"], earlier, known.get(t["team"]))
        found = cm.coach_shift(histories.get(t["team"], []), since, start.timestamp(), spread)
        out[side] = dict(found, name=t["coach"]["name"], since=datetime.fromtimestamp(since, UTC)) if found else None
    return out


def place(db, now: datetime, source, *, write: bool, known: dict, transport=default_transport, clock=lambda: datetime.now(UTC)) -> list[dict]:
    """One decision per match and statistic on odds already judged by 218. The first that is stored stands."""
    ahead = {"match_start_time": {"$gt": now}}
    tips = [*db[BEST_PRICE_TIPS].find(ahead), *db[BET365_TIPS].find({**ahead, "stat_key": "cornerKicks"})]
    if not tips:
        return []
    where = {"match_key": {"$in": sorted({t["match_key"] for t in tips})}}
    done = {(r["match_key"], r["stat_key"]) for r in db[CONDITIONS_TIPS].find(where, {"match_key": 1, "stat_key": 1})}
    fixtures = {f["match_key"]: f for f in db[FIXTURES_CANONICAL].find(where) if f.get("status_type") not in NOT_PLAYED and _utc(f["start_time"]) > now}
    tips = [{**t, "match_start_time": _utc(t["match_start_time"]), "observed_at": _utc(t["observed_at"])} for t in tips if t["match_key"] in fixtures and (t["match_key"], t["stat_key"]) not in done]
    if not tips:
        return []
    histories = max(db[COUNT_MODELS].find({"version": cm.VERSION, "cutoff": {"$gte": now.timestamp() - average_model.MODEL_AGE}}), key=lambda m: m["cutoff"], default=None)
    if histories is None:
        raise RuntimeError("The teams' latest matches against 218 are missing or too old")
    starts = {t["match_key"]: _utc(fixtures[t["match_key"]]["start_time"]) for t in tips}
    details = read_details(db, starts, source, now, write=write)
    places = {k: spot for k, d in details.items() if (spot := on_earth(d["place"]))}
    skies = read_weather(places, starts, transport)
    teams = sorted({t["team"] for d in details.values() for t in d["teams"].values()})
    seen = list(db[MATCH_CONDITIONS].find({"team_keys": {"$in": teams}}, {"_id": 0, "start_time": 1, "teams": 1})) if teams else []
    models = {name: db[COUNT_MODELS].find_one({"_id": name}) for name in sorted({t["model_key"] for t in tips})}
    rows, placed = [], clock()
    for t in sorted(tips, key=lambda t: (t["match_key"], t["stat_key"])):
        key, stat, model = t["match_key"], t["stat_key"], models[t["model_key"]]
        if key not in skies or model is None or starts[key] <= placed:
            continue
        f, learned, normal = fixtures[key], model["stats"][stat], cm.normal_at(tuple(places[key]), dict(cities=known["cities"], average=known["average"]))
        new = coaches(details[key], starts[key], seen, known["coaches_known"], histories["teams"], learned["team_spread"]) if stat == cm.COACH_STAT else dict(home=None, away=None)
        factor, weather = cm.coach_factors(new["home"], new["away"]), cm.weather_factor(stat, skies[key], normal)
        said = cm.decide(stat, t, model["matches"][key], learned, weather, factor)
        rows.append(dict(_id=f"{cm.VERSION}:{key}:{stat}", version=cm.VERSION, model_key=t["model_key"], history_key=histories["_id"], tip_key=t["_id"], match_key=key, stat_key=stat, stage=t["stage"],
                         observed_at=t["observed_at"], created_at=placed, placed_late=cm.is_late(t["observed_at"], placed), match_start_time=starts[key],
                         **{name: f.get(name) for name in ("league_key", "league_name", "home_team_key", "away_team_key", "home_team_name", "away_team_name")},
                         **said, bet_218=t.get("bet"), same_218=cm.same_bet(said["bet"], t.get("bet")),
                         weather=dict(skies[key], normal=normal, factor=weather), coach=dict(factor=factor, new=new), goals=t["goals"]))
    if write and rows:
        _insert_new(db[CONDITIONS_TIPS], rows)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    config = V2Config.from_env(ROOT)
    ensure_v2_database(config)
    env = {**load_dotenv_map(config.env_file), **{k: v for k, v in os.environ.items() if v}}
    db, now, write = get_database(config), datetime.now(UTC), not args.dry_run
    run = build_job_run_started_doc(job_name="place_conditions", source_workflow=WORKFLOW, target_window={}, now=now)
    if write:
        bootstrap_indexes(db, plan=[row for row in build_core_index_plan() if row["collection"] in (CONDITIONS_TIPS, MATCH_CONDITIONS)])
    rows = place(db, now, LineupSource(EnrichmentSourceConfig.from_env(env)), write=write, known=json.loads(KNOWN.read_text(encoding="utf-8")))
    report = dict(decisions=len(rows), late=sum(r["placed_late"] for r in rows), bets=dict(Counter(f"{r['stat_key']} {r['bet']['book']} {r['bet']['side']}" for r in rows if r["bet"])),
                  other_than_218=sum(not r["same_218"] for r in rows if r["bet"] or r["bet_218"]), new_coaches=sum(any(r["coach"]["new"].values()) for r in rows))
    if write:
        run.update(build_job_run_finished_update(status="succeeded", metrics=report)["$set"])
        db[JOB_RUNS].insert_one(run)
    print(json.dumps(report))
    if args.dry_run:
        for r in rows:
            b, w = r["bet"], r["weather"]
            print(f"  {r['home_team_name']} - {r['away_team_name']}, {r['stat_key']}: vind {w['wind']:.0f} ({w['normal']['wind']:.0f}), regn {w['rain']:.1f} mm, {100 * (w['factor'] - 1):+.1f} %, "
                  f"tränare {({s: (c['name'], c['matches'], round(100 * c['own'], 1), round(100 * c['against'], 1)) for s, c in r['coach']['new'].items() if c})} | "
                  f"{'inget spel' if not b else (b['book'], b['scope'], b['side'], b['line'], b['odds'], round(b['ev'], 3))} | 218: {'inget' if not r['bet_218'] else (r['bet_218'].get('book'), r['bet_218']['scope'], r['bet_218']['side'], r['bet_218']['line'], r['bet_218']['odds'], round(r['bet_218']['ev'], 3))}")


if __name__ == "__main__":
    main()
