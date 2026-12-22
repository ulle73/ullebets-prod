import numpy as np
import pandas as pd
import pytest

from tests.v2.test_closing_transfer import current, sources
from ullebets_v2.ev_model.closing_transfer import DAY, archive_prices
from ullebets_v2.ev_model.ordinal_price import first_balanced, forecast, intervals, likelihood, probability


@pytest.mark.parametrize("binary", [False, True])
def test_gradient_matches_central_difference_in_both_tails(binary):
    rows = pd.DataFrame(dict(h=[0, 4, 1, 2], a=[2, 1, 12, 1], scope=["home", "all", "away", "all"],
                             line=[1.5, 4.5, 6.5, 5.5], y=[0, 1, 1, 0]))
    x = np.column_stack([np.ones(4), [-1., 0., 1., 2.]])
    theta = np.array([-.1, .2, .4, -.1])
    bounds = intervals(rows, binary=binary)

    def evaluate(t):
        return likelihood(t, x, np.array([16., 4., -12., 3.]), bounds, np.array([.5, .5, 1., 1.]))

    loss, grad = evaluate(theta)
    assert np.isfinite(loss)
    numeric = [(evaluate(theta + d)[0] - evaluate(theta - d)[0]) / 2e-6 for d in 1e-6 * np.eye(4)]
    np.testing.assert_allclose(grad, numeric, atol=1e-6)


def test_zero_shift_reproduces_odds_and_invalid_counts_fail():
    prices = np.array([.08, .5, .93])
    np.testing.assert_allclose(probability(np.zeros(4), np.ones((3, 2)), prices), prices)
    for count in [-1, 2.5, 5, np.nan]:
        with pytest.raises(ValueError, match="count"):
            intervals(current().assign(h=count, a=0, y=0.), binary=False)


def test_first_receipt_precedes_balance_and_later_ladders():
    history = archive_prices(*sources())
    best = history.iloc[:1].assign(odds=2., line=5.5)
    later = history.iloc[:1].assign(odds=2., observed=DAY - 1800)
    seed = first_balanced(pd.concat([history, best, later], ignore_index=True))
    assert len(seed) == 60
    assert seed.loc[seed.match_key == "0", "line"].item() == 5.5


def test_count_changes_only_future_ordered_fit_after_strict_release():
    history = archive_prices(*sources())
    first = current().assign(home="H", away="A", y=1., h=4., a=1., available=91 * DAY)
    later = first.assign(match_key="second", key="two", observed=91 * DAY, created=91 * DAY + 10,
                         start=92 * DAY, available=np.nan, y=np.nan, h=np.nan, a=np.nan)
    last = later.assign(match_key="third", key="three", observed=92 * DAY, created=92 * DAY + 10,
                        start=93 * DAY)
    batch = pd.concat([first, later, last], ignore_index=True)
    before = forecast(history, batch)
    batch.loc[0, "h"] = 10.
    after = forecast(history.assign(target=.99), batch)
    assert before.train_matches.tolist() == [60, 60, 61]
    np.testing.assert_allclose(before.control, after.control)
    np.testing.assert_allclose(before.candidate[:2], after.candidate[:2])
    assert before.candidate.iloc[2] != pytest.approx(after.candidate.iloc[2])
