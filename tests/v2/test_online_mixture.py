import numpy as np
import pandas as pd
import pytest

from ullebets_v2.ev_model.online_mixture import DAY, WEIGHTS, combine


def sample(key, day, y, available):
    return dict(key=key, match_key=key[0], stat="totalShots", period="ALL", day=day * DAY,
                observed=day * DAY + 10, decision=day * DAY + 20, start=day * DAY + 2000,
                train_end=0, latest_input=0, available=available * DAY if available else None,
                y=y, price=.5, candidate=.2, control=.8)


def test_weights_require_strictly_prior_results_and_one_vote_per_fixture():
    rows = [sample("a1", 1, 1, 2), sample("a2", 1, 1, 2),
            sample("b", 2, None, None), sample("c", 47, None, None)]
    out = combine(pd.DataFrame(rows))
    np.testing.assert_allclose(out[WEIGHTS].iloc[:3], 1/3)
    weights = np.sqrt([.5, .8, .2])
    np.testing.assert_allclose(out[WEIGHTS].iloc[3], weights / weights.sum())
    assert out.released_matches.tolist() == [0, 0, 0, 1]
    assert out.candidate.iloc[3] > out.control.iloc[3]
    assert combine(pd.DataFrame(rows[2:])).candidate.iloc[0] == pytest.approx(.5)


def test_invalid_release_or_probability_cannot_enter_the_mix():
    row = sample("a1", 1, 1, 2)
    for change in (dict(available=None), dict(available=DAY), dict(candidate=1.), dict(train_end=DAY)):
        with pytest.raises(ValueError):
            combine(pd.DataFrame([{**row, **change}]))
    with pytest.raises(ValueError):
        combine(pd.DataFrame([row, sample("a2", 1, 1, 3)]))
