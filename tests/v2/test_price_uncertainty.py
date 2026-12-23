import numpy as np
import pandas as pd
import pytest

from ullebets_v2.ev_model.price_uncertainty import logit_spread, sensitivity, stress


def test_local_logit_scale_includes_unit_ridge_and_fixture_weight():
    x = np.array([[1., 2.], [1., -1.], [1., -1.]])
    fitted = np.array([.25, .5, .5])
    w = np.array([1., .5, .5])
    test = np.array([[1., 1.], [1., -2.]])
    h = np.eye(2) + .1875 * np.outer(x[0], x[0]) + .25 * np.outer(x[1], x[1])
    expected = np.sqrt(np.diag(test @ np.linalg.inv(h) @ test.T))
    np.testing.assert_allclose(logit_spread(x, test, w, fitted), expected)
    np.testing.assert_allclose(logit_spread(x[:2], test, np.ones(2), fitted[:2]), expected)


def test_stress_is_adverse_to_both_sides_and_preserves_choice():
    picks = pd.DataFrame(dict(match_key=["a", "b"], side=["over", "under"], taken=[2., 2.],
                              candidate=[.6, .4], spread=[.3, .3]))
    assert stress(picks).stressed_ev.tolist() == pytest.approx([-0.0439672] * 2, abs=1e-4)
    assert (stress(picks.assign(spread=0)).stressed_ev > 0).all()
    with pytest.raises(ValueError, match="original picks"):
        stress(picks.assign(match_key="a"))


def test_must_reproduce_original_forecasts_and_training_release():
    train = pd.DataFrame(dict(match_key=["a", "b"], key=["a1", "b1"], day=1, latest_input=0,
                              available=2, y=[0, 1], log_price=0., intercept=1.))
    batch = pd.DataFrame([dict(match_key="c", day=3, latest_input=2, train_end=2, train_matches=2,
                               log_price=0., intercept=1., candidate=.5)])
    rows = sensitivity(train, batch, ["log_price"], ["intercept"])
    assert rows.spread.iloc[0] == pytest.approx(1 / np.sqrt(1.5))
    with pytest.raises(ValueError, match="Forecast mismatch"):
        sensitivity(train, batch.assign(candidate=.52), ["log_price"], ["intercept"])
    with pytest.raises(ValueError, match="receipt"):
        sensitivity(train.assign(available=3), batch, ["log_price"], ["intercept"])
