"""105. Fixed interaction model using 089 and 091 verified counts."""
import pandas as pd

from capture_style_matchup import FILE, FOLDER
from run_outcome_evidence import audited
from run_player_signal import with_labels
from run_pressure import archive, live_details, write_report
from ullebets_v2.ev_model.pressure import DAY, complete, features, replay
from ullebets_v2.ev_model.style_matchup import ADDITIONAL, score

DIGEST = "b30bf4422aa05dff88d5744c1d1c4d42222160abe9040efee63460ab9ec7b8e7"


def sources():
    data, status = audited()
    labels = [r for r in data["counts"] if status[r["match_key"]] == "verified"]
    live = complete(pd.DataFrame(labels), live_details(file=FILE, digest=DIGEST), extra_fields=ADDITIONAL)
    history = archive(extra_fields=ADDITIONAL)
    quotes = pd.DataFrame(data["prices"])
    quotes["day"] = quotes.observed // DAY * DAY
    return history, live, quotes, labels, data


def main():
    history, live, quotes, labels, data = sources()
    print(len(history), len(live), flush=True)
    scores, n, fraction = score(history, live, quotes)
    frame = features(quotes, scores)
    predictions = replay(with_labels(frame, labels))
    predictions.to_parquet(FOLDER / "predictions.parquet", index=False)
    audit = dict(history=len(history), live=len(live), training_teams=n, supported=len(frame),
                 explained_variance=fraction)
    write_report(predictions, data, audit, folder=FOLDER, input_digest=DIGEST)


if __name__ == "__main__":
    main()
