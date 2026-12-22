"""120. Compare long and short team histories in five pre-match markets."""
from run_team_errors import ROOT, run
from ullebets_v2.ev_model.team_memory import forecast


def coverage(source, history, rows):
    return dict(archive_games=history.match_key.nunique(),
                extended=int((rows.candidate_games > rows.control_games).sum()),
                recent_median=rows.control_games.median(),
                longer_median=rows.candidate_games.median())


if __name__ == "__main__":
    run(forecast, ROOT / "data/v2/research_120", describe=coverage, with_counts=True)
