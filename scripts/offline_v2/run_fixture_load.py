"""115. Check schedule interactions on both fixed price universes."""
from run_earlier_season import archive, predict_history, report_earlier
from run_player_signal import with_labels
from run_pressure import write_report
from run_style_matchup import DIGEST, FOLDER as PRIOR, sources
from ullebets_v2.ev_model.count_distribution import replay
from ullebets_v2.ev_model.fixture_load import prepare

FOLDER = PRIOR.parent / "research_115"


def main():
    history, live, quotes, labels, data = sources()
    frame, _ = prepare(history, live, quotes)
    predictions = replay(with_labels(frame, labels))
    early = predict_history(history, archive(), set(quotes.match_key), prepare_features=prepare)
    FOLDER.mkdir(exist_ok=True)
    report_earlier(*early, folder=FOLDER / "early")
    predictions.to_parquet(FOLDER / "predictions.parquet", index=False)
    audit = dict(history=len(history), live=len(live), supported=len(frame))
    write_report(predictions, data, audit, folder=FOLDER, input_digest=DIGEST)


if __name__ == "__main__":
    main()
