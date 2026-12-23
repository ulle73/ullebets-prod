import numpy as np
import pandas as pd
import pytest

from ullebets_v2.ev_model.market_dependence import CELLS, DAY, STATS, project, rake, update


def test_independent_markets_are_unchanged_and_invalid_constraints_fail():
    direct = np.array([[.4, .3, .7], [.8, .35, .9]])
    prices = np.array([[.7, .8, .6], [.3, .2, .8]])
    np.testing.assert_allclose(update(np.ones((2, 8)), direct, prices), direct)
    with pytest.raises(ValueError):
        rake(np.ones((2, 8)), np.zeros((2, 1)), [0])


def test_dependence_moves_companion_only_and_preserves_conditional_odds():
    # The first and second statistics agree 90% of the time, the third is independent.
    raw = np.where(CELLS[:, 0] == CELLS[:, 1], 9., 1.)[None, :]
    direct = np.full((1, 3), .5)
    prices = np.array([[.1, .8, .75]])
    result = update(raw, direct, prices)
    assert result[0].tolist() == pytest.approx([.74, .18, .5])
    prices[0, 0] = .9
    assert update(raw, direct, prices)[0, 0] == pytest.approx(.74)
    table = rake(raw, prices, [0, 1, 2])
    np.testing.assert_allclose(table @ CELLS, prices, atol=1e-10)
    p = table[0].reshape(2, 2, 2).sum(axis=2)
    assert p[0, 0] * p[1, 1] / (p[0, 1] * p[1, 0]) == pytest.approx(81)


def test_same_receipt_scope_and_latest_creation_are_required():
    counts = {"match_key": ["old"], "available": [DAY]}
    for stat in STATS:
        counts["h_" + stat] = [3]
        counts["a_" + stat] = [2]
    frame = pd.DataFrame([dict(match_key="m", key=stat, home="H", away="A", stat=stat, period="ALL",
                               scope="home", observed=2 * DAY, created=2 * DAY + j, start=3 * DAY,
                               day=2 * DAY, latest_input=DAY, odds=2., under=2. if j == 0 else None,
                               direct=.5, line=[3.5, 2.5, 7.5][j]) for j, stat in enumerate(STATS)])
    history = pd.DataFrame(counts)
    result = project(frame, history)
    assert len(result) == 3 and result.decision.eq(2 * DAY + 2).all()
    for change in (dict(observed=2 * DAY + 1), dict(scope="away"), dict(created=3 * DAY - 900),
                   dict(line=1.5), dict(latest_input=2 * DAY)):
        bad = frame.copy()
        for column, value in change.items():
            bad.loc[2, column] = value
        with pytest.raises(ValueError):
            project(bad, history)
