import numpy as np
import pandas as pd
import pytest

from ullebets_v2.ev_model.ordinal import DAY, Ladders, curves, replay


def rows(i, actual=3, odds=(1.2, 1.7, 2.4, 4.)):
    return pd.DataFrame([
        dict(match_key=str(i), stat="totalShots", start=i * DAY + 500, observed=i * DAY,
             scope="home", line=k + .5, odds=o, under=np.nan, decision=i * DAY + 1,
             key=f"{i}-{k}", available=i * DAY + 14000, y=float(actual > k + .5))
        for k, o in enumerate(odds)
    ])


def test_distribution_positive_normalized_for_ragged_and_flat_odds():
    data = curves(pd.concat([rows(0), rows(1, odds=(1.3, 1.3)), rows(2, odds=(1.4, 2., 4.))]))
    model = Ladders(data)
    np.testing.assert_allclose(model.predict(np.zeros(3)), model.rows["tail"])
    mass = model.distribution(np.array([.5, .2, -.8]))
    assert (mass > 0).all()
    np.testing.assert_allclose(np.add.reduceat(mass, model.starts), 1)
    result = model.predict(np.array([.5, .2, -.8]))
    assert (result[1:4] < result[:3]).all()


def test_exclude_inversions_singletons_and_fail_conflicting_labels():
    assert curves(rows(0, odds=(1.8, 1.5))).empty
    assert curves(rows(0, odds=(1.5,))).empty
    broken = curves(rows(0))
    broken.loc[0, "y"] = 0
    with pytest.raises(ValueError, match="interval outcome"):
        Ladders(broken).fit()


def test_curve_weights_and_boundaries():
    a = rows(0, actual=0)
    b = rows(1, actual=20, odds=(1.3, 2.1))
    c = a.assign(scope="away")
    model = Ladders(curves(pd.concat([a, b, c])))
    np.testing.assert_allclose(model.weights, [.5, .5, 1.])
    assert np.isfinite(model.fit()).all()


def test_changing_current_grade_cannot_affect_today_and_only_updates_after_release():
    old = curves(rows(0))
    new = curves(pd.concat([rows(1), rows(2), rows(3)]))
    new.loc[new.match_key == "1", "available"] = 2 * DAY
    base = replay(old, new)
    new.loc[new.match_key == "1", "y"] = 0.
    changed = replay(old, new)
    np.testing.assert_allclose(base.candidate[:8], changed.candidate[:8])
    assert not np.allclose(base.candidate[8:], changed.candidate[8:])
    assert (base.train_end < base.day).all()
