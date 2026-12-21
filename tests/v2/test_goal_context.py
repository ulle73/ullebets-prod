import numpy as np
import pandas as pd
import pytest
from scipy.special import gammainc
from scipy.stats import poisson

from ullebets_v2.ev_model.goal_context import GOALS, RESULT, context, paths


ROLES = {123: "home", 321: "away"}


def markets():
    def market(criterion, kind, sides):
        return dict(criterion=criterion, kind=kind, lifetime="FULL_TIME",
                    tags=["OFFERED_PREMATCH", "MAIN_LINE" if kind == 6 else "MAIN"],
                    outcomes=[dict(type=t, odds=o, participantId=p, status="OPEN",
                                   line=2500 if kind == 6 else None) for t, o, p in sides])
    return [market(RESULT, 2, [("OT_ONE", 2000, 123), ("OT_CROSS", 4000, None),
                               ("OT_TWO", 4000, 321)]),
            market(GOALS, 6, [("OT_OVER", 1800, None), ("OT_UNDER", 2100, None)])]


def test_goal_line_and_result_de_vigged_independently():
    result = context(markets(), ROLES)
    assert result["home_share"] == pytest.approx(.625)
    assert gammainc(3, result["intensity"]) == pytest.approx(2.1 / 3.9)


def test_integrated_expected_time_matches_independent_poisson_grid():
    inputs = pd.DataFrame(dict(intensity=[3., 3., 3., .2], home_share=[.625, .375, .5, .99]))
    result = paths(inputs)
    assert len(result) == 3
    assert result.home_pressure[0] == pytest.approx(-result.home_pressure[1])
    assert abs(result.home_pressure[2]) < 1e-10
    assert result.nonlevel[0] == pytest.approx(result.nonlevel[1])
    t = (np.arange(90)[:, None] + .5) / 90
    h = poisson.pmf(np.arange(32), result.home_intensity[0] * t)
    a = poisson.pmf(np.arange(32), result.away_intensity[0] * t)
    joint = h.T @ a / 90
    assert result.nonlevel[0] == pytest.approx(1 - np.trace(joint))
    assert result.home_pressure[0] == pytest.approx(np.triu(joint, 1).sum() - np.tril(joint, -1).sum())


def test_exclude_nonstandard_settlement_team_inversion_and_wrong_line():
    rows = markets()
    assert context(rows + [rows[-1]], ROLES) is None
    assert context(rows, {123: "away", 321: "home"}) is None
    rows[0]["criterion"] = 2100089307
    assert context(rows, ROLES) is None
    for field, value in [("line", 3500), ("status", "SUSPENDED"), ("participantId", 123)]:
        rows = markets()
        rows[1]["outcomes"][1][field] = value
        assert context(rows, ROLES) is None
