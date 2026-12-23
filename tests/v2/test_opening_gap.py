import numpy as np
import pandas as pd
import pytest

from ullebets_v2.ev_model.opening_gap import decompose, openings


def test_constant_shift_has_no_within_sample_gain():
    price = np.array([.5, .5, .5])
    y = np.array([1., 0., 0.])
    result = decompose(price, y, price - .1, np.array([.5, .5, 1.]))
    assert result["variation"] == pytest.approx(0.)
    assert result["gain"] == pytest.approx(.04)


def test_variable_shifts_with_no_average_change():
    price = np.array([.5, .5])
    result = decompose(price, np.array([0., 1.]), np.array([.3, .7]), np.ones(2))
    assert result["level"] == pytest.approx(0.)
    assert result["variation"] == pytest.approx(.16)


def test_pre_warmup_price_is_not_replaced():
    supported = pd.DataFrame([dict(key=str(i), match_key="m", stat="totalShots", start=10,
                                   observed=i, scope="home", line=10.5, odds=2., under=None,
                                   direct=.4, y=0, available=11000) for i in [1, 2]])
    later = supported.iloc[1:]
    selected, count = openings(later, supported)
    assert selected.empty and count == 1
    with pytest.raises(ValueError, match="differs"):
        openings(later.assign(line=11.5), supported)
