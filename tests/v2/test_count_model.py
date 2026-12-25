import numpy as np
import pandas as pd
import pytest
from scipy.stats import nbinom, poisson

from ullebets_v2.ev_model import count_model as model
from ullebets_v2.ev_model.team_strength import DAY


def season(seed=1, n=1500):
    rng = np.random.default_rng(seed)
    pairs = np.array([rng.choice(20, 2, replace=False) for _ in range(n)])
    skill = np.linspace(-.4, .4, 20)
    home, away = np.exp(1.7 + skill[pairs[:, 0]]), np.exp(1.5 + skill[pairs[:, 1]])
    return pd.DataFrame(dict(match_key=[f"m{i}" for i in range(n)], league="a", stat="cornerKicks",
                             start=np.arange(n) * DAY / 5 + 1000 * DAY, home=pairs[:, 0].astype(str),
                             away=pairs[:, 1].astype(str), h=rng.poisson(home), a=rng.poisson(away)))


def test_learns_team_skill_and_ignores_the_future():
    counts = season()
    fixtures = counts.iloc[1200:].copy()
    result = model.replay(counts, fixtures, 7, 365, 8)
    truth = np.linspace(-.4, .4, 20)[fixtures.home.astype(int)]
    assert np.corrcoef(result.h_dev, truth)[0, 1] > .8
    assert (result.latest + model.RELEASE < result.cutoff).all() and (result.cutoff <= fixtures.start).all()
    changed = counts.copy()
    changed.loc[changed.start >= fixtures.start.iloc[0], ["h", "a"]] = 40
    first = result.cutoff == result.cutoff.iloc[0]
    pd.testing.assert_frame_equal(model.replay(changed, fixtures, 7, 365, 8)[first], result[first])


def test_fit_rejects_results_that_were_not_released():
    counts = season(n=50)
    with pytest.raises(ValueError):
        model.fit(counts, counts.start.max(), 365, 8)


def test_distribution_matches_scipy():
    y, mean = np.arange(12), np.full(12, 5.3)
    r = 5.3 / .4
    assert np.allclose(-model.log_loss(y, mean, 1.4), nbinom.logpmf(y, r, 1 / 1.4))
    assert np.allclose(-model.log_loss(y, mean, 1), poisson.logpmf(y, 5.3))
    lines = y + .5
    assert np.allclose(model.over(lines, mean, 1.4), nbinom.sf(y, r, 1 / 1.4))
    assert np.allclose(model.over(lines, mean, 1), poisson.sf(y, 5.3))
    assert np.allclose(model.implied_mean(lines, model.over(lines, mean, 1.4), 1.4), 5.3)
    sample = nbinom.rvs(r, 1 / 1.4, size=40000, random_state=1)
    assert abs(model.fit_spread(sample, np.full(40000, 5.3)) - 1.4) < .05


def test_unlabelled_fixtures_are_cup_or_other():
    frame = pd.DataFrame(dict(league=["a", None, None], home=["1", "1", "8"], away=["2", "9", "9"]))
    assert list(model.add_league(frame).league) == ["a", "cup", "other"]


def test_blend_keeps_own_signal_and_finds_another():
    rng = np.random.default_rng(3)
    d = rng.normal(0, .3, (8000, 3))
    y = rng.poisson(np.exp(1.6 + d[:, 0] * .8 + d[:, 2] * .5))
    beta = model.fit_blend(y, np.full(8000, 1.6), d, 0)
    assert np.allclose(beta, [0, .8, 0, .5], atol=.06)


def prices(informative, seed=5, n=1500):
    rng = np.random.default_rng(seed)
    truth = rng.uniform(.25, .75, n)
    return pd.DataFrame(dict(match_key=[f"m{i}" for i in range(n)], line=.5, start=np.arange(n) * DAY / 3 + 7200,
                             observed=np.arange(n) * DAY / 3, price=.5, y=(rng.random(n) < truth).astype(float),
                             model=truth if informative else rng.uniform(.25, .75, n)))


def test_weight_is_earned_only_by_information():
    good, bad = model.walk_forward(prices(True)), model.walk_forward(prices(False))
    assert good.weight.iloc[-1] > .7 and bad.weight.iloc[-1] < .15
    assert ((good.blend - good.y) ** 2).mean() < ((good.control - good.y) ** 2).mean() - .01
    assert good.day.min() > 30 * DAY


def test_level_follows_recent_released_matches_only():
    past = pd.DataFrame(dict(start=np.arange(100) * DAY, forecast=25., actual=np.r_[np.full(60, 25), np.full(40, 30)]))
    assert model.level(past, 55 * DAY) == pytest.approx(1)
    assert 1.05 < model.level(past, 101 * DAY) < 1.2
    late = past.assign(actual=np.where(past.start >= 55 * DAY, 900, past.actual))
    assert model.level(late, 55 * DAY) == model.level(past, 55 * DAY)


def count_prices(informative, seed=7, n=1200):
    rng = np.random.default_rng(seed)
    truth = np.exp(rng.normal(np.log(25), .15, n))
    return pd.DataFrame(dict(match_key=[f"m{i}" for i in range(n)], line=24.5, start=np.arange(n) * DAY / 3 + 7200,
                             observed=np.arange(n) * DAY / 3, scope=np.tile(["all", "away", "home"], n // 3), spread=1.2,
                             market_mean=27., actual=rng.poisson(truth),
                             **{"mean": truth if informative else rng.permutation(truth)}))


def test_count_weight_removes_price_bias_and_is_earned():
    good, bad = model.walk_forward_counts(count_prices(True)), model.walk_forward_counts(count_prices(False))
    assert good.weight.iloc[-1] > .8 and bad.weight.iloc[-1] < .15
    assert abs(good.control_mean.iloc[-300:].mean() - 25.2) < .6
    y = (good.actual > good.line).astype(float)
    assert ((good.blend - y) ** 2).mean() < ((good.control - y) ** 2).mean() - .01
