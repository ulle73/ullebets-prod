"""Reads bet365 and Pinnacle from OddsPapi's own address for the coming matches of five leagues at a time, and places the bets of ev_model/fresh_goals_model.py,
fresh_corners_model.py, team_corners_model.py, corner_halves_model.py and team_shots_model.py.

One call holds one bookmaker and at most TOGETHER leagues, so a reading is two calls. The free plan has 250. Written on 30 December 2026:
  which    the leagues with most matches SOON before kickoff that have not been read for AGAIN, and only when they have ENOUGH such matches together. Chosen for the
           number of bets, by playing August to December through with 250 calls a month: about 20 bets a month from twenty leagues. What those bets were worth was seen
           then too. Every match of a league that is read is compared, up to three days ahead. Teams, odds, bets and results play no part
  calls    /account says how many are spent and costs none. What is left is spread over the days until the plan's next month, at most BURST times an even share in
           a day since matches come at weekends. Whether the plan really is renewed each month is not known: if not, the reading stops with KEPT calls left
  stored   the goals, the corner lines and, since 31 December, 1X2, the corner handicap and the teams' numbers, not the rest of the answer, which is 14 MB. The corners
           never decide what is read. The corner lines of each half and the shots came later the same day
  teams    team_corners_model.py, corner_halves_model.py and team_shots_model.py also need the season's results, see odds/team_corners.py. They come last, and what goes wrong
           in one of them stops no other. Without the results none of them bets
The key goes in the address, so an address is never stored or shown.
"""
from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import json
from math import ceil
import time
from typing import Callable
from urllib.parse import urlencode
import zlib

from pymongo.errors import BulkWriteError

from ullebets_v2.ev_model import fresh_goals_model as fm, goals_model as gm
from ullebets_v2.ev_model.count_bet_rules import window
from ullebets_v2.odds import goal_bets, team_corners
from ullebets_v2.odds.book_comparison import utc
from ullebets_v2.odds.other_books import LEAGUES, NOT_PLAYED, Answer, fetch
from ullebets_v2.storage.collections import CORNER_MATCHES, FIXTURES_CANONICAL, OTHER_BOOK_LINKS, RAW_OTHER_BOOKS
from ullebets_v2.support.corner_leagues import CORNER_LEAGUES

SOURCE, KIND, HOST = "oddspapi_own", "fresh_goals", "https://api.oddspapi.io/v4"
TOURNAMENTS = {**{key: ids[0] for key, ids in LEAGUES.items()}, **{key: x.sofascore for key, x in CORNER_LEAGUES.items()}}
SOON, AGAIN = (timedelta(hours=1), timedelta(hours=10)), timedelta(hours=3)
TOGETHER, ENOUGH, BURST, KEPT = 5, 8, 3, 10
NAMED = timedelta(hours=6)  # how far back Pinnacle's stored answers are searched for a match
WAITS = (5, 15, 30)  # seconds before the second bookmaker, and after each refusal: two calls in a row are refused with 429, which costs nothing
MATCH = ("league_key", "league_name", "home_team_key", "away_team_key", "home_team_name", "away_team_name")
# The number of an over, and the one after it is the under of the same line.
OVERS = {"106": ("goals", "all", .5), "108": ("goals", "all", 1.5), **{str(1010 + 2 * n): ("goals", "all", 2.5 + n) for n in range(7)},
         **{str(first + 2 * n): ("cornerKicks", scope, low + n / 2) for first, scope, low, many in ((10767, "all", .5, 39), (101412, "home", .5, 30), (101472, "away", .5, 30), (10845, "gap", -8., 33),
                                                                                                  (101535, "first_all", .5, 30), (101637, "first_home", .5, 20), (101677, "first_away", .5, 20),
                                                                                                  (101720, "second_all", .5, 30), (101822, "second_home", .5, 20), (101862, "second_away", .5, 20)) for n in range(many)},
         **{str(first + 2 * n): ("totalShots", scope, .5 + n / 2) for first, scope, many in ((105229, "all", 101), (106097, "home", 91), (106279, "away", 91)) for n in range(many)}}
BY_FORM = {goal_bets.TEAM_CORNERS: "team corners", goal_bets.CORNER_HALVES: "corner halves", goal_bets.TEAM_SHOTS: "team shots"}  # how the teams have played counts there
RESULT = "101"  # 1X2: home, draw and away are three numbers in a row. In the corner handicap, gap, over is the home side


def share(account: dict, spent_today: int, now: datetime) -> int:
    """Calls that may still be made today."""
    plan = next((s for s in account.get("subscriptions") or [] if s.get("is_active") and s["subscription_id"] == account.get("current_subscription_id")), None)
    if not plan or not isinstance(plan.get("request_limit"), int):
        return 0
    left = plan["request_limit"] - plan["request_count"] - KEPT
    renewed = timedelta(days=30) - (now - datetime.fromisoformat(plan["valid_from"])) % timedelta(days=30)
    return max(0, min(left, BURST * ceil((left + spent_today) / max(1, ceil(renewed / timedelta(days=1)))) - spent_today))


def _at_pinnacle(db, matches: dict, now: datetime) -> dict:
    """match_key -> Pinnacle's number, by the names in its stored answers. The leagues followed for corners get no other number until a few hours before kickoff."""
    out: dict = {}
    if matches:
        for _, call, _ in sorted(goal_bets.calls(db, now - NAMED, now, goal_bets.GOALS), key=lambda c: c[0]):
            out |= goal_bets.events(call, matches, {})
    return out


def linked(db, now: datetime) -> dict:
    """match_key -> the match with every number it is known by, for the matches a bet can be placed on."""
    when = {"start_time": {"$gt": now + fm.LATEST, "$lte": now + fm.EARLIEST}}
    matches = {f["match_key"]: {**f, "start_time": utc(f["start_time"])} for name in (CORNER_MATCHES, FIXTURES_CANONICAL) for f in db[name].find(when)
               if f.get("league_key") in TOURNAMENTS and f.get("status_type") not in NOT_PLAYED}
    if not matches:
        return {}
    links = {r["match_key"]: r for r in db[OTHER_BOOK_LINKS].find({"match_key": {"$in": sorted(matches)}})}
    by_name = _at_pinnacle(db, {key: m for key, m in matches.items() if not links.get(key, {}).get("pinnacle_id")}, now)
    for key, m in matches.items():
        link = links.get(key, {})
        m["numbers"] = {("fixture", link.get("fixture_id")), (gm.BOOK, str(link.get("bet365_id") or m.get("bet365_id") or "")), (gm.JUDGE, str(link.get("pinnacle_id") or by_name.get(key) or ""))} - {("fixture", None), (gm.BOOK, ""), (gm.JUDGE, "")}
    return {key: m for key, m in matches.items() if m["numbers"]}


def due(matches: dict, read: dict, now: datetime) -> list[str]:
    """The leagues to read now, or none. read: match_key -> when it was read last."""
    waiting = Counter(m["league_key"] for key, m in matches.items() if SOON[0] < m["start_time"] - now <= SOON[1] and not (key in read and now - read[key] < AGAIN))
    leagues = sorted(waiting, key=lambda league: (-waiting[league], league))[:TOGETHER]
    return leagues if sum(waiting[league] for league in leagues) >= ENOUGH else []


def trimmed(answer: list[dict], book: str) -> list[dict]:
    """What is kept of one answer: 1X2 and every line on goals, corners and shots that can be bet on now, one row a match."""
    out = []
    for f in answer:
        at = (f.get("bookmakerOdds") or {}).get(book) or {}
        if not at.get("bookmakerIsActive") or at.get("suspended"):
            continue
        prices = []
        for number, market in (at.get("markets") or {}).items():
            sold = ("result", "all", 0.) if number == RESULT else OVERS.get(number)
            if not sold or not market.get("marketActive"):
                continue
            for n, side in enumerate(gm.SIDES["result"] if number == RESULT else gm.SIDES["all"]):
                p = (((market.get("outcomes") or {}).get(str(int(number) + n)) or {}).get("players") or {}).get("0") or {}
                if p.get("active") and (p.get("price") or 0) > 1:
                    prices.append([*sold, side, float(p["price"]), p.get("changedAt")])
        out.append(dict(fixture=f["fixtureId"], start=f["startTime"], number=str(at.get("bookmakerFixtureId") or ""), teams=[f.get("participant1Id"), f.get("participant2Id")], prices=prices))
    return out


def lines(row: dict, wanted: str, scopes: tuple[str, ...]) -> dict:
    """(scope, line) -> side -> odds and when they last changed, for goals, corners or shots."""
    out: dict = {}
    for stat, scope, line, side, odds, changed in row["prices"]:
        if stat == wanted and scope in scopes:
            out.setdefault((scope, line), {})[side] = dict(odds=odds, changed=datetime.fromisoformat(changed) if changed else None)
    return out


def paired(rows: dict, matches: dict) -> dict:
    """match_key -> bookmaker -> its row. rows: bookmaker -> trimmed answer. A match is found on any of its numbers, and the kickoff must agree."""
    known = {number: key for key, m in matches.items() for number in m["numbers"]}
    fixtures: dict = {}
    for book, found in rows.items():
        for r in found:
            fixtures.setdefault(r["fixture"], {})[book] = r
    out = {}
    for fixture, books in fixtures.items():
        keys = {known[n] for n in (("fixture", fixture), *((book, r["number"]) for book, r in books.items())) if n in known}
        if len(keys) == 1 and len(books) == 2:
            (key,) = keys
            if all(abs(datetime.fromisoformat(r["start"]) - matches[key]["start_time"]) <= timedelta(minutes=15) for r in books.values()):
                out[key] = books
    return out


def _get(key: str, path: str, transport: Callable[..., Answer], **query):
    answer = transport(f"{HOST}{path}?{urlencode({**query, 'apiKey': key}, safe=',')}", {"accept": "application/json", "accept-encoding": "gzip", "user-agent": "odds-reader/1.0"}, 90)
    try:
        return answer.status, json.loads(answer.body) if answer.status == 200 else None, answer.body
    except ValueError:
        return 0, None, b""


def read(db, key: str, leagues: list[str], *, transport, clock, sleep=time.sleep) -> tuple[list[dict], dict, str | None]:
    """Both bookmakers for these leagues: rows to store, bookmaker -> (when, what), and what went wrong. Pinnacle first, so that the odds to bet on are the newest."""
    stored, found = [], {}
    for book in (gm.JUDGE, gm.BOOK):
        query = dict(bookmaker=book, tournamentIds=",".join(str(TOURNAMENTS[x]) for x in leagues))
        if found:
            sleep(WAITS[0])
        status, data, body = _get(key, "/odds-by-tournaments", transport, **query)
        for seconds in WAITS[1:]:
            if status == 429:
                sleep(seconds)
                status, data, body = _get(key, "/odds-by-tournaments", transport, **query)
        at = clock()
        kept = trimmed(data, book) if isinstance(data, list) else []
        stored.append(dict(raw_key=f"{SOURCE}|{KIND}|{at.isoformat()}|{book}", source=SOURCE, kind=KIND, query=query, fetched_at=at, status=status, leagues=leagues,
                           payload=zlib.compress(json.dumps(kept).encode(), 9), bytes=len(body), sha256=sha256(body).hexdigest()))
        if not isinstance(data, list):
            return stored, {}, f"{book}: status {status}"
        found[book] = at, kept
    return stored, found, None


def _part(bet: dict) -> str:
    """What a match can have one bet on: the match or a team, for corner_halves_model.py in one half."""
    return f"{bet['half']}_{bet['scope']}" if bet.get("half") else bet["scope"]


def place(db, matches: dict, found: dict, now: datetime, kind: goal_bets.Kind = goal_bets.FRESH, compare: Callable | None = None) -> list[dict]:
    """The first bet on each part of each match, and once that a match was compared without one. The goals have one part. compare: for the models that look at more than the two prices."""
    rules, pairs, done = kind.rules, paired({book: rows for book, (_, rows) in found.items()}, matches), {}
    if pairs:
        for r in db[kind.tips].find({"match_key": {"$in": sorted(pairs)}}, {"_id": 1, "match_key": 1}):
            done.setdefault(r["match_key"], set()).add(r["_id"])
    out = []
    for key, books in sorted(pairs.items()):
        m, name, at = matches[key], f"{rules.VERSION}:{key}", found[gm.BOOK][0]
        if not rules.LATEST <= m["start_time"] - at <= rules.EARLIEST:
            continue
        if compare:
            sharp = books[gm.JUDGE]
            result = {side: p["odds"] for side, p in lines(sharp, "result", ("all",)).get(("all", 0.), {}).items()}
            totals = [(line, *(two.get(side, {}).get("odds") for side in gm.SIDES["all"])) for (_, line), two in lines(sharp, gm.STAT, ("all",)).items()]
            options = compare(m, sharp.get("teams") or [], result, totals, lines(books[gm.BOOK], rules.STAT, rules.PARTS), lines(sharp, rules.STAT, rules.SHARP), at, found[gm.JUDGE][0])
        else:
            options = rules.compared(*(lines(books[book], rules.STAT, rules.PARTS) for book in (gm.BOOK, gm.JUDGE)), at, found[gm.JUDGE][0])
        if not options:
            continue
        parts = {part: [o for o in gm.options(options) if _part(o) == part] for part in rules.PARTS}
        bets = {name if len(rules.PARTS) == 1 else f"{name}:{part}": chosen for part, chosen in parts.items() if chosen}
        if not bets and key not in done:
            bets = {f"{name}:seen": []}
        number = books[gm.JUDGE]["number"]
        out += [dict(_id=_id, version=rules.VERSION if chosen else f"{rules.VERSION}_seen", match_key=key, stat_key=rules.STAT, stage=window((m["start_time"] - at).total_seconds() / 60), observed_at=at, created_at=now,
                     match_start_time=m["start_time"], bet365_id=books[gm.BOOK]["number"], pinnacle_id=int(number) if number.isdigit() else None, fixture_id=books[gm.BOOK]["fixture"], **{field: m.get(field) for field in MATCH},
                     compared=len(options), options=chosen, bet=chosen[0] if chosen else None) for _id, chosen in bets.items() if _id not in done.get(key, ())]
    return out


def _insert(db, table: str, rows: list[dict]) -> None:
    if rows:
        try:
            db[table].insert_many(rows, ordered=False)
        except BulkWriteError as error:  # another run may have stored the same bet first. That one stands.
            if any(e["code"] != 11000 for e in error.details["writeErrors"]):
                raise


def _form(db, matches: dict, now: datetime, write: bool, get) -> dict | None:
    """How the teams have played. The result files are read only when a match in the answers can have a bet."""
    rules = goal_bets.TEAM_CORNERS.rules
    if not any(m["league_key"] in team_corners.FILES and rules.FIRST <= m["start_time"] < rules.LAST for m in matches.values()):
        return None
    return team_corners.form_of(team_corners.read_files(db, now, store=write, get=get))


def run(db, key: str | None, now: datetime, *, write: bool, transport=fetch, clock=lambda: datetime.now(UTC), sleep=time.sleep, get=team_corners.download) -> tuple[dict, list[dict]]:
    """One round: decide, read, store, place. The answers are stored before the bets."""
    recent = list(db[RAW_OTHER_BOOKS].find({"source": SOURCE, "fetched_at": {"$gte": now - timedelta(days=1)}}, {"fetched_at": 1, "matches": 1}))
    last: dict = {}
    for r in sorted(recent, key=lambda r: utc(r["fetched_at"])):
        last |= {k: utc(r["fetched_at"]) for k in r.get("matches") or []}
    matches = linked(db, now)
    leagues = due(matches, last, now)
    report = dict(matches=len(matches), leagues=leagues, calls=0, left_today=None, compared=0, bets=0, corner_matches=0, corner_bets=0, team_matches=0, team_bets=0, half_matches=0, half_bets=0, shot_matches=0, shot_bets=0, problem=None)
    if not leagues:
        return report, []
    if not key:
        return {**report, "problem": "no key"}, []
    status, account, _ = _get(key, "/account", transport)
    if not isinstance(account, dict):
        return {**report, "problem": f"account: status {status}"}, []
    report["left_today"] = share(account, len(recent), now)
    if report["left_today"] < 2:
        return report, []
    stored, found, problem = read(db, key, leagues, transport=transport, clock=clock, sleep=sleep)
    # What was asked for counts as read, so that a match the source lacks is not asked for each hour. After a failure nothing does.
    asked = [] if problem else sorted(k for k, m in matches.items() if m["league_key"] in leagues)
    report |= dict(calls=len(stored), problem=problem)
    if write:
        db[RAW_OTHER_BOOKS].insert_many([{**r, "matches": asked} for r in stored])
    placed, out, form = clock(), [], None
    for kind, matches_compared, bets in ((goal_bets.FRESH, "compared", "bets"), (goal_bets.FRESH_CORNERS, "corner_matches", "corner_bets"), (goal_bets.TEAM_CORNERS, "team_matches", "team_bets"),
                                         (goal_bets.CORNER_HALVES, "half_matches", "half_bets"), (goal_bets.TEAM_SHOTS, "shot_matches", "shot_bets")):  # each is stored before the next is looked at
        if not found:
            break
        if kind in BY_FORM:
            try:
                there = {k: m for k, m in matches.items() if m["league_key"] in leagues}
                if form is None:
                    form = {}  # also when they cannot be read, so that they are asked for once
                    form = _form(db, there, placed, write, get) or {}
                rows = place(db, there, found, placed, kind, team_corners.comparison(db, form, placed, kind.rules)) if form else []
            except Exception as error:  # noqa: BLE001  the others are stored already, and the job says what failed
                report["problem"] = report["problem"] or f"{BY_FORM[kind]}: {type(error).__name__}"
                continue
        else:
            rows = place(db, matches, found, placed, kind)
        report |= {matches_compared: len({r["match_key"] for r in rows}), bets: sum(bool(r["bet"]) for r in rows)}
        if write:
            _insert(db, kind.tips, rows)
        out += rows
    return report, out
