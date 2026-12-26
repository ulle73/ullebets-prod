from types import SimpleNamespace

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")
from ullebets_v2.ev_model import count_model, steady_fit, team_strength


def bowl(x):
    return float(((x - 2) ** 2).sum()), 2 * (x - 2)


def answers(monkeypatch, *fits):
    left = list(fits)
    monkeypatch.setattr(steady_fit, "minimize", lambda *a, **k: left.pop(0) if len(left) > 1 else left[0])


def result(x, success=False, message="ABNORMAL: "):
    return SimpleNamespace(x=np.array(x, float), success=success, message=message)


def test_a_fit_that_succeeds_is_the_old_fit_to_the_last_digit():
    rng = np.random.default_rng(1)
    market = rng.uniform(3, 12, 400)
    data = dict(market=market, model=market * rng.uniform(.8, 1.2, 400), y=rng.poisson(market).astype(float),
                scope=np.array(["all", "home", "away", "all"] * 100), share=np.full(400, .3), use_model=True)
    old = count_model.fit_count_weight(**data)
    saved = count_model._optimize
    try:
        count_model._optimize = steady_fit.optimize
        assert (count_model.fit_count_weight(**data) == old).all()
    finally:
        count_model._optimize = saved


def test_abnormal_starts_again_and_is_accepted_only_where_it_is_flat(monkeypatch):
    answers(monkeypatch, result([1.9, 2.]), result([2., 2.], True))
    assert steady_fit.optimize(bowl, np.zeros(2)).tolist() == [2., 2.]
    answers(monkeypatch, result([2., 2.]))
    assert steady_fit.optimize(bowl, np.zeros(2)).tolist() == [2., 2.]
    answers(monkeypatch, result([1.9, 2.]))
    with pytest.raises(ValueError, match="ABNORMAL"):
        steady_fit.optimize(bowl, np.zeros(2))


def test_other_failures_stop_as_before(monkeypatch):
    for bad in (result([2., 2.], message="STOP: TOTAL NO. OF ITERATIONS REACHED LIMIT"), result([np.nan, 2.])):
        answers(monkeypatch, bad)
        with pytest.raises(ValueError):
            steady_fit.optimize(bowl, np.zeros(2))


def test_a_slope_that_a_bound_stops_does_not_count():
    assert steady_fit.slope(bowl, np.array([2., 3.]), [(None, None), (3, None)]) == 0
    assert steady_fit.slope(bowl, np.array([2., 1.]), [(None, None), (0, 1)]) == 0
    assert steady_fit.slope(bowl, np.array([2., 1.]), [(None, None), (0, None)]) == 2


def test_both_training_jobs_use_it(monkeypatch):
    pytest.importorskip("pandas")
    for module in (team_strength, count_model):
        monkeypatch.setattr(module, "_optimize", module._optimize)
    steady_fit.install()
    assert team_strength._optimize is count_model._optimize is steady_fit.optimize
    root = steady_fit.__file__.split("src")[0]
    for name in ("train_average_model", "train_count_model"):
        assert "steady_fit.install()" in open(f"{root}/scripts/forward_v2/{name}.py", encoding="utf-8").read()
