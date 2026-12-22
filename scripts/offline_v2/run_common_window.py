"""117. Two price histories sampled using the same fixed operational horizon."""
from hashlib import sha256

import duckdb
import pandas as pd

from recover_archive_prices import ARCHIVE_HASH, OLD, ROOT, SNAPSHOTS
from run_earlier_season import predict_history, report_earlier
from run_player_signal import with_labels
from run_pressure import write_report
from run_style_matchup import DIGEST, sources
from ullebets_v2.ev_model.archive_prices import load_receipts
from ullebets_v2.ev_model.closing_transfer import archive_prices
from ullebets_v2.ev_model.common_window import earlier_quotes, first_anchors
from ullebets_v2.ev_model.count_distribution import replay
from ullebets_v2.ev_model.fixture_load import prepare
from ullebets_v2.ev_model.pressure import STATS

FOLDER = ROOT / "data/v2/research_117"


def openings():
    folder = ROOT / "data/derived/offline_v1/normalized"
    verified = ROOT / "data/v2/research_089/verified_counts.parquet"
    with duckdb.connect() as db:
        for name, path, digest in (("snapshots", folder / "market_snapshots.parquet", SNAPSHOTS),
                                   ("lines", folder / "market_lines.parquet", ARCHIVE_HASH),
                                   ("archive", verified, OLD)):
            if sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Unverified {name}")
            db.read_parquet(str(path)).create_view(name)
        load_receipts(db)
        receipts = earlier_quotes(db)
    return archive_prices(receipts, pd.read_parquet(verified).assign(period="ALL"))


def main():
    history, live, quotes, labels, data = sources()
    early = predict_history(history, openings(), set(quotes.match_key), prepare_features=prepare)
    quotes = first_anchors(quotes)
    frame, _ = prepare(history, live, quotes)
    predictions = replay(with_labels(frame, labels))
    FOLDER.mkdir(exist_ok=True)
    report_earlier(*early, folder=FOLDER / "early", price_digest=SNAPSHOTS)
    predictions.to_parquet(FOLDER / "predictions.parquet", index=False)
    targets = [stat for stat in STATS if stat in set(predictions.loc[predictions.y.notna(), "stat"])]
    audit = dict(history=len(history), live=len(live), supported=len(frame),
                 eligible=quotes.groupby("stat").match_key.nunique().to_dict(),
                 predicted=predictions.groupby("stat").match_key.nunique().to_dict(),
                 insufficient=[stat for stat in STATS if stat not in targets])
    write_report(predictions, data, audit, folder=FOLDER, input_digest=DIGEST, targets=targets)


if __name__ == "__main__":
    main()
