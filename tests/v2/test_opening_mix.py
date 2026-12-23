import pandas as pd
import pytest

from ullebets_v2.ev_model.opening_mix import standardized


def data(start, values, groups):
    return pd.DataFrame(dict(gain=values, relative=values, league=groups, eligible=True),
                        index=range(start, start+len(values)))


def test_same_cell_mass_despite_unequal_samples_and_missing_grades():
    a = data(0, [1., 3., 6., 9.], ["A", "A", "B", "X"])
    b = data(10, [2., 1., 5., None], ["A", "B", "B", "X"])
    result = standardized(a, b, ["league"])
    assert (result["shared_before"], result["shared"], result["mass"]) == (3, 2, 2)
    assert result["old"]["adjusted"]["gain"] == pytest.approx(4.)
    assert result["new"]["adjusted"]["gain"] == pytest.approx(2.5)
    assert result["new"]["effective"] == pytest.approx(1/.375)
    delta = result["gain"]
    assert sum(delta[k] for k in ("within", "support", "mix")) == pytest.approx(delta["difference"])


def test_no_support_cannot_create_a_difference():
    a = data(0, [1.], ["A"])
    b = data(1, [1.], ["B"])
    assert standardized(a, b, ["league"]) == dict(shared_before=0, shared=0, mass=0)
    with pytest.raises(ValueError, match="overlap"):
        standardized(a, a, ["league"])
