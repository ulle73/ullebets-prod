import numpy as np
import pandas as pd
import pytest

from ullebets_v2.ev_model.margin_stress import margins, reprice, stress


def quote(name, month, margin, time=0, **kwargs):
    start = pd.Timestamp(f"2026-{month}-15T00:00Z").timestamp()
    row = dict(key=f"{name}-{time}", match_key=name, period="2ND", stat="cornerKicks", scope="all",
               offer=name, observed=start - 7200 + time, decision=start - 7190 + time,
               start=start, line=4.5, price=.5, candidate=.45,
               odds=2 / (1 + margin), under=2 / (1 + margin), y=0.)
    return {**row, **kwargs}


def test_one_match_one_vote_and_all_earlier_picks_kept_under_higher_costs():
    frame = pd.DataFrame([quote("first", "08", .08), quote("second", "08", .08, y=np.nan),
                          quote("dec", "12", .12), quote("d2", "12", .16),
                          quote("d2", "12", .16, 300), quote("d2", "12", .16, 600)])
    picks, stats = stress(frame, "2026-12")
    assert set(picks.match_key) == {"first", "second"}
    assert stats["repeated"] == 1 and stats["graded"] == 1
    assert stats["still_positive"] == 0
    assert stats["scenario_roi"] == pytest.approx(2 / 1.14 - 1)
    assert picks.max_margin.tolist() == pytest.approx([.1, .1])
    assert picks.scenario_profit.isna().sum() == 1


def test_reprice_over_preserves_ratio_and_rejects_missing_or_incorrect_inputs():
    frame = pd.DataFrame([quote("test", "12", .12, price=.4, candidate=.55,
                                odds=1 / (.4 * 1.12), under=1 / (.6 * 1.12), y=1.)])
    picks, _ = stress(frame, "2026-12")
    assert picks.side.iloc[0] == "over"
    assert picks.taken.iloc[0] == pytest.approx(picks.scenario_odds.iloc[0])
    _, table, _ = margins(frame)
    with pytest.raises(ValueError, match="missing"):
        stress(frame, "2026-11")
    with pytest.raises(ValueError, match="reconstruct"):
        reprice(picks.drop(columns="scenario_margin").assign(taken=5.), table, "2026-12")
    with pytest.raises(ValueError, match="corner"):
        margins(frame.assign(stat="totalShots"))
