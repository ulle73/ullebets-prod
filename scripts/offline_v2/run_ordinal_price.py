"""119. Ordered thresholds versus binary grades at the same market price."""
from run_role_history import MISSING, coverage, missing_keys
from run_team_errors import ROOT, run
from ullebets_v2.ev_model.ordinal_price import first_balanced, forecast


def describe(source, history, rows):
    seed = first_balanced(history)
    audit = dict(archive_matches=seed.match_key.nunique(), archive_rows=len(seed),
                 train_min=int(rows.train_matches.min()), train_max=int(rows.train_matches.max()))
    if rows.stat.iloc[0] == "totalShots":
        recovered = rows[rows.key.isin(missing_keys(source["prices"]))]
        audit.update(missing_digest=MISSING, missing_scored=coverage(recovered),
                     missing_graded=coverage(recovered[recovered.y.notna()]))
    return audit


if __name__ == "__main__":
    run(forecast, ROOT / "data/v2/research_119", describe=describe)
