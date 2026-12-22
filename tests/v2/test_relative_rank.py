import numpy as np
import pandas as pd
import pytest
from scipy.optimize import check_grad

from tests.v2.test_price_coherence import prices
from ullebets_v2.ev_model.relative_rank import DAY, ranking_loss, redistribute, replay


def test_rank_gradient_handles_winner_loser_and_ties():
    x = np.arange(24, dtype=float).reshape(12, 2) / 10
    beta = np.array([-.3, .5])
    y = np.array([1., 0, 0, 1, 0, 1, 1, 1, 1, 0, 0, 0])
    args = (x, np.linspace(-1, 1, 12), y, np.full(12, 1 / 3))
    assert check_grad(lambda b: ranking_loss(b, *args)[0],
                      lambda b: ranking_loss(b, *args)[1], beta) < 1e-6
    value, grad = ranking_loss(beta, *args)
    x[6:] = 100
    new_value, new_grad = ranking_loss(beta, *args)
    assert value == new_value
    np.testing.assert_allclose(grad, new_grad)


def test_reference_mass_and_common_logit_shift():
    reference = np.array([.6, .6, .4, .45, .55, .4])
    logits = np.array([1., 0, -1, 0, 1, 2])
    actual = redistribute(logits, reference)
    np.testing.assert_allclose(actual, redistribute(logits + 20, reference))
    np.testing.assert_allclose(actual.reshape(-1, 3).sum(1), [1.6, 1.4])
    assert actual[0] > actual[1] > actual[2]


def test_simultaneous_inputs_only_and_no_use_of_future_winners():
    rows = []
    for i in range(52):
        frame = prices(str(i), i)
        frame.loc[2, "created"] += 5
        rows.append(frame.assign(signal=[.4, .3, -.2], delta=[.1, -.2, i % 2],
                                 total=[0., 0., 1.], latest_input=i * DAY - 1, day=i * DAY,
                                 available=(i + 1) * DAY - 1, y=[1., 0., i % 2]))
    batch = pd.concat(rows, ignore_index=True)
    first = replay(batch)
    assert len(first) == 6 and (first.decision == first.day + 115).all()
    batch.loc[batch.match_key == "50", "y"] = 0.
    second = replay(batch)
    np.testing.assert_allclose(first.candidate[:3], second.candidate[:3])
    assert not np.allclose(first.candidate[3:], second.candidate[3:])
    batch.loc[0, "latest_input"] = batch.loc[0, "day"]
    with pytest.raises(ValueError):
        replay(batch)
