"""106. Use archive-only time-split calibration of the 105 count models."""
from run_closing_transfer import HISTORY, ROOT, archive
from run_player_signal import with_labels
from run_pressure import write_report
from run_style_matchup import DIGEST, sources
from ullebets_v2.ev_model.style_transfer import first_prices, profiles, transfer

FOLDER = ROOT / "data/v2/research_106"


def main():
    history, live, quotes, labels, data = sources()
    seed = first_prices(archive())
    train, test, n, fraction = profiles(history, live, seed, quotes)
    predictions = with_labels(transfer(train, test), labels)
    FOLDER.mkdir(parents=True, exist_ok=True)
    predictions.to_parquet(FOLDER / "predictions.parquet", index=False)
    audit = dict(history=len(history), live=len(live), training_teams=n, training_prices=HISTORY,
                 supported=len(test), explained_variance=fraction,
                 seed=train.groupby("stat").agg({"key": "size", "match_key": "nunique"}).to_dict())
    write_report(predictions, data, audit, folder=FOLDER, input_digest=DIGEST)


if __name__ == "__main__":
    main()
