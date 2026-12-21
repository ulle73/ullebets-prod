import numpy as np
import pandas as pd
import pytest

from ullebets_v2.ev_model.corner_distribution import (
    HANDICAP, TOTAL, constraints, distribution, log_prior, margins, project,
)

ROLES = {1: "home", 2: "away"}


def offers():
    def market(code, kind, line, sides):
        return dict(criterion=code, kind=kind, tags=["OFFERED_PREMATCH"], lifetime="FULL_TIME",
                    outcomes=[dict(type=t, odds=o, line=line, status="OPEN", participantId=team)
                              for t, o, team in sides])
    totals = [market(TOTAL, 6, line, [("OT_OVER", over, None), ("OT_UNDER", under, None)])
              for line, over, under in [(7500, 1300, 3200), (9500, 1900, 1900), (11500, 3200, 1300)]]
    spreads = [market(HANDICAP, 11, line, [("OT_ONE", over, 1), ("OT_CROSS", 7500, None),
                                           ("OT_TWO", under, 2)])
               for line, over, under in [(-2000, 3700, 1350), (-1000, 2900, 1550), (1000, 1550, 2900)]]
    return totals + spreads


def test_handicap_convention_draw_and_team_orientation():
    totals, spreads = margins(offers(), ROLES)
    assert totals[9500] == pytest.approx(.5)
    matrix, target = constraints({}, {-2000: spreads[-2000]})
    for diff, expected in [(1, [0, 0]), (2, [0, 1]), (3, [1, 1])]:
        np.testing.assert_array_equal(matrix[:, (4 + diff) * 31 + 4], expected)
    assert target[1] > target[0]
    assert margins(offers(), {1: "away", 2: "home"}) is None
    assert margins(offers()[:-1], ROLES) is None
    assert margins(offers() + offers()[:1], ROLES) is None
    changed = offers()
    changed[-1]["outcomes"][1]["line"] *= -1
    assert margins(changed, ROLES) is None


def test_joint_distribution_recovers_prior_and_increases_implied_home_share():
    counts = pd.DataFrame(dict(match_key=["a", "b"], h=[4, 6], a=[6, 4], stat="cornerKicks", available=10))
    with pytest.raises(ValueError, match="cutoff"):
        log_prior(counts, 10)
    prior = log_prior(counts, 11)
    matrix, _ = constraints({9500: .5}, {-1000: (.3, .5)})
    p = distribution(prior, matrix, matrix @ np.exp(prior))
    assert p.sum() == pytest.approx(1.)
    np.testing.assert_allclose(p.ravel(), np.exp(prior))
    simple, joint = project(prior, ({9500: .5}, {0: (.8, .9)}))
    np.testing.assert_allclose(simple["home"], simple["away"])
    assert joint["home"][5] > joint["away"][5]
    assert np.all(np.diff(joint["home"]) <= 0)
