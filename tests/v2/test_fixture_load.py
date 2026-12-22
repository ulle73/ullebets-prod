import numpy as np
import pandas as pd
import pytest

from ullebets_v2.ev_model.fixture_load import DAY, STYLES, extend_design, loads


def test_observed_games_only_and_exact_venue_orientation():
    history = pd.DataFrame([dict(match_key=str(i), start=i * DAY, available=(i + 1) * DAY,
                                 home="A" if i % 2 else "B", away="B" if i % 2 else "A")
                            for i in range(7)])
    event = dict(match_key="current", day=7 * DAY)
    fixtures = pd.DataFrame([dict(event, home="A", away="B", start=9 * DAY)])
    design = pd.DataFrame([dict(event, venue=role, latest_input=6 * DAY) for role in (1, 0)])
    home, away = loads(history, fixtures, design)
    weights = 2 ** ((np.arange(6) - 9) / 4)
    np.testing.assert_allclose(home, [weights.sum(), weights[::2].sum(), 1,
                                      weights.sum(), weights[1::2].sum(), 1])
    np.testing.assert_allclose(away, np.roll(home, 3))
    with pytest.raises(ValueError):
        loads(history, fixtures, design.assign(latest_input=7 * DAY))
    with pytest.raises(ValueError):
        loads(history, pd.concat([fixtures, fixtures.assign(start=10 * DAY)]), design)


def test_scaling_uses_only_training_profiles_and_preserves_cross_terms():
    rng = np.random.default_rng(115)
    train = pd.DataFrame({role + "_" + direction + "_" + stat: rng.normal(size=20)
                          for role in ("own", "opp") for direction in ("for", "against") for stat in STYLES})
    workload = rng.normal(size=(20, 6))
    original, batch = extend_design(train, train.iloc[:2], workload, workload[:2])
    assert original.shape == (20, 19)
    np.testing.assert_allclose(original[:2], batch)
    np.testing.assert_allclose(batch[:, 6], batch[:, 0] * batch[:, 3])
    new = workload[:2].copy()
    new[1] = 100
    changed = extend_design(train, train.iloc[:2], workload, new)[1]
    np.testing.assert_allclose(changed[0], batch[0])
    assert (changed[1, :6] == 3).all()
