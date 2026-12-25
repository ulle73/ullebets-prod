"""Read-only copy of everything we already store, to data/v2/research (ignored by git).

Only reads `app` and `ullebets_v2`. Nothing is written to the database and nothing is
fetched from outside. Tables: meta, stats, ref_odds, shots, incidents, kambi, fixtures.
"""
from __future__ import annotations

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import os
from pathlib import Path
import sys
import time
import warnings

import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from ullebets_v2.config import V2Config
from ullebets_v2.ev_model.training_archive import epoch
from ullebets_v2.storage.mongo import get_database

FOLDER = ROOT / os.environ.get("RESEARCH_DATA", "data/v2/research")
as_list = lambda x: [q for q in x if isinstance(q, dict)] if isinstance(x, list) else []
as_dict = lambda x: x if isinstance(x, dict) else {}
SHOT = ("isHome", "shotType", "situation", "bodyPart", "goalMouthLocation", "xg", "xgot", "time", "addedTime",
        "timeSeconds", "playerCoordinates", "id")


def shot_projection(prefix):
    return {**{f"{prefix}{k}": 1 for k in SHOT}, f"{prefix}player.id": 1, f"{prefix}player.position": 1,
            f"{prefix}goalkeeper.id": 1}


INCIDENT = ("incidentType", "incidentClass", "time", "addedTime", "timeSeconds", "isHome", "homeScore", "awayScore",
            "reason", "length", "text", "injury", "from")


def incident_projection(prefix):
    return {**{f"{prefix}{k}": 1 for k in INCIDENT}, **{f"{prefix}{p}.id": 1 for p in ("player", "playerIn", "playerOut")},
            **{f"{prefix}{p}.position": 1 for p in ("player", "playerIn", "playerOut")}}


def chunks(collection, query, projection, size, workers=6):
    ids = [r["_id"] for r in collection.find(query, {"_id": 1})]
    parts = [ids[i:i + size] for i in range(0, len(ids), size)]
    with ThreadPoolExecutor(workers) as pool:
        for rows in pool.map(lambda part: list(collection.find({"_id": {"$in": part}}, projection)), parts):
            yield from rows


def number(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def odds(x):
    try:
        return float(1 + Fraction(x))
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def stat_rows(key, statistics):
    for period in as_list(statistics):
        for group in as_list(period.get("groups")):
            for item in as_list(group.get("statisticsItems")):
                yield (key, period.get("period"), item.get("key") or item.get("name"), number(item.get("homeValue")),
                       number(item.get("awayValue")), number(item.get("homeTotal")), number(item.get("awayTotal")))


def shot_rows(key, shots):
    for s in as_list(shots):
        place = as_dict(s.get("playerCoordinates"))
        yield (key, s.get("id"), s.get("isHome"), s.get("shotType"), s.get("situation"), s.get("bodyPart"), number(s.get("xg")),
               number(s.get("xgot")), number(s.get("time")), number(s.get("addedTime")), number(s.get("timeSeconds")),
               number(place.get("x")), number(place.get("y")), as_dict(s.get("player")).get("id"),
               as_dict(s.get("player")).get("position"), as_dict(s.get("goalkeeper")).get("id"))


def incident_rows(key, incidents):
    for i in as_list(incidents):
        yield (key, i.get("incidentType"), i.get("incidentClass"), number(i.get("time")), number(i.get("addedTime")),
               i.get("isHome"), number(i.get("homeScore")), number(i.get("awayScore")), i.get("reason"), number(i.get("length")),
               i.get("text"), i.get("injury"), as_dict(i.get("player")).get("id"), as_dict(i.get("playerIn")).get("id"),
               as_dict(i.get("playerOut")).get("id"), as_dict(i.get("player")).get("position"))


STATS = ["match_key", "period", "key", "home", "away", "home_total", "away_total"]
SHOTS = ["match_key", "shot_id", "is_home", "type", "situation", "body", "xg", "xgot", "time", "added", "seconds", "x", "y",
         "player", "position", "keeper"]
INCIDENTS = ["match_key", "type", "klass", "time", "added", "is_home", "home_score", "away_score", "reason", "length", "text",
             "injury", "player", "player_in", "player_out", "position"]
ODDS = ["match_key", "market", "period", "line", "choice", "open", "close", "suspended", "saved"]
META = ["match_key", "start", "home", "away", "home_name", "away_name", "home_score", "away_score", "saved", "origin",
        "statistics", "shots", "incidents", "odds"]


def frame(rows, columns, unique=None):
    out = pd.DataFrame(rows, columns=columns)
    for c in out.columns:
        if out[c].dtype == object and c not in ("is_home", "suspended", "injury"):
            out[c] = out[c].where(out[c].isna(), out[c].astype(str))
        elif out[c].dtype == object:
            out[c] = out[c].astype("boolean")
    return out.drop_duplicates(unique) if unique else out.drop_duplicates()


def save(name, table):
    table.to_parquet(FOLDER / f"{name}.parquet", index=False)
    print(f"{name}: {len(table)} rows, {table.match_key.nunique() if 'match_key' in table else '-'} matches", flush=True)


def team(db):
    """Best stored copy per match: the one with most evidence."""
    fields = {f"full.{k}": 1 for k in ("matchId", "timestamp", "savedAt", "homeTeamId", "awayTeamId", "homeTeamName", "awayTeamName",
                                       "homeScore", "awayScore", "matchDetails.statistics")}
    fields.update(shot_projection("full.shotmap."))
    fields.update(incident_projection("full.incidents."))
    fields.update({f"full.odds.markets.{k}": 1 for k in ("marketName", "marketPeriod", "isLive", "choiceGroup", "suspended",
                                                         "choices.name", "choices.initialFractionalValue", "choices.fractionalValue")})
    best = {}
    for doc in chunks(db.client["app"]["teamstats"], {}, fields, 8):
        for r in as_list(doc.get("full")):
            if r.get("matchId") is None:
                continue
            key = f"sofascore:{r['matchId']}"
            parts = dict(stats=list(stat_rows(key, as_dict(r.get("matchDetails")).get("statistics"))), shots=list(shot_rows(key, r.get("shotmap"))),
                         incidents=list(incident_rows(key, r.get("incidents"))), odds=[])
            saved = epoch(r["savedAt"]) if r.get("savedAt") else None
            for m in as_list(as_dict(r.get("odds")).get("markets")):
                if m.get("isLive"):
                    continue
                for c in as_list(m.get("choices")):
                    parts["odds"].append((key, m.get("marketName"), m.get("marketPeriod"), m.get("choiceGroup"), c.get("name"),
                                          odds(c.get("initialFractionalValue")), odds(c.get("fractionalValue")), m.get("suspended"), saved))
            slot = best.setdefault(key, dict(meta=None, **{k: [] for k in parts}))
            if slot["meta"] is None or (r.get("homeTeamId") and not slot["meta"][2]):
                slot["meta"] = [key, number(r.get("timestamp")), r.get("homeTeamId"), r.get("awayTeamId"), r.get("homeTeamName"), r.get("awayTeamName"),
                                number(r.get("homeScore")), number(r.get("awayScore")), saved, "app"]
            for name, rows in parts.items():
                if len(rows) > len(slot[name]):
                    slot[name] = rows
    return best


def v2(db):
    best = defaultdict(lambda: dict(meta=None, stats=[], shots=[], incidents=[], odds=[]))
    for r in db["match_results_canonical"].find({}):
        key = r["match_key"]
        ids = [str(r.get(f"{s}_team_key") or "").partition(":")[2] or None for s in ("home", "away")]
        best[key]["meta"] = [key, epoch(r["start_time"]) if r.get("start_time") else None, *ids, r.get("home_team_name"), r.get("away_team_name"),
                             number(r.get("home_score")), number(r.get("away_score")), epoch(r["fetched_at"]) if r.get("fetched_at") else None, "v2"]
    jobs = (("raw_match_statistics", "stats", lambda k, p: stat_rows(k, as_dict(p).get("statistics")), {"match_key": 1, "payload.statistics": 1}),
            ("raw_shotmaps", "shots", shot_rows, {"match_key": 1, **shot_projection("payload.")}),
            ("raw_incidents", "incidents", incident_rows, {"match_key": 1, **incident_projection("payload.")}))
    for collection, name, read, fields in jobs:
        for doc in chunks(db[collection], {}, fields, 50):
            rows = list(read(doc["match_key"], doc.get("payload")))
            if len(rows) > len(best[doc["match_key"]][name]):
                best[doc["match_key"]][name] = rows
    return best


def kambi(db):
    """Every market in every stored pre-match capture from our own Kambi archive."""
    out, columns = [], ["match_key", "event", "observed", "offer", "criterion_id", "criterion", "lifetime", "offer_type", "main",
                        "side", "label", "participant", "line", "odds", "changed"]
    fields = {"match_key": 1, "event_id": 1, "fetched_at": 1}
    for k in ("id", "criterion.id", "criterion.englishLabel", "criterion.label", "criterion.lifetime", "betOfferType.englishName", "tags",
              "outcomes.type", "outcomes.englishLabel", "outcomes.label", "outcomes.participant", "outcomes.line", "outcomes.odds", "outcomes.changedDate", "outcomes.status"):
        fields[f"payload.betOffers.{k}"] = 1
    n, part = 0, 0
    for doc in chunks(db["raw_odds_kambi"], {"payload_kind": "event_odds"}, fields, 20, workers=5):
        observed = epoch(doc["fetched_at"])
        for offer in as_list(as_dict(doc.get("payload")).get("betOffers")):
            c = as_dict(offer.get("criterion"))
            for o in as_list(offer.get("outcomes")):
                if o.get("odds") is None or o.get("status") not in (None, "OPEN"):
                    continue
                out.append((doc.get("match_key"), doc.get("event_id"), observed, offer.get("id"), c.get("id"), c.get("englishLabel") or c.get("label"),
                            c.get("lifetime"), as_dict(offer.get("betOfferType")).get("englishName"), "MAIN" in (offer.get("tags") or []), o.get("type"),
                            o.get("englishLabel") or o.get("label"), o.get("participant"), None if o.get("line") is None else o["line"] / 1000,
                            o["odds"] / 1000, epoch(o["changedDate"].replace("Z", "+00:00")) if o.get("changedDate") else None))
        n += 1
        if len(out) > 1_500_000:
            pd.DataFrame(out, columns=columns).astype({k: "string" for k in ("match_key", "event", "criterion", "lifetime", "offer_type", "side", "label", "participant")}
                                                      ).to_parquet(FOLDER / f"kambi_{part}.parquet", index=False)
            print(f"kambi part {part}, {n} captures", flush=True)
            out, part = [], part + 1
    pd.DataFrame(out, columns=columns).astype({k: "string" for k in ("match_key", "event", "criterion", "lifetime", "offer_type", "side", "label", "participant")}
                                              ).to_parquet(FOLDER / f"kambi_{part}.parquet", index=False)
    print(f"kambi: {n} captures in {part + 1} files", flush=True)


def tournaments(db):
    """Tournament, round and season for every fixture we have seen in a schedule."""
    rows = {}

    def add(m, seen):
        t, u, r = as_dict(m.get("tournament")), as_dict(as_dict(m.get("tournament")).get("uniqueTournament")), as_dict(m.get("roundInfo"))
        home, away = as_dict(m.get("homeTeam")), as_dict(m.get("awayTeam"))
        if m.get("id") is None:
            return
        rows[f"sofascore:{m['id']}"] = (f"sofascore:{m['id']}", number(m.get("startTimestamp")), u.get("id"), u.get("name") or t.get("name"), u.get("slug") or t.get("slug"),
                                        as_dict(t.get("category")).get("name"), as_dict(m.get("season")).get("year"), number(r.get("round")), r.get("name"),
                                        home.get("id"), away.get("id"), home.get("name"), away.get("name"), as_dict(m.get("status")).get("type"), seen)

    for doc in chunks(db.client["app"]["match-for-date"], {}, None, 10):
        for day in as_list(doc.get("full")):
            for m in as_list(day.get("matches")):
                add(m, "app")
    for doc in chunks(db["raw_fixtures"], {}, {"payload.matches": 1}, 40):
        for m in as_list(as_dict(doc.get("payload")).get("matches")):
            add(m, "v2")
    columns = ["match_key", "start", "tournament_id", "tournament", "slug", "country", "season", "round", "round_name", "home", "away", "home_name", "away_name", "status", "origin"]
    return frame(list(rows.values()), columns, ["match_key"])


def main():
    FOLDER.mkdir(parents=True, exist_ok=True)
    wanted = set(sys.argv[1:]) or {"matches", "fixtures", "kambi"}
    db = get_database(V2Config.from_env(ROOT))
    begin = time.time()
    try:
        if "matches" in wanted:
            old, new = team(db), v2(db)
            print(f"loaded {len(old)} + {len(new)} matches in {time.time() - begin:.0f}s", flush=True)
            merged = {}
            for key in sorted(old.keys() | new.keys()):
                a, b = old.get(key), new.get(key)
                if a and b:
                    slot = {k: max((b[k], a[k]), key=len) for k in ("stats", "shots", "incidents", "odds")}
                    slot["meta"] = [*(b["meta"] or a["meta"])[:-1], "both"]
                else:
                    slot = a or b
                merged[key] = slot
            meta = [(*s["meta"], len(s["stats"]), len(s["shots"]), len(s["incidents"]), len(s["odds"])) for s in merged.values() if s["meta"]]
            save("meta", frame(meta, META, ["match_key"]))
            for name, columns in (("stats", STATS), ("shots", SHOTS), ("incidents", INCIDENTS), ("odds", ODDS)):
                rows = [r for s in merged.values() for r in s[name]]
                unique = ["match_key", "period", "key"] if name == "stats" else ["match_key", "shot_id"] if name == "shots" else None
                save("ref_odds" if name == "odds" else name, frame(rows, columns, unique))
        if "fixtures" in wanted:
            save("fixtures", tournaments(db))
        if "kambi" in wanted:
            kambi(db)
    finally:
        db.client.close()
    print(f"done in {time.time() - begin:.0f}s")


if __name__ == "__main__":
    main()
