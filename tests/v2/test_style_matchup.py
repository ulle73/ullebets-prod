import numpy as np
import pandas as pd

from ullebets_v2.ev_model.style_matchup import ADDITIONAL, FIELDS, RATIOS, extract, matrices


def test_cross_numerator_agrees_with_numeric_counts():
    items = [dict(key=k, home="3/7 (43%)" if k in RATIOS else "3", away="0", homeValue=3, awayValue=0)
             for k in ADDITIONAL]
    raw = dict(statistics=[dict(period=p, groups=[dict(statisticsItems=items)])
                           for p in ("ALL", "1ST", "2ND")])
    assert len(extract(raw)) == 3 * len(ADDITIONAL)
    cross = next(item for item in items if item["key"] == "accurateCross")
    cross["homeValue"] = 7
    assert not extract(raw)
    cross["home"] = "7/6 (100%)"
    assert not extract(raw)


def test_archive_transform_is_independent_of_future_profiles():
    rng = np.random.default_rng(105)
    train = pd.DataFrame({role + "_" + direction + "_" + field: rng.normal(size=80)
                          for role in ("own", "opp") for direction in ("for", "against")
                          for field in FIELDS})
    train["venue"] = np.arange(len(train)) % 2
    batch = train.iloc[:2].copy()
    old, test, fraction = matrices(train, batch)
    batch.iloc[1, :-1] = 100
    other, changed, new_fraction = matrices(train, batch)
    assert fraction == new_fraction and 0 < fraction < 1
    assert test[0].shape == (2, 65) and test[1].shape == (2, 129)
    np.testing.assert_allclose(test[0], test[1][:, :65])
    np.testing.assert_allclose(old[1], other[1])
    np.testing.assert_allclose(test[1][0], changed[1][0])
    assert not np.allclose(test[1][1], changed[1][1])
    assert abs(changed[1][:, 65:]).max() <= 9
