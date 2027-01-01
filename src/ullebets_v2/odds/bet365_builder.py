"""bet365's bet builder from Bet365Data at RapidAPI: every line on shots and shots on target for the match and each team, in the whole match and in each half.
Stores the answers and places no bets. Written on 31 December 2026 before the first reading.

One call holds one match, with every market bet365 has on it. The free plan has 300 calls a month for each account.
  early    12 to 36 hours before kickoff. Without shots in the answer the match is asked for again after AGAIN
  late     10 to 150 minutes before kickoff, of the matches that have an early reading, so that it is seen where bet365 moves, and of those with a bet on shots
  rest     what calls are left go to the other matches that start soon
  which    Premier League first, since only there bet365 has been seen to sell throw-ins, goal kicks and free kicks, then the leagues of team_shots_model.py, then the
           rest of LEAGUES, in each by sha256(match_key). Teams, odds, bets and results play no part, except that a match with a bet is read once near kickoff
  calls    an early reading is made only when there is a call for the late one too
  accounts every account with the plan is used, by the owner's decision on 31 December 2026. One that got the plan today is found within a day
Beside each answer: the match, how many lines on shots it has and the names of its markets, so that a market bet365 opens late can be found without unpacking.
team_shots_model.py and team_target_model.py take their last odds from the late reading, and the Backtest tab shows its lines (odds/backtest_lines.py).
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from hashlib import sha256
import json
from typing import Callable
import zlib

from ullebets_v2.ev_model import team_shots_model
from ullebets_v2.odds.other_books import BET365DATA, LATE, NOT_PLAYED, Accounts, fetch, open_accounts
from ullebets_v2.storage.bulk import upsert_rows
from ullebets_v2.storage.collections import CORNER_HALF_TIPS, DAILY_TIPS, FIXTURES_CANONICAL, OTHER_BOOK_LINKS, RAW_OTHER_BOOKS, TEAM_SHOT_TIPS, TEAM_TARGET_TIPS

EARLY, AGAIN = (timedelta(hours=12), timedelta(hours=36)), timedelta(hours=8)
TAB = "Bet Builder"
STATS = {"Total Shots": "totalShots", "Total Shots on Target": "shotsOnGoal"}
HALVES = {"Match": None, "1st Half": "first", "2nd Half": "second"}
APART = "\u00ac"  # between the names of the teams and between the parts of the match


def prices(payload: dict) -> list[dict]:
    """Every price on shots and shots on target before kickoff: stat, scope, half (None is the whole match), line, side, odds."""
    out = []
    for tab in payload.get("data") or []:
        if tab.get("tab") != TAB or tab.get("live"):
            continue
        teams = {"Both Teams Combined": "all", tab.get("home"): "home", tab.get("away"): "away"}
        for group in tab.get("mg") or []:
            if group.get("name") not in STATS:
                continue
            who, when = ((group.get(k) or "").split(APART) for k in ("ld", "rd"))
            for market in group.get("ma") or []:
                try:  # "2-1" is the third name of who and the second of when
                    team, half = (int(n) for n in market["ti"].split("-"))
                    scope, half, side = teams[who[team]], HALVES[when[half]], {"Over": "over", "Under": "under"}[market["name"]]
                except (KeyError, ValueError, IndexError, AttributeError):
                    continue
                for p in market.get("pa") or []:
                    try:
                        line, odds = float(p["HA"]), float(p["decimal"])
                    except (KeyError, TypeError, ValueError):
                        continue
                    if p.get("SU") != "1" and line % 1 == .5 and odds > 1:  # SU: not for sale just now
                        out.append(dict(stat=STATS[group["name"]], scope=scope, half=half, line=line, side=side, odds=odds))
    return out


def names(payload: dict) -> list[str]:
    return sorted({g["name"] for tab in payload.get("data") or [] for g in tab.get("mg") or [] if g.get("name")})


def last(db, match_key: str, low: datetime, high: datetime, stat: str) -> list[dict]:
    """The prices on the whole match in the newest answer in between, or none."""
    rows = [r for r in db[RAW_OTHER_BOOKS].find({"source": BET365DATA, "fetched_at": {"$gt": low, "$lte": high}, "match_key": match_key}, {"raw_key": 1, "fetched_at": 1, "lines": 1}) if r.get("lines")]
    if not rows:
        return []
    (raw,) = db[RAW_OTHER_BOOKS].find({"raw_key": max(rows, key=lambda r: r["fetched_at"])["raw_key"]}, {"payload": 1})
    return [p for p in prices(json.loads(zlib.decompress(raw["payload"]))) if p["stat"] == stat and p["half"] is None]


def _order(link: dict) -> tuple:
    return link["league_key"] != "premier-league", link["league_key"] not in team_shots_model.LEAGUES, sha256(link["match_key"].encode()).hexdigest()


def _read(accounts: Accounts, link: dict, kind: str) -> dict | None:
    """One call. The answer is among accounts.raw, with the match and what is in it written beside."""
    number = str(link["bet365_id"])
    found = accounts.get(f"/events/{number}", kind, FI=number)
    if not found:
        return None
    data, at = found
    row = next(r for r in accounts.raw if r["fetched_at"] == at and r["query"].get("FI") == number)
    sold = prices(data) if at < link["start_time"] else []
    row |= dict(match_key=link["match_key"], start_time=link["start_time"], lines=len({(p["stat"], p["scope"], p["half"], p["line"]) for p in sold}), markets=names(data))
    return row


def follow(db, keys: list[str], now: datetime, *, transport=fetch, clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> dict:
    links = {r["match_key"]: r for r in db[OTHER_BOOK_LINKS].find({"start_time": {"$gte": now + LATE[0], "$lte": now + EARLY[1]}}) if r.get("bet365_id")}
    where = {"match_key": {"$in": sorted(links)}}
    off = {f["match_key"] for f in db[FIXTURES_CANONICAL].find(where, {"match_key": 1, "status_type": 1}) if f.get("status_type") in NOT_PLAYED} if links else set()
    links = {k: r for k, r in links.items() if k not in off}
    early, late, empty = set(), set(), {}
    for r in db[RAW_OTHER_BOOKS].find({"source": BET365DATA, "fetched_at": {"$gte": now - EARLY[1]}}, {"match_key": 1, "kind": 1, "lines": 1, "fetched_at": 1}):
        if r["kind"] == "late":
            late.add(r["match_key"])
        elif r.get("lines"):
            early.add(r["match_key"])
        elif r["kind"] == "early":
            empty[r["match_key"]] = max(r["fetched_at"], empty.get(r["match_key"], r["fetched_at"]))
    left = {k: r["start_time"] - now for k, r in links.items()}
    soon = sorted((r for k, r in links.items() if left[k] <= LATE[1] and k not in late), key=_order)
    first = sorted((r for k, r in links.items() if left[k] >= EARLY[0] and k not in early and not (k in empty and now - empty[k] < AGAIN)), key=_order)
    bets = {r["match_key"] for name in (TEAM_SHOT_TIPS, TEAM_TARGET_TIPS, CORNER_HALF_TIPS, DAILY_TIPS) for r in db[name].find({"match_key": {"$in": [r["match_key"] for r in soon]}, "bet": {"$ne": None}}, {"match_key": 1})} if soon else set()
    owed = sum(k in early and k not in late and left[k] > LATE[1] for k in links)  # calls that wait for a late reading
    report = dict(due=dict(early=len(first), late=len(soon)), read=dict(early=0, late=0), without_shots=0, unreadable=0, calls=0, left_today=None, problem=None)
    if not first and not soon:
        return report
    accounts = open_accounts(db, BET365DATA, keys, now, transport=transport, clock=clock)
    accounts.new_first = True  # an account that has not told what it has left is asked first, or the calls could not be counted
    must = [r for r in soon if r["match_key"] in early | bets]
    for link, kind in (*((r, "late") for r in must), *((r, "early") for r in first), *((r, "late") for r in soon if r not in must)):
        kept = 0 if link in must else owed + (kind == "early")
        if accounts.budget is not None and accounts.budget <= kept:
            continue
        row = _read(accounts, link, kind)
        if row is None:
            if accounts.problem:
                break
            continue
        report["read"][kind] += 1
        report["without_shots"] += not row["lines"]
        report["unreadable"] += not row["lines"] and bool(STATS.keys() & set(row["markets"]))
        owed += kind == "early" and row["lines"] > 0
    if accounts.raw:
        upsert_rows(db[RAW_OTHER_BOOKS], accounts.raw, key_fields=("raw_key",), insert_only=True)
    report |= dict(calls=accounts.calls, left_today=accounts.budget, problem=accounts.problem)
    if all(s.problem == "no subscription" for s in accounts.each):
        report["failed"] = "no account has the plan"
    elif report["unreadable"] and report["unreadable"] == sum(report["read"].values()):
        report["failed"] = "bet365 sells shots, but no line could be read"
    return report
