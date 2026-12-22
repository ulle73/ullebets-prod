"""112. Test dispersion and within-fixture covariance beyond both 105 means."""
from run_player_signal import with_labels
from run_pressure import write_report
from run_style_matchup import DIGEST, FOLDER as PRIOR, sources
from ullebets_v2.ev_model.count_distribution import prepare, replay

FOLDER = PRIOR.parent / "research_112"


def main():
    history, live, quotes, labels, data = sources()
    frame, held = prepare(history, live, quotes)
    predictions = replay(with_labels(frame, labels))
    FOLDER.mkdir(exist_ok=True)
    held.to_parquet(FOLDER / "held.parquet", index=False)
    predictions.to_parquet(FOLDER / "predictions.parquet", index=False)
    audit = dict(history=len(history), live=len(live), held=held.match_key.nunique(), supported=len(frame))
    write_report(predictions, data, audit, folder=FOLDER, input_digest=DIGEST)


if __name__ == "__main__":
    main()
