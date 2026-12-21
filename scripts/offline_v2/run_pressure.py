"""092. Frozen multiseason count models, daily pre-match updates to profiles."""
from hashlib import sha256
import json

import duckdb
import pandas as pd

from capture_pressure import CAPTURE, EXTRA, FILE, FOLDER, ROOT, audited
from run_player_signal import with_labels
from run_price_coherence import STATS, evaluate, select, settle
from strength_data import ARCHIVE
from ullebets_v2.ev_model.pressure import DAY, complete, features, replay, trees
from ullebets_v2.ev_model.price_coherence import compare_closes

OLD = "d4d2d763c3c494225278bef63a12502b68f5117a5dc678bd040516aefabdea64"
DIGEST = "c5976a25ae508a071eb946f31db48b5a514ede3d12abe96ca21f29d515cb4dfa"


def archive():
    base = ROOT / "data/v2/research_089/verified_counts.parquet"
    if sha256(base.read_bytes()).hexdigest() != OLD:
        raise ValueError("Unverified archive")
    counts = pd.read_parquet(base)
    return complete(counts, archive_details(counts))


def archive_details(counts):
    path = ROOT / "data/derived/offline_v1/normalized/team_stats_long.parquet"
    if sha256(path.read_bytes()).hexdigest() != ARCHIVE["team_stats_long"]:
        raise ValueError("Unverified archive")
    with duckdb.connect() as db:
        db.read_parquet(str(path)).create_view("stats")
        db.register("matches", counts[["match_key", "start"]].drop_duplicates())
        extra = db.sql("""
            SELECT match_key, stat_item_key as stat, period, team_value as h, opponent_value as a
            FROM stats JOIN matches ON match_key='sofascore:' || match_id AND start=kickoff_ts
            WHERE period IN ('ALL','1ST','2ND') AND team_role='home' AND stat_item_key IN $1
        """, params=[list(EXTRA)]).df()
    return extra


def live_details():
    payload = FILE.read_bytes()
    batch = json.loads(payload)
    if sha256(payload).hexdigest() != DIGEST or batch["evidence"] != CAPTURE:
        raise ValueError("Bad supplementary statistics")
    return pd.DataFrame([dict(row, match_key=k) for k, rows in batch["rows"].items() for row in rows])


def main():
    data, status = audited()
    labels = [r for r in data["counts"] if status[r["match_key"]] == "verified"]
    live = complete(pd.DataFrame(labels), live_details())
    history = archive()
    quotes = pd.DataFrame(data["prices"])
    quotes["day"] = quotes.observed // DAY * DAY
    scores, n = trees(history, live, quotes)
    frame = features(quotes, scores)
    predictions = replay(with_labels(frame, labels))
    predictions.to_parquet(FOLDER / "predictions.parquet", index=False)
    audit = dict(history=len(history), live=len(live), training_teams=n, supported=len(frame))
    write_report(predictions, data, audit)


def write_report(predictions, data, audit, *, folder=FOLDER, input_digest=DIGEST):
    picks = select(predictions)
    closes = pd.DataFrame(data["closes"])
    settled = settle(picks, closes, data["until"])
    priced = compare_closes(picks, closes, data["until"])
    metrics = {stat: evaluate(predictions[predictions.stat == stat], settled[settled.stat == stat],
                              data["until"]) for stat in STATS}
    for stat, group in priced.groupby("stat"):
        early = group[group.start - group.decision >= 900]
        metrics[stat]["price_only"] = dict(
            picks=len(group), official=int(group.clv.count()), early=len(early),
            early_official=int(early.clv.count()),
            mean_clv=group.clv.mean() if group.clv.count() else None)
    content = json.dumps(dict(input_digest=input_digest, archive=OLD, evidence=CAPTURE, audit=audit,
                              results=metrics), indent=2, allow_nan=False)
    priced.to_parquet(folder / "priced.parquet", index=False)
    settled.to_parquet(folder / "settled.parquet", index=False)
    (folder / "report.json").write_text(content, encoding="utf-8")
    print(content)


if __name__ == "__main__":
    main()
