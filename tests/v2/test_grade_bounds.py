import numpy as np
import pandas as pd
import pytest

from ullebets_v2.ev_model.grade_bounds import fixture_bounds, summarize


def sample():
    return pd.DataFrame(dict(match_key="m", key=["x", "y"], stat="totalShots",
                             scope=["home", "all"], line=.5, candidate=[.8, .2],
                             control=.5, price=.5, v6=.5, y=np.nan))


def test_incompatible_independent_wins_are_excluded():
    data = sample()
    # A home over and a match under on the same line cannot coexist.
    np.testing.assert_allclose(fixture_bounds(data), [[.09, .39]] * 3)
    np.testing.assert_allclose(fixture_bounds(data.assign(y=[0, 1])), [[.39, .39]] * 3)
    with pytest.raises(ValueError):
        fixture_bounds(data.assign(y=[0, np.nan]))


def test_extremes_use_actual_selected_side_and_leave_missing_outcomes_missing():
    a = sample().iloc[:1]
    b = a.assign(match_key="b", key="b", y=0.)
    frame = pd.concat([a, b], ignore_index=True)
    picks = frame.assign(side="under", taken=[3., 2.], clv=[.1, np.nan])
    result = summarize(frame, picks, {"b": "verified"})
    assert result["roi_bounds"] == [0., 1.5]
    assert result["reasons"]["no_label"]["closing_pairs"] == 1
    assert pd.isna(picks.y.iloc[0])
    with pytest.raises(ValueError):
        summarize(frame, picks, {})
