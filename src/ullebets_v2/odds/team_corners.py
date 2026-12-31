"""What ev_model/team_corners_model.py, corner_halves_model.py and team_shots_model.py need besides the odds of odds/fresh_goals.py: how the teams have played this season, and which team is which.

  results  the season's files for eighteen leagues at football-data.co.uk, asked for when a reading is made, at most a few times a day. All of them each time, since
           the leagues share a part of their level. Kept raw when something in them is new. When a file cannot be read the newest stored one is used, for STALE at most
  teams    OddsPapi and SofaScore use the same number for a team. team_form.json says what the result files call it
The files come a few days after the matches. The last day in the league's file is stored with every bet.
"""
from __future__ import annotations

from datetime import datetime, timedelta
import json
from typing import Callable
import zlib

from ullebets_v2.ev_model import team_corners_model as rules, team_form, team_shots_model
from ullebets_v2.ev_model.average_model import goals_from_odds
from ullebets_v2.odds.book_comparison import utc
from ullebets_v2.odds.corner_leagues import _raw
from ullebets_v2.odds.other_books import NOT_PLAYED
from ullebets_v2.odds.style_leagues import URL, download, matches_of
from ullebets_v2.storage.bulk import upsert_rows
from ullebets_v2.storage.collections import CORNER_MATCHES, FIXTURES_CANONICAL, RAW_OTHER_BOOKS

SOURCE, KIND, STALE = "football_data", "team_form", timedelta(days=14)
FILES = {"premier-league": "E0", "championship": "E1", "league-one": "E2", "league-two": "E3", "la-liga": "SP1", "laliga-2": "SP2", "serie-a": "I1", "italian-serie-b": "I2",
         "bundesliga": "D1", "2-bundesliga": "D2", "ligue-1": "F1", "ligue-2": "F2", "eredivisie": "N1", "belgian-pro-league": "B1", "primeira-liga": "P1", "super-lig": "T1",
         "greek-super-league": "G1", "scottish-premiership": "SC0"}


def read_files(db, now: datetime, *, store: bool = True, get: Callable[[str], bytes] = download) -> dict[str, str]:
    """file -> its text. Raises when a file can neither be read nor found among the stored ones."""
    season, out = f"{team_form.SEASON % 100}{team_form.SEASON % 100 + 1}", {}
    kept: dict = {}
    for r in db[RAW_OTHER_BOOKS].find({"source": SOURCE, "kind": KIND, "fetched_at": {"$gte": now - STALE}}, {"query": 1, "fetched_at": 1, "sha256": 1, "payload": 1}):
        if r["query"]["file"] not in kept or utc(r["fetched_at"]) > utc(kept[r["query"]["file"]]["fetched_at"]):
            kept[r["query"]["file"]] = r
    for file in sorted(FILES.values()):
        try:
            text = get(URL.format(season=season, file=file)).decode("utf-8-sig", errors="replace")
            if "HomeTeam" not in text[:200]:
                raise ValueError("not a result file")
        except (OSError, ValueError):
            if file not in kept:
                raise
            out[file] = json.loads(zlib.decompress(kept[file]["payload"]))
            continue
        raw = _raw(SOURCE, KIND, dict(season=team_form.SEASON, file=file), now, text)
        if store and raw["sha256"] != kept.get(file, {}).get("sha256"):
            upsert_rows(db[RAW_OTHER_BOOKS], [raw], key_fields=("raw_key",), insert_only=True)
        out[file] = text
    return out


def form_of(files: dict[str, str]) -> dict:
    """What the files say about the teams, and the last day in each."""
    matches = [{**m, "league": file} for file, text in files.items() for m in matches_of(text)]
    return {**team_form.form(matches), "until": {file: max((m["day"] for m in matches if m["league"] == file), default=None) for file in files}}


def around(db, league: str, now: datetime) -> list[dict]:
    """The league's matches from two days back until three days ahead, to see who plays twice."""
    when = {"league_key": league, "start_time": {"$gte": now - timedelta(days=2), "$lte": now + rules.EARLIEST}}
    return [dict(match_key=m["match_key"], start=utc(m["start_time"]), home=m["home_team_name"], away=m["away_team_name"]) for name in (CORNER_MATCHES, FIXTURES_CANONICAL)
            for m in db[name].find(when) if m.get("status_type") not in NOT_PLAYED]


def comparison(db, form: dict, now: datetime, rules=rules) -> Callable:
    """How odds/fresh_goals.py compares one match: (match, bookmaker -> its row, bookmaker -> lines, when bet365 and Pinnacle were read) -> every price as a bet. rules: one of the three models."""
    names, played, shots = team_form.frozen()["names"], {}, rules is team_shots_model

    def compare(match: dict, teams: list, result: dict, totals: dict, ours: dict, sharp: dict, ours_at: datetime, sharp_at: datetime) -> list[dict]:
        file, start = FILES.get(match["league_key"]), match["start_time"]
        if file is None or not rules.FIRST <= start < rules.LAST or shots and match["league_key"] not in rules.LEAGUES:
            return []
        who = [names.get(str(n)) for n in teams]
        goals = goals_from_odds(dict(zip("1X2", (result.get(side) for side in ("home", "draw", "away")))), totals)
        if len(who) != 2 or None in who or goals is None:
            return []
        said = (team_form.shots if shots else team_form.corners)(form, file, who[0][1], who[1][1], goals)
        if said is None:
            return []
        if match["league_key"] not in played:
            played[match["league_key"]] = around(db, match["league_key"], now)
        twice = rules.busy(dict(match_key=match["match_key"], start=start, home=match["home_team_name"], away=match["away_team_name"]), played[match["league_key"]], ours_at)
        market = ours if shots else sharp  # Pinnacle sells no shots
        expected = rules.expected({key: {side: p["odds"] for side, p in two.items()} for key, two in market.items()}, None if twice else said)
        if expected is None:
            return []
        until = form["until"][file]
        return [{**o, "form_until": until.isoformat() if until else None} for o in rules.compared(ours, sharp, expected, ours_at, sharp_at)]
    return compare
