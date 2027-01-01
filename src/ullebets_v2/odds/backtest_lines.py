"""What the Backtest tab needs of every coming match, put together from the answers that other jobs have stored. Makes no call to a bookmaker. Everything in it can be made again.

The leagues followed for corners only (support/corner_leagues.py) are here since 1 January 2027. They have no match page, and it is Dagens spel (odds/daily_bets.py) that reads them.

  bet365   every line that ends in .5 on shots, shots on target, corners and cards, with the time it was read. For each statistic, period and team one answer is used and never a mix:
           the newest with at least FULL lines, else the newest. Bet365Data has all lines on shots, in the halves too, OddsPapi the corners in the halves, BetsAPI the rest
  corners  'Over 9' beside 'Exactly 9' is won by ten corners or more, which is over 9.5. 'Under 9' is under 8.5
  goals    what Pinnacle's odds say of both teams' goals
  pinnacle its lines on corners, the corner handicap and the first half
  ours     what the two teams' form says about corners, shots and shots on target, see ev_model/team_form.py. Missing where the model does not hold. None when a team plays another match
           first, but not for shots on target: 218 and the form were tried together there as they stood when the odds were read (413)
The result files are read again after FORM_AGAIN. A match that has started is never written again, so a finished match keeps what was known before it.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
import json
import zlib

from ullebets_v2.ev_model import goals_model as gm, team_corners_model, team_form, team_shots_model, team_target_model
from ullebets_v2.ev_model.average_model import goals_from_odds
from ullebets_v2.odds import bet365_builder, fresh_goals, goal_bets, team_corners
from ullebets_v2.odds.book_comparison import utc
from ullebets_v2.odds.other_books import BET365, BET365DATA, NOT_PLAYED
from ullebets_v2.storage.collections import BACKTEST_LINES, CORNER_MATCHES, FIXTURES_CANONICAL, OTHER_BOOK_LINKS, RAW_OTHER_BOOKS
from ullebets_v2.support.corner_leagues import CORNER_LEAGUES

AHEAD, KEPT, FORM_AGAIN, FULL = timedelta(days=4), timedelta(days=5), timedelta(hours=10), 3
NAMED = timedelta(hours=8)  # how far back Pinnacle's answers are searched
FORM = "form"
PERIODS = {None: "ALL", "first": "1ST", "second": "2ND"}
TEAM_LINES = {"team_shots": "totalShots", "team_shots_on_target": "shotsOnGoal", "team_corners": "cornerKicks"}
MATCH_LINES = {"match_shots": "totalShots", "match_shots_on_target": "shotsOnGoal", "corners_2_way": "cornerKicks", "number_of_cards_in_match": "yellowCards"}
WHOLE_NUMBERS = ("corners", "alternative_corners")  # sold with 'Exactly' beside


def _reader(wanted: str):
    def find(name: str, price: dict) -> tuple[str, float, str] | None:
        header = price.get("header")
        if TEAM_LINES.get(name) == wanted and header in gm.TEAM:
            side, line = str(price["handicap"]).split(" ", 1)
            found = gm.TEAM[header], gm.number(line), side.lower()
        elif MATCH_LINES.get(name) == wanted and header in ("Over", "Under"):
            found = "all", gm.number(price["name"]), header.lower()
        elif wanted == "cornerKicks" and name in WHOLE_NUMBERS and header in ("Over", "Under") and gm.number(price["name"]) % 1 == 0:
            found = "all", gm.number(price["name"]) + (.5 if header == "Over" else -.5), header.lower()
        else:
            return None
        return found if found[1] % 1 == .5 and found[1] > 0 else None
    return find


def _put(parts: dict, part: tuple, line: float, side: str, odds: float) -> None:
    two = parts.setdefault(part, {}).setdefault(line, {})
    two[side] = max(odds, two.get(side, 0.))  # the same line can be sold under two names


def from_betsapi(payload: dict) -> dict:
    """(statistic, period, scope) -> line -> side -> odds."""
    parts: dict = {}
    for stat in ("totalShots", "shotsOnGoal", "cornerKicks", "yellowCards"):
        for p in gm.prices_in(payload, _reader(stat)):
            _put(parts, (stat, "ALL", p["scope"]), p["line"], p["side"], p["odds"])
    return parts


def from_builder(payload: dict) -> dict:
    parts: dict = {}
    for p in bet365_builder.prices(payload):
        _put(parts, (p["stat"], PERIODS[p["half"]], p["scope"]), p["line"], p["side"], p["odds"])
    return parts


def from_oddspapi(row: dict) -> dict:
    """One match of an answer as odds/fresh_goals.py keeps it."""
    parts: dict = {}
    for stat, scope, line, side, odds, _ in row["prices"]:
        half, _, team = scope.rpartition("_")
        if stat in ("cornerKicks", "totalShots") and team in ("all", "home", "away") and line % 1 == .5:
            _put(parts, (stat, PERIODS[half or None], team), line, side, odds)
    return parts


def chosen(answers: list[tuple[datetime, dict]]) -> list[dict]:
    """One answer for each part. answers: when it was read, and its parts."""
    best: dict = {}
    for at, parts in answers:
        for part, lines in parts.items():
            size = sum(len(two) == 2 for two in lines.values()) >= FULL, at
            if part not in best or size > best[part][0]:
                best[part] = size, lines
    return [dict(stat=part[0], period=part[1], scope=part[2], at=size[1], rows=[[line, two.get("over"), two.get("under")] for line, two in sorted(lines.items())])
            for part, (size, lines) in sorted(best.items())]


def _bet365(db, links: dict, now: datetime) -> tuple[dict, dict]:
    """match_key -> the answers to read, and the OddsPapi answers that hold several matches."""
    numbers = {str(r["bet365_id"]): key for key, r in links.items() if r.get("bet365_id")}
    newest: dict = {}
    for source in (BET365, BET365DATA):
        for r in db[RAW_OTHER_BOOKS].find({"source": source, "fetched_at": {"$gte": now - KEPT}}, {"raw_key": 1, "query": 1, "fetched_at": 1, "lines": 1, "status": 1}):
            key = numbers.get(str((r.get("query") or {}).get("FI")))
            if not key or source == BET365DATA and not r.get("lines"):
                continue
            if (key, source) not in newest or utc(r["fetched_at"]) > utc(newest[key, source]["fetched_at"]):
                newest[key, source] = r
    together: dict = {}
    for r in db[RAW_OTHER_BOOKS].find({"source": fresh_goals.SOURCE, "fetched_at": {"$gte": now - KEPT}}, {"raw_key": 1, "query": 1, "fetched_at": 1, "matches": 1}):
        for key in set(r.get("matches") or []) & set(links) if (r.get("query") or {}).get("bookmaker") == gm.BOOK else ():
            if key not in together or utc(r["fetched_at"]) > utc(together[key]["fetched_at"]):
                together[key] = r
    return newest, together


def _payloads(db, keys: list[str]) -> dict:
    return {r["raw_key"]: json.loads(zlib.decompress(r["payload"])) for n in range(0, len(keys), 20)
            for r in db[RAW_OTHER_BOOKS].find({"raw_key": {"$in": keys[n:n + 20]}}, {"raw_key": 1, "payload": 1}) if r.get("payload")}


def _pinnacle(db, matches: dict, links: dict, now: datetime) -> dict:
    """match_key -> goals, corners and Pinnacle's number from the newest answer that has the match."""
    numbers, out = {key: r["pinnacle_id"] for key, r in links.items() if r.get("pinnacle_id")}, {}
    for at, call, corners in sorted(goal_bets.calls(db, now - NAMED, now, goal_bets.CORNERS), key=lambda c: c[0], reverse=True):
        for key, event in goal_bets.events(call, {k: m for k, m in matches.items() if k not in out}, numbers).items():
            prices = gm.pinnacle_prices(call[event])
            three = prices.get(("result", 0.), {})
            goals = goals_from_odds(dict(zip("1X2", (three.get(side) for side in gm.SIDES["result"]))), [(line, two.get("over"), two.get("under")) for (scope, line), two in prices.items() if scope == "all"])
            sold = goal_bets.CORNERS.rules.pinnacle_prices(corners[event]) | team_corners_model.pinnacle_prices(corners[event]) if event in corners else {}
            # In the corner handicap, gap, over is the home side. half is the first half
            named = [({"handicap": "gap", "half": "first_all"}.get(scope, scope), line, two.get("home") or two.get("over"), two.get("away") or two.get("under")) for (scope, line), two in sorted(sold.items())]
            out[key] = dict(id=event, at=at, goals=goals, corners=[list(row) for row in named])
    return out


def _form(db, now: datetime, write: bool, get) -> dict:
    kept = db[BACKTEST_LINES].find_one({"_id": FORM})
    said = json.loads(kept["form"]) if kept and now - utc(kept["made_at"]) < FORM_AGAIN else {}
    if "targets" not in said:  # also one that was kept before the shots on target were added
        form = team_corners.form_of(team_corners.read_files(db, now, store=write, get=get))
        listed = lambda f: dict(level=f["level"], teams=[[*team, *v] for team, v in f["teams"].items()])  # noqa: E731
        said = dict(listed(form), shots=listed(form["shots"]), targets=listed(form["targets"]))
        if write:
            db[BACKTEST_LINES].replace_one({"_id": FORM}, dict(_id=FORM, made_at=now, form=json.dumps(said)), upsert=True)
    named = lambda f: dict(level=f["level"], teams={(land, name): (a, d) for land, name, a, d in f["teams"]})  # noqa: E731
    return dict(named(said), shots=named(said["shots"]), targets=named(said["targets"]))


def _ours(match: dict, form: dict, goals, others: list[dict], now: datetime) -> dict:
    """What the form says. A statistic is missing where the model does not hold, and None where it may not be used for this match."""
    file, names = team_corners.FILES.get(match["league_key"]), team_form.frozen()["names"]
    if file is None:
        return {}
    who = [names.get(str(number)) for number in match.get("teams") or [str(match.get(f"{side}_team_key") or "").rpartition(":")[2] for side in ("home", "away")]]
    twice = team_corners_model.busy(dict(match_key=match["match_key"], start=match["start_time"], home=match["home_team_name"], away=match["away_team_name"]), others, now)
    out = {}
    for stat, said, leagues, rules in (("cornerKicks", team_form.corners, team_corners.FILES, team_corners_model), ("totalShots", team_form.shots, team_shots_model.LEAGUES, team_shots_model)):
        if match["league_key"] in leagues and match["start_time"] < rules.LAST:
            count = None if twice or goals is None or None in who else said(form, file, who[0][1], who[1][1], goals)
            out[stat] = list(count) if count else None
    if goals and None not in who and match["start_time"] < team_target_model.LAST and (count := team_form.targets(form, file, who[0][1], who[1][1], goals)):
        out[team_target_model.STAT] = list(count)
    if match["league_key"] in CORNER_LEAGUES and (goals is None or None in who or not twice and not out.get("cornerKicks")):  # the corner model makes no bet on teams it does not know, and without ours Dagens spel makes none either
        return {}
    return out


def _coming(db, now: datetime) -> tuple[dict, dict]:
    """match_key -> the match, and match_key -> its numbers at the bookmakers. The leagues followed for corners keep theirs with the match."""
    when = {"start_time": {"$gt": now, "$lte": now + AHEAD}}
    matches = {f["match_key"]: {**f, "start_time": utc(f["start_time"])} for name in (CORNER_MATCHES, FIXTURES_CANONICAL) for f in db[name].find(when) if f.get("status_type") not in NOT_PLAYED}
    links = {r["match_key"]: r for r in db[OTHER_BOOK_LINKS].find({"match_key": {"$in": sorted(matches)}})} if matches else {}
    return matches, {key: m for key, m in matches.items() if m["league_key"] in CORNER_LEAGUES} | links


def build(db, now: datetime, *, write: bool, get=team_corners.download) -> tuple[dict, list[dict]]:
    """One document for each coming match. The report says what was found, and problem what went wrong with the form, which stops nothing else."""
    matches, links = _coming(db, now)
    report = dict(matches=len(matches), corner_leagues=sum(m["league_key"] in CORNER_LEAGUES for m in matches.values()), with_bet365=0, with_halves=0, with_goals=0, with_corners=0, with_form=0, problem=None)
    if not matches:
        return report, []
    newest, together = _bet365(db, links, now)
    payloads = _payloads(db, sorted({r["raw_key"] for r in (*newest.values(), *together.values())}))
    sharp = _pinnacle(db, matches, links, now)
    try:
        form = _form(db, now, write, get)
    except Exception as error:  # noqa: BLE001  the odds and 218 are worth having without it
        form, report["problem"] = None, f"form: {type(error).__name__}"
    leagues = {league: team_corners.around(db, league, now) for league in {m["league_key"] for m in matches.values()} & set(team_corners.FILES)} if form else {}
    rows = []
    for key, match in sorted(matches.items()):
        answers = [(utc(r["fetched_at"]), (from_builder if source == BET365DATA else from_betsapi)(payloads[r["raw_key"]])) for (k, source), r in newest.items() if k == key and r["raw_key"] in payloads]
        if (r := together.get(key)) and r["raw_key"] in payloads:
            found = [one for one in payloads[r["raw_key"]] if one["number"] == str(links[key].get("bet365_id") or "") and abs(datetime.fromisoformat(one["start"]).replace(tzinfo=UTC) - match["start_time"]) <= timedelta(minutes=15)]
            answers += [(utc(r["fetched_at"]), from_oddspapi(one)) for one in found]
            if match["league_key"] in CORNER_LEAGUES and found and not match.get("teams"):  # stored before the numbers were kept with the match. OddsPapi uses the same
                match = {**match, "teams": found[0].get("teams")}
        said = sharp.get(key) or {}
        ours = _ours(match, form, said.get("goals"), leagues.get(match["league_key"], []), now) if form else {}
        row = dict(_id=key, match_key=key, start_time=match["start_time"], made_at=now, bet365=chosen(answers), goals=said.get("goals"), pinnacle=said.get("corners") or [], pinnacle_at=said.get("at"), pinnacle_id=said.get("id"), ours=ours)
        report["with_bet365"] += bool(row["bet365"])
        report["with_halves"] += any(part["period"] != "ALL" for part in row["bet365"])
        report["with_goals"] += bool(row["goals"])
        report["with_corners"] += bool(row["pinnacle"])
        report["with_form"] += any(ours.values())
        rows.append(row)
        if write:
            db[BACKTEST_LINES].replace_one({"_id": key}, row, upsert=True)
    return report, rows
