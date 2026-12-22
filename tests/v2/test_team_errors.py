import numpy as np
import pandas as pd
import pytest

from tests.v2.test_closing_transfer import current, sources
from ullebets_v2.ev_model.closing_transfer import DAY, archive_prices
from ullebets_v2.ev_model.team_errors import SCALE, effects, forecast


def test_roles_and_total_have_same_prior_variance():
    rows = pd.DataFrame(dict(home=["H"] * 3, away=["A"] * 3, scope=["home", "away", "all"]))
    matrix = effects(rows).toarray()
    np.testing.assert_allclose(matrix[0], [SCALE, 0, 0, SCALE])
    np.testing.assert_allclose(matrix[1], [0, SCALE, SCALE, 0])
    np.testing.assert_allclose(matrix[2], np.repeat(SCALE / np.sqrt(2), 4))
    np.testing.assert_allclose((matrix ** 2).sum(axis=1), 2 * SCALE ** 2)


def test_refit_requires_a_strictly_earlier_release_and_ignores_close():
    seed = archive_prices(*sources())
    first = current().assign(home="H", away="A", y=1., available=91 * DAY)
    later = first.assign(match_key="second", key="two", observed=91 * DAY, created=91 * DAY + 10,
                         start=92 * DAY, available=np.nan, y=np.nan)
    last = later.assign(match_key="third", key="three", observed=92 * DAY, created=92 * DAY + 10,
                        start=93 * DAY)
    batch = pd.concat([first, later, last], ignore_index=True)
    before = forecast(seed, batch)
    batch.loc[0, "y"] = 0.
    after = forecast(seed.assign(target=.99), batch)
    assert before.train_matches.tolist() == [60, 60, 61]
    np.testing.assert_allclose(before.candidate[:2], after.candidate[:2])
    assert before.candidate.iloc[2] != pytest.approx(after.candidate.iloc[2])
    with pytest.raises(ValueError, match="universe"):
        forecast(seed, batch.assign(period="2ND"))


def test_repeated_prices_do_not_increase_fixture_weight():
    seed = archive_prices(*sources())
    batch = current().assign(home="H", away="A", y=np.nan, available=np.nan)
    repeated = pd.concat([seed, seed.iloc[:1].assign(observed=DAY - 1800)], ignore_index=True)
    assert forecast(seed, batch).candidate.iloc[0] == pytest.approx(forecast(repeated, batch).candidate.iloc[0])
