import numpy as np
import pandas as pd
import pytest
from scipy.special import softmax

from ullebets_v2.ev_model.distribution_blend import DAY, blend, replay, wide
from ullebets_v2.ev_model.empirical_tilt import fit


def test_constant_history_including_unobserved_integer_and_upper_bin():
    x = np.ones((5, 2))
    model = fit(x, [0, 0, 2, 2, 2])
    tail, scale = model.tail(x[:3], [.5, 1.5, 2.5])
    np.testing.assert_allclose(tail, np.array([4.5, 4., .5]) / 7)
    np.testing.assert_allclose(scale**2, 1 / (7 * tail * (1 - tail)))
    for bad in ([1], [3.5], [0], [np.nan]):
        with pytest.raises(ValueError, match="unsupported"):
            model.tail(x[:1], bad)


def test_information_and_logit_scale_match_explicit_multinomial_design():
    x = np.array([[0., 0.], [1., -1.], [2., 0.], [3., 1.]])
    model = fit(x, [1, 0, 3, 1])
    standardized, score = model.scores(x)
    indicators = np.delete(np.eye(5), model.reference, axis=1)
    hessian = np.diag([0.] * 4 + [100.] * 2 + [400.] * 2)
    for i, row in enumerate(np.vstack([standardized, np.zeros(2)])):
        design = np.column_stack([indicators, np.kron(model.basis, row)])
        p = softmax(score[i] if i < len(x) else model.baseline)
        hessian += (1 if i < len(x) else 2.5) * design.T @ (np.diag(p) - np.outer(p, p)) @ design
        if i == 0:
            gradient = np.average(design[2:], axis=0, weights=p[2:]) - np.average(design[:2], axis=0, weights=p[:2])
    np.testing.assert_allclose(hessian, model.factor @ model.factor.T, atol=1e-10)
    _, spread = model.tail(x[:1], [1.5])
    assert spread[0] ** 2 == pytest.approx(gradient @ np.linalg.solve(hessian, gradient))


def test_history_rejects_bad_counts_and_conflicting_releases():
    frame = pd.DataFrame(dict(home="A", away="B", match_key="k", start=0, available=DAY, period="ALL",
                              stat=["totalShots", "shotsOnGoal", "cornerKicks"], h=[15, 5, 6], a=[12, 4, 3]))
    assert wide(frame, "ALL").h_totalShots.iloc[0] == 15
    with pytest.raises(ValueError):
        wide(frame.assign(h=[4, 5, 6]), "ALL")
    with pytest.raises(ValueError):
        wide(frame.assign(available=[DAY, DAY * 2, DAY]), "ALL")


def test_daily_blend_only_uses_earlier_released_games():
    frame = pd.DataFrame([dict(match_key=str(i), key=str(i), stat="totalShots", period="ALL",
                               latest_input=0, observed=DAY, day=DAY, decision=DAY, start=DAY + 3600,
                               y=i % 2, available=2 * DAY, direct=.25 + .5 * (i % 2), price=.5)
                          for i in range(51)])
    frame.loc[50, "available"] = 3 * DAY
    test = frame.iloc[:1].assign(match_key="new", key="test", observed=3 * DAY, day=3 * DAY,
                                 decision=3 * DAY, start=4 * DAY, y=np.nan, available=np.nan)
    scored = replay(pd.concat([frame, test], ignore_index=True))
    assert len(scored) == 1 and scored.train_matches.iloc[0] == 50
    assert .25 <= scored.candidate.iloc[0] < scored.control.iloc[0] == .5
    duplicate = pd.concat([frame.iloc[:50], frame.iloc[:1].assign(key="other")])
    _, share = blend(duplicate, test, use_distribution=True)
    assert share == pytest.approx(scored.share.iloc[0])
    with pytest.raises(ValueError, match="history"):
        replay(frame.assign(latest_input=DAY))
