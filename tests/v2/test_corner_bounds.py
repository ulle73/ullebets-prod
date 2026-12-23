import pytest

from ullebets_v2.ev_model.corner_bounds import bound


def test_equal_prices_and_consistent_tail_probabilities():
    # A mixture of both teams at zero vs both at one supports all three tails.
    quotes = [(s, .5, 1.9, 1.9) for s in ("home", "away", "all")]
    result = bound(quotes)
    assert result["single"] == pytest.approx(.95)
    assert result["floor"] == pytest.approx(.95)
    assert result["ceiling"] == pytest.approx(.95)
    with pytest.raises(ValueError):
        bound(quotes + quotes[:1])
    with pytest.raises(ValueError):
        bound(quotes[1:])


def test_combination_can_reveal_a_contradiction_even_when_each_line_has_margin():
    # Home over implies total over. No common distribution fits the two prices.
    quotes = [("home", .5, 1.2, 4.), ("away", .5, 1.9, 1.9), ("all", .5, 4., 1.2)]
    result = bound(quotes)
    assert result["single"] < 1 and result["floor"] == pytest.approx(2)
    assert result["ceiling"] == pytest.approx(2)
    with pytest.raises(ValueError):
        bound(quotes[:2] + [("all", 2., 4., 1.2)])
