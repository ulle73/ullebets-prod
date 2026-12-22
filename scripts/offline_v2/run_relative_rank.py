"""110. Conditional within-match comparison using the 105 pressure inputs."""
from run_player_signal import with_labels
from run_pressure import write_report
from run_style_matchup import DIGEST, FOLDER as PRIOR, sources
from ullebets_v2.ev_model.pressure import features
from ullebets_v2.ev_model.relative_rank import replay
from ullebets_v2.ev_model.style_matchup import score

FOLDER = PRIOR.parent / "research_110"


def main():
    history, live, quotes, labels, data = sources()
    scores, n, fraction = score(history, live, quotes)
    frame = features(quotes, scores)
    predictions = replay(with_labels(frame, labels))
    FOLDER.mkdir(exist_ok=True)
    predictions.to_parquet(FOLDER / "predictions.parquet", index=False)
    audit = dict(history=len(history), live=len(live), training_teams=n,
                 explained_variance=fraction, supported=len(frame))
    write_report(predictions, data, audit, folder=FOLDER, input_digest=DIGEST)


if __name__ == "__main__":
    main()
