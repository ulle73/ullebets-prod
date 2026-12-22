import numpy as np
import pandas as pd
import pytest
from scipy.special import gammainc
from scipy.stats import poisson

from ullebets_v2.ev_model.count_distribution import (
    EXTRA, MOMENTS, STATS, archive_folds, augmented, calibrate, mean_inputs, moments, over_fraction,
)
from ullebets_v2.ev_model.pressure import DAY, Profiles
from ullebets_v2.ev_model.style_matchup import FIELDS


def test_uniform_mass_on_each_jump_recovers_poisson_tail():
    values = np.arange(60)
    for line in (0, 3, 5, 10):
        p = gammainc(line + 1, 4.)
        fractions = over_fraction(p, values, np.full(60, 4.))
        assert np.dot(fractions, poisson.pmf(values, 4.)) == pytest.approx(p)
    assert over_fraction(np.array([.5]), np.array([4]), np.array([4.]))[0] == pytest.approx(
        (.5 - poisson.sf(4, 4)) / poisson.pmf(4, 4))


def test_history_covariance_uses_only_available_games_and_preserves_original_means():
    rows = [dict(match_key=str(i), home="H", away="A", start=i * DAY,
                 available=(i + 1) * DAY, **{side + "_" + field: v
                 for field in FIELDS for side, v in (("h", i), ("a", 9 - i))})
            for i in range(7)]
    data = pd.DataFrame(rows)
    games = pd.DataFrame([dict(match_key="current", home="H", away="A", day=7 * DAY)])
    design = Profiles(augmented(data), fields=FIELDS + EXTRA).design(games)
    pd.testing.assert_frame_equal(mean_inputs(design), Profiles(data, fields=FIELDS).design(games))
    stats = moments(design)
    x = np.arange(6)
    cov = np.cov(np.sqrt(x + .375), np.sqrt(9 - x + .375), aweights=2 ** (x / 90), ddof=0)
    np.testing.assert_allclose(stats.iloc[0][MOMENTS].astype(float),
                               cov[[0, 1, 0, 1, 0, 1], [0, 1, 1, 1, 0, 0]])
    assert (stats.own_cov < 0).all()


def test_expanding_folds_never_train_on_same_day_or_late_finish():
    days = np.arange(10) * DAY
    train = pd.DataFrame(dict(match_key=np.arange(10), day=days, latest_input=days - 1))
    counts = pd.DataFrame(dict(start=days + DAY - 1))
    folds = list(archive_folds(train, counts))
    assert len(folds) == 4
    for fit, test in folds:
        assert fit[-1] == test[0] - 2
    with pytest.raises(ValueError):
        list(archive_folds(train, counts.iloc[::-1]))


def test_conditional_total_uses_paired_outcomes_and_rejects_unseen_scope_or_overlap():
    common = dict(stat=STATS[0], home_rich=4., away_rich=4., **dict.fromkeys(MOMENTS, 0.))
    old = pd.DataFrame(dict(match_key=np.arange(300), day=5, fit_last=4,
                            h=[0, 8] * 150, a=[8, 0] * 150, **common))
    frame = pd.DataFrame(dict(match_key=301, day=10, scope=["all", "home", "away"],
                              rich=0., line=7.5, **common))
    np.testing.assert_allclose(calibrate(frame, old).conditional, [1 - 1e-6, .5, .5])
    for change in ({"scope": "unknown"}, {"match_key": 299}, {"day": 5}):
        with pytest.raises(ValueError):
            calibrate(frame.assign(**change), old)
