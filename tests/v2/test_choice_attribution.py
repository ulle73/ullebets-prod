import numpy as np
import pandas as pd
import pytest

from ullebets_v2.ev_model.choice_attribution import choices, sign_tail, summarize


def sample():
    rows = []
    for i, (a, b) in enumerate(((.6, .6), (.6, .4), (.4, .6), (.4, .4), (.6, .6))):
        start = (i + 1) * 7 * 86400
        rows.append(dict(match_key=str(i), key=str(i), stat="shotsOnGoal", start=start,
                         observed=start - 61, decision=start - 60, odds=2., under=np.nan,
                         candidate=a, control=b, y=1., available=start + 11000))
    return pd.DataFrame(rows)


def test_control_only_is_not_a_loss_and_ungraded_choices_stay_unknown():
    rows = sample()
    rows.loc[4, ["y", "available"]] = np.nan
    panel = choices(rows, 1e9)
    assert panel.choice.tolist() == ["same", "candidate", "control", "neither", "same"]
    assert panel.difference[:4].tolist() == [0, 1, -1, 0]
    assert np.isnan(panel.difference.iloc[-1])
    stats = summarize(panel)
    assert stats["weeks"] == 4 and stats["delta_per_match"] == 0
    assert stats["control_units"] == stats["units"] == 2


def test_select_before_settlement_and_keep_one_choice_per_match():
    rows = sample()
    later = rows.iloc[[1]].assign(key="other", candidate=.99, control=.6, y=0.)
    later["decision"] += 1
    frame = pd.concat([rows, later], ignore_index=True)
    paired = choices(frame, 1e9)
    assert paired.choice.iloc[1] == "different"
    assert paired.difference.iloc[1] == 2
    assert paired.candidate_key.iloc[1] == "1"
    frame.loc[5, "available"] += 1
    with pytest.raises(ValueError, match="timing"):
        choices(frame, 1e9)


def test_week_symmetry_counts_zero_and_ties():
    assert sign_tail([1, 1, 1, 0]) == .125
    assert sign_tail([1, -1]) == .75
    assert sign_tail([0]) == 1.
    with pytest.raises(ValueError):
        sign_tail([1] * 21)
