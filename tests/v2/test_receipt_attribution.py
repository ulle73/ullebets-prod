import numpy as np
import pytest

from ullebets_v2.ev_model.receipt_attribution import contributions


def test_removal_interaction_is_split_and_each_subset_is_fit_once():
    seen = set()

    def estimate(removed):
        assert removed not in seen
        seen.add(removed)
        return np.array([3 * ("a" in removed), -2 * ("b" in removed), 4 * (len(removed) == 2), 1.])

    parts = contributions({1: "verified", 2: "a", 3: "b", 4: "a"}, estimate)
    assert len(seen) == 4
    np.testing.assert_allclose(parts["a"], [3, 0, 2, 0])
    np.testing.assert_allclose(parts["b"], [0, -2, 2, 0])
    with pytest.raises(ValueError):
        contributions({1: "a"}, estimate)
